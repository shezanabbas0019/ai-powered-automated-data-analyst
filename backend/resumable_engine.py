import json
import math
import uuid
import time
import os
import shutil

from pathlib import Path
from contextlib import contextmanager

from fastapi import HTTPException
from redis.exceptions import LockError, RedisError

from config import (
    RESUMABLE_DIR,
    UPLOAD_CHUNK_BYTES,
    UPLOAD_SESSION_TTL,
    MAX_UPLOAD_BYTES,
    ALLOWED_EXTENSIONS,
    MIN_FREE_DISK_BYTES
)

from redis_connection import redis_connection


# =====================================
# SESSION DIRECTORY
# =====================================

def session_directory(upload_id):

    try:
        canonical_id = str(uuid.UUID(upload_id))
    except (ValueError, TypeError):
        raise HTTPException(400, "Invalid upload ID")

    return RESUMABLE_DIR / canonical_id


# =====================================
# SESSION LOCK
# =====================================

@contextmanager
def session_lock(upload_id):

    lock = redis_connection.lock(
        f"upload-lock:{upload_id}",
        timeout=120,
        blocking_timeout=5
    )

    try:

        if not lock.acquire():
            raise HTTPException(
                409,
                "Upload session is busy"
            )

    except RedisError:
        raise HTTPException(
            503,
            "Upload coordination unavailable"
        )

    try:
        yield
    finally:
        try:
            lock.release()
        except (LockError, RedisError):
            pass


# =====================================
# SAVE METADATA
# =====================================

def save_metadata(metadata):

    directory = session_directory(
        metadata["upload_id"]
    )

    temporary = directory / "metadata.tmp"
    destination = directory / "metadata.json"

    temporary.write_text(
        json.dumps(metadata, indent=2),
        encoding="utf-8"
    )

    os.replace(temporary, destination)


# =====================================
# CREATE UPLOAD SESSION
# =====================================

def create_upload_session(
    owner_id,
    filename,
    file_size
):

    filename = Path(
        filename.replace("\\", "/")
    ).name

    extension = Path(filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:

        raise HTTPException(
            400,
            "Unsupported file format"
        )

    if file_size <= 0:

        raise HTTPException(
            400,
            "File is empty"
        )

    if file_size > MAX_UPLOAD_BYTES:

        raise HTTPException(
            413,
            "File exceeds upload limit"
        )

    if (
        extension == ".xlsx"
        and file_size > 50 * 1024 ** 2
    ):

        raise HTTPException(
            413,
            "Excel files are limited to 50 MB"
        )

    free_space = shutil.disk_usage(
        RESUMABLE_DIR
    ).free

    if free_space < file_size + MIN_FREE_DISK_BYTES:

        raise HTTPException(
            507,
            "Insufficient disk space"
        )

    upload_id = str(uuid.uuid4())

    directory = session_directory(upload_id)

    directory.mkdir(
        parents=True,
        exist_ok=False
    )

    total_chunks = math.ceil(
        file_size / UPLOAD_CHUNK_BYTES
    )

    metadata = {

        "upload_id": upload_id,

        "owner_id": str(owner_id),

        "filename": filename,

        "file_size": file_size,

        "chunk_size": UPLOAD_CHUNK_BYTES,

        "total_chunks": total_chunks,

        "created_at": time.time(),

        "status": "uploading"

    }

    save_metadata(metadata)

    return get_upload_status(
        upload_id,
        owner_id
    )


# =====================================
# LOAD SESSION METADATA
# =====================================

def load_metadata(upload_id, owner_id):

    directory = session_directory(upload_id)

    path = directory / "metadata.json"

    if not path.exists():

        raise HTTPException(
            404,
            "Upload session not found"
        )

    metadata = json.loads(
        path.read_text(encoding="utf-8")
    )

    if metadata["owner_id"] != str(owner_id):

        raise HTTPException(
            404,
            "Upload session not found"
        )

    age = time.time() - metadata["created_at"]

    if age > UPLOAD_SESSION_TTL:

        raise HTTPException(
            410,
            "Upload session expired"
        )

    return metadata


# =====================================
# EXPECTED CHUNK SIZE
# =====================================

def expected_chunk_size(metadata, chunk_index):

    remaining = (
        metadata["file_size"]
        - chunk_index * metadata["chunk_size"]
    )

    return min(
        metadata["chunk_size"],
        remaining
    )


# =====================================
# GET UPLOAD STATUS
# =====================================

def get_upload_status(upload_id, owner_id):

    metadata = load_metadata(
        upload_id,
        owner_id
    )

    directory = session_directory(upload_id)

    received_chunks = []
    uploaded_bytes = 0

    for index in range(metadata["total_chunks"]):

        path = directory / f"{index}.part"

        if path.exists():

            size = path.stat().st_size

            if size == expected_chunk_size(
                metadata,
                index
            ):

                received_chunks.append(index)
                uploaded_bytes += size

    progress = round(
        uploaded_bytes
        / metadata["file_size"]
        * 100,
        2
    )

    return {

        "upload_id": upload_id,

        "filename": metadata["filename"],

        "file_size": metadata["file_size"],

        "chunk_size": metadata["chunk_size"],

        "total_chunks": metadata["total_chunks"],

        "received_chunks": received_chunks,

        "uploaded_bytes": uploaded_bytes,

        "progress": progress,

        "status": metadata["status"],

        "complete": (
            len(received_chunks)
            == metadata["total_chunks"]
        )

    }


# =====================================
# SAVE INDIVIDUAL CHUNK
# =====================================

def save_chunk(
    upload_id,
    owner_id,
    chunk_index,
    content
):

    with session_lock(upload_id):

        metadata = load_metadata(
            upload_id,
            owner_id
        )

        if metadata["status"] != "uploading":

            raise HTTPException(
                409,
                "Session is not accepting chunks"
            )

        if not (
            0 <= chunk_index
            < metadata["total_chunks"]
        ):

            raise HTTPException(
                400,
                "Invalid chunk index"
            )

        expected_size = expected_chunk_size(
            metadata,
            chunk_index
        )

        if len(content) != expected_size:

            raise HTTPException(
                400,
                "Invalid chunk size"
            )

        directory = session_directory(upload_id)

        destination = (
            directory / f"{chunk_index}.part"
        )

        # Retrying an identical chunk is safe.

        if destination.exists():

            if destination.read_bytes() != content:

                raise HTTPException(
                    409,
                    "Chunk content does not match"
                )

            return get_upload_status(
                upload_id,
                owner_id
            )

        free_space = shutil.disk_usage(
            directory
        ).free

        if free_space < len(content) + MIN_FREE_DISK_BYTES:

            raise HTTPException(
                507,
                "Insufficient disk space"
            )

        temporary = (
            directory / f"{chunk_index}.tmp"
        )

        try:

            temporary.write_bytes(content)

            os.replace(
                temporary,
                destination
            )

        finally:

            temporary.unlink(missing_ok=True)

        return get_upload_status(
            upload_id,
            owner_id
        )
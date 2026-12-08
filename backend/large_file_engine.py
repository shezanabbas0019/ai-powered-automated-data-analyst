import asyncio
import shutil
import uuid

from pathlib import Path

import aiofiles

from fastapi import UploadFile, HTTPException

from config import (
    RAW_DIR,
    MAX_UPLOAD_BYTES,
    MAX_UPLOAD_GB,
    CHUNK_SIZE,
    MIN_FREE_DISK_BYTES,
    ALLOWED_EXTENSIONS
)


# Limit concurrent ingestion on a single worker
upload_slots = asyncio.Semaphore(2)


async def save_large_file(file: UploadFile):

    filename = Path(
        file.filename or ""
    ).name

    extension = Path(
        filename
    ).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:

        await file.close()

        raise HTTPException(
            status_code=400,
            detail="Supported formats: CSV, XLSX and Parquet"
        )

    file_id = str(uuid.uuid4())

    destination = RAW_DIR / (
        file_id + extension
    )

    temporary_path = RAW_DIR / (
        file_id + ".part"
    )

    total_bytes = 0

    try:

        async with upload_slots:

            if (
                file.size is not None
                and file.size > MAX_UPLOAD_BYTES
            ):

                raise HTTPException(
                    status_code=413,
                    detail=(
                        f"Maximum upload size is "
                        f"{MAX_UPLOAD_GB:g} GB"
                    )
                )

            await file.seek(0)

            async with aiofiles.open(
                temporary_path,
                "xb"
            ) as output:

                while True:

                    chunk = await file.read(
                        CHUNK_SIZE
                    )

                    if not chunk:
                        break

                    total_bytes += len(chunk)

                    if total_bytes > MAX_UPLOAD_BYTES:

                        raise HTTPException(
                            status_code=413,
                            detail=(
                                f"Maximum upload size is "
                                f"{MAX_UPLOAD_GB:g} GB"
                            )
                        )

                    disk = shutil.disk_usage(
                        RAW_DIR
                    )

                    if (
                        disk.free - len(chunk)
                        < MIN_FREE_DISK_BYTES
                    ):

                        raise HTTPException(
                            status_code=507,
                            detail="Insufficient disk space"
                        )

                    await output.write(chunk)

            if total_bytes == 0:

                raise HTTPException(
                    status_code=400,
                    detail="Uploaded file is empty"
                )

            temporary_path.replace(
                destination
            )

            return {
                "file_id": file_id,
                "filename": filename,
                "path": str(destination),
                "extension": extension,
                "size_bytes": total_bytes,
                "size_mb": round(
                    total_bytes / 1024 ** 2,
                    2
                ),
                "status": "uploaded"
            }

    except HTTPException:
        raise

    except OSError as exc:

        raise HTTPException(
            status_code=500,
            detail="Unable to save uploaded file"
        ) from exc

    finally:

        temporary_path.unlink(
            missing_ok=True
        )

        await file.close()
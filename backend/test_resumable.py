import shutil

from fastapi import HTTPException

from resumable_engine import (
    create_upload_session,
    save_chunk,
    get_upload_status,
    session_directory
)

from config import UPLOAD_CHUNK_BYTES


owner_id = "test-user"

first_chunk = b"A" * UPLOAD_CHUNK_BYTES

second_chunk = b"B" * 1024

file_size = len(first_chunk) + len(second_chunk)

session = create_upload_session(
    owner_id,
    "test.csv",
    file_size
)

upload_id = session["upload_id"]

try:

    print("Session created")

    print("Total chunks:", session["total_chunks"])

    result = save_chunk(
        upload_id,
        owner_id,
        0,
        first_chunk
    )

    assert result["received_chunks"] == [0]

    print("First chunk saved")

    # Simulate interrupted upload

    status = get_upload_status(
        upload_id,
        owner_id
    )

    print("Recovered chunks:", status["received_chunks"])

    assert status["received_chunks"] == [0]

    # Retry existing chunk

    save_chunk(
        upload_id,
        owner_id,
        0,
        first_chunk
    )

    print("Duplicate chunk retry successful")

    # Resume upload

    result = save_chunk(
        upload_id,
        owner_id,
        1,
        second_chunk
    )

    assert result["complete"] is True

    assert result["progress"] == 100

    print("Upload completed:", result["progress"])

    # Test user isolation

    try:

        get_upload_status(
            upload_id,
            "another-user"
        )

        raise AssertionError(
            "Unauthorized access was allowed"
        )

    except HTTPException as exc:

        assert exc.status_code == 404

        print("User isolation successful")

    print("ALL TESTS PASSED")

finally:

    shutil.rmtree(
        session_directory(upload_id),
        ignore_errors=True
    )
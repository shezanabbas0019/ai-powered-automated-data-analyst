import json
import uuid

from config import RAW_DIR

from storage_engine import (
    convert_to_parquet,
    get_parquet_metadata
)


sample_file = (
    RAW_DIR /
    f"test_{uuid.uuid4().hex}.csv"
)

result = None

try:

    with open(
        sample_file,
        "w",
        encoding="utf-8"
    ) as file:

        file.write(
            "id,product,sales,quantity\n"
        )

        for i in range(100000):

            file.write(
                f"{i},Product_{i % 100},"
                f"{i * 10},{i % 20}\n"
            )

    print("Sample CSV created")

    result = convert_to_parquet(
        sample_file
    )

    print("\nConversion successful:\n")

    print(
        json.dumps(result, indent=4)
    )

    metadata = get_parquet_metadata(
        result["path"]
    )

    print("\nDataset metadata:\n")

    print(
        json.dumps(metadata, indent=4)
    )

    assert metadata["rows"] == 100000

    assert metadata["columns"] == 4

    print("\nStorage engine test passed")

finally:

    sample_file.unlink(
        missing_ok=True
    )

    if result:

        from pathlib import Path

        Path(result["path"]).unlink(
            missing_ok=True
        )
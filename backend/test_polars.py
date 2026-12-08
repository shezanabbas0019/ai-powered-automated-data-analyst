import json
import uuid
import time

from pathlib import Path

from config import RAW_DIR

from storage_engine import (
    convert_to_parquet
)

from polars_engine import (
    profile_large_dataset,
    clean_large_dataset
)


source = RAW_DIR / (
    f"polars_test_{uuid.uuid4().hex}.csv"
)

converted = None
cleaned = None

try:

    print("Generating dataset...")

    with open(
        source,
        "w",
        encoding="utf-8"
    ) as file:

        file.write(
            "id,product,sales,quantity\n"
        )

        for i in range(500000):

            sales = (
                ""
                if i % 10 == 0
                else i * 10
            )

            product = (
                ""
                if i % 20 == 0
                else f"Product_{i % 100}"
            )

            file.write(
                f"{i},{product},"
                f"{sales},{i % 20}\n"
            )

    print("Converting to Parquet...")

    converted = convert_to_parquet(
        source
    )

    print("\nORIGINAL DATA PROFILE")

    profile = profile_large_dataset(
        converted["path"]
    )

    print(
        json.dumps(
            profile,
            indent=4
        )
    )

    assert profile["rows"] == 500000

    assert profile["missing_values"] == 75000

    print("\nCLEANING DATASET")

    start = time.perf_counter()

    cleaned = clean_large_dataset(

        converted["path"],

        numeric_strategy="median",

        categorical_strategy="unknown",

        remove_duplicates=False

    )

    print(
        json.dumps(
            cleaned,
            indent=4
        )
    )

    print(
        "\nCleaning time:",
        round(
            time.perf_counter() - start,
            2
        ),
        "seconds"
    )

    assert cleaned["missing_values"] == 0

    assert cleaned["cleaned_rows"] == 500000

    print("\nALL POLARS TESTS PASSED")

finally:

    source.unlink(
        missing_ok=True
    )

    if converted:

        Path(
            converted["path"]
        ).unlink(missing_ok=True)

    if cleaned:

        Path(
            cleaned["path"]
        ).unlink(missing_ok=True)
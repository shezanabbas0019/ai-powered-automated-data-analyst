import json
import uuid
import time

from pathlib import Path

from config import RAW_DIR

from storage_engine import (
    convert_to_parquet
)

from query_engine import (
    preview_dataset,
    dataset_overview,
    missing_value_analysis,
    numerical_statistics,
    group_by_analysis,
    filter_dataset
)


source = RAW_DIR / (
    f"query_test_{uuid.uuid4().hex}.csv"
)

result = None

try:

    print("Generating 1 million rows...")

    with open(
        source,
        "w",
        encoding="utf-8"
    ) as file:

        file.write(
            "id,product,sales,quantity\n"
        )

        for i in range(1000000):

            file.write(
                f"{i},"
                f"Product_{i % 100},"
                f"{i * 10},"
                f"{i % 20}\n"
            )

    print("Converting to Parquet...")

    start = time.perf_counter()

    result = convert_to_parquet(
        source
    )

    path = result["path"]

    print(
        "Conversion time:",
        round(
            time.perf_counter() - start,
            2
        ),
        "seconds"
    )

    print("\nDATASET OVERVIEW")

    overview = dataset_overview(path)

    print(
        json.dumps(overview, indent=4)
    )

    assert overview["rows"] == 1000000

    print("\nPREVIEW")

    preview = preview_dataset(
        path,
        page=1,
        page_size=5
    )

    print(
        json.dumps(preview, indent=4)
    )

    assert len(preview["data"]) == 5

    print("\nMISSING VALUES")

    missing = missing_value_analysis(
        path
    )

    print(
        json.dumps(missing, indent=4)
    )

    assert missing["total_missing"] == 0

    print("\nNUMERICAL STATISTICS")

    stats = numerical_statistics(
        path,
        "sales"
    )

    print(
        json.dumps(stats, indent=4)
    )

    assert stats["count"] == 1000000

    print("\nGROUP BY ANALYSIS")

    grouped = group_by_analysis(
        path,
        group_column="product",
        value_column="sales",
        aggregation="sum",
        limit=5
    )

    print(
        json.dumps(grouped, indent=4)
    )

    assert len(grouped["data"]) == 5

    print("\nFILTERED DATA")

    filtered = filter_dataset(
        path,
        column="sales",
        operator="gt",
        value=500000,
        limit=5
    )

    print(
        json.dumps(filtered, indent=4)
    )

    assert len(filtered["data"]) == 5

    assert all(
        row["sales"] > 500000
        for row in filtered["data"]
    )

    print("\nALL QUERY ENGINE TESTS PASSED")

finally:

    source.unlink(
        missing_ok=True
    )

    if result:

        Path(result["path"]).unlink(
            missing_ok=True
        )
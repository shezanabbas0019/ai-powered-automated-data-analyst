import math
import time
from pathlib import Path
from datetime import date, datetime
from decimal import Decimal

from fastapi import HTTPException

from config import PARQUET_DIR

from storage_engine import create_connection


# =====================================
# VALIDATE DATASET PATH
# =====================================

def validate_dataset_path(file_path):

    path = Path(file_path).resolve()

    if not path.is_relative_to(
        PARQUET_DIR.resolve()
    ):

        raise HTTPException(
            400, "Invalid dataset path"
        )

    if not path.is_file():

        raise HTTPException(
            404, "Dataset not found"
        )

    if path.suffix.lower() != ".parquet":

        raise HTTPException(
            400, "Invalid dataset format"
        )

    return path


# =====================================
# SQL IDENTIFIER SAFETY
# =====================================

def quote_column(column):

    return '"' + str(column).replace(
        '"', '""'
    ) + '"'


# =====================================
# JSON SAFE VALUES
# =====================================

def safe_value(value):

    if isinstance(value, float):

        return value if math.isfinite(
            value
        ) else None

    if isinstance(value, Decimal):

        return str(value)

    if isinstance(value, (date, datetime)):

        return value.isoformat()

    if isinstance(value, bytes):

        return value.hex()

    if isinstance(value, (list, tuple)):

        return [
            safe_value(item)
            for item in value
        ]

    if isinstance(value, dict):

        return {
            str(key): safe_value(item)
            for key, item in value.items()
        }

    return value


def fetch_records(conn, query, parameters=None):

    cursor = conn.execute(
        query,
        parameters or []
    )

    columns = [
        item[0]
        for item in cursor.description
    ]

    return [
        {
            column: safe_value(value)
            for column, value in zip(
                columns, row
            )
        }
        for row in cursor.fetchall()
    ]


# =====================================
# OPEN DATASET CONNECTION
# =====================================

def open_dataset(file_path):

    path = validate_dataset_path(
        file_path
    )

    conn = create_connection()

    try:

        conn.read_parquet(
            str(path)
        ).create_view("dataset")

        return conn

    except Exception:

        conn.close()

        raise


# =====================================
# DATASET SCHEMA
# =====================================

def get_schema(conn):

    result = conn.execute("""
        DESCRIBE SELECT * FROM dataset
    """).fetchall()

    return {
        str(row[0]): str(row[1])
        for row in result
    }


def validate_column(conn, column):

    schema = get_schema(conn)

    if column not in schema:

        raise HTTPException(
            400,
            f"Unknown column: {column}"
        )

    return quote_column(column)


# =====================================
# PAGINATED DATASET PREVIEW
# =====================================

def preview_dataset(
    file_path,
    page=1,
    page_size=20,
    columns=None,
    sort_by=None,
    descending=False
):
    page = max(1, int(page))

    page_size = min(
        max(1, int(page_size)),
        100
    )

    offset = (page - 1) * page_size

    conn = open_dataset(file_path)

    try:
        # Read schema only once.
        schema = get_schema(conn)

        selected = columns or list(schema)

        if len(selected) > 200:
            raise HTTPException(
                400,
                "Select at most 200 columns"
            )

        # Validate columns using the existing schema.
        for column in selected:
            if column not in schema:
                raise HTTPException(
                    400,
                    f"Unknown column: {column}"
                )

        selected_sql = ", ".join(
            quote_column(column)
            for column in selected
        )

        order_sql = ""

        if sort_by:
            if sort_by not in schema:
                raise HTTPException(
                    400,
                    f"Unknown column: {sort_by}"
                )

            sort_column = quote_column(sort_by)

            direction = (
                "DESC" if descending else "ASC"
            )

            order_sql = (
                f"ORDER BY {sort_column} {direction}"
            )
        count_start = time.perf_counter()
        total_rows = conn.execute("""
            SELECT COUNT(*) FROM dataset
        """).fetchone()[0]
        count_time = time.perf_counter() - count_start

        print(
          f"[PERFORMANCE] Dataset row count: "
          f"{count_time:.4f} seconds"
        )
        preview_start = time.perf_counter()

        records = fetch_records(
            conn,
            f"""
                SELECT {selected_sql}
                FROM dataset
                {order_sql}
                LIMIT ?
                OFFSET ?
            """,
            [page_size, offset]
        )
        preview_time = time.perf_counter() - preview_start

        print(
           f"[PERFORMANCE] Preview query: "
           f"{preview_time:.4f} seconds"
        )

        return {
            "page": page,
            "page_size": page_size,
            "total_rows": int(total_rows),
            "total_pages": max(
                1,
                math.ceil(total_rows / page_size)
            ),
            "columns": selected,
            "preview": records,
            "data": records
        }

    finally:
        conn.close()


# =====================================
# DATASET OVERVIEW
# =====================================

def dataset_overview(file_path):

    conn = open_dataset(file_path)

    try:

        schema = get_schema(conn)

        rows = conn.execute("""
            SELECT COUNT(*) FROM dataset
        """).fetchone()[0]

        return {
            "rows": int(rows),
            "columns": len(schema),
            "column_names": list(schema),
            "dtypes": schema
        }

    finally:

        conn.close()


# =====================================
# MISSING VALUE ANALYSIS
# =====================================

def missing_value_analysis(file_path):

    conn = open_dataset(file_path)

    try:

        schema = get_schema(conn)

        total_rows = conn.execute("""
            SELECT COUNT(*) FROM dataset
        """).fetchone()[0]

        results = []

        column_names = list(schema)

        # Process columns in batches.

        for start in range(
            0, len(column_names), 50
        ):

            batch = column_names[
                start:start + 50
            ]

            expressions = ", ".join(
                f"COUNT(*) - COUNT("
                f"{quote_column(column)})"
                for column in batch
            )

            counts = conn.execute(
                f"""
                SELECT {expressions}
                FROM dataset
                """
            ).fetchone()

            for column, missing in zip(
                batch, counts
            ):

                results.append({
                    "column": column,
                    "missing": int(missing),
                    "missing_percentage": round(
                        missing / total_rows * 100,
                        2
                    ) if total_rows else 0
                })

        total_missing = sum(
            item["missing"]
            for item in results
        )

        total_cells = (
            total_rows * len(schema)
        )

        completeness = (
            100 * (
                1 - total_missing / total_cells
            )
            if total_cells else 0
        )

        return {
            "total_missing": total_missing,
            "completeness": round(
                completeness, 2
            ),
            "columns": results
        }

    finally:

        conn.close()


# =====================================
# NUMERICAL STATISTICS
# =====================================

def numerical_statistics(
    file_path,
    column
):

    conn = open_dataset(file_path)

    try:

        selected = validate_column(
            conn, column
        )

        result = fetch_records(
            conn,
            f"""
            WITH numeric_data AS (
                SELECT TRY_CAST(
                    {selected} AS DOUBLE
                ) AS value
                FROM dataset
            )

            SELECT
                COUNT(value) AS count,
                MIN(value) AS minimum,
                MAX(value) AS maximum,
                AVG(value) AS mean,
                approx_quantile(
                    value, 0.5
                ) AS median,
                STDDEV_POP(value) AS std,
                SUM(value) AS total

            FROM numeric_data

            WHERE isfinite(value)
            """
        )

        return {
            "column": column,
            "median_method": "approximate",
            **result[0]
        }

    finally:

        conn.close()


# =====================================
# GROUP BY ANALYTICS
# =====================================

def group_by_analysis(
    file_path,
    group_column,
    value_column=None,
    aggregation="count",
    limit=100
):

    allowed = {
        "count",
        "sum",
        "avg",
        "min",
        "max"
    }

    aggregation = aggregation.lower()

    if aggregation not in allowed:

        raise HTTPException(
            400,
            "Unsupported aggregation"
        )

    limit = min(
        max(1, int(limit)),
        1000
    )

    conn = open_dataset(file_path)

    try:

        group = validate_column(
            conn, group_column
        )

        if aggregation == "count":

            expression = "COUNT(*)"

        else:

            if not value_column:

                raise HTTPException(
                    400,
                    "Select a value column"
                )

            value = validate_column(
                conn, value_column
            )

            expression = (
                f"{aggregation.upper()}("
                f"TRY_CAST({value} AS DOUBLE))"
            )

        records = fetch_records(
            conn,
            f"""
                SELECT
                    {group} AS category,
                    {expression} AS value

                FROM dataset

                GROUP BY {group}

                ORDER BY value DESC NULLS LAST

                LIMIT ?
            """,
            [limit]
        )

        return {
            "group_column": group_column,
            "value_column": value_column,
            "aggregation": aggregation,
            "data": records
        }

    finally:

        conn.close()


# =====================================
# FILTERED DATASET PREVIEW
# =====================================

def filter_dataset(
    file_path,
    column,
    operator,
    value,
    limit=100
):

    operators = {
        "eq": "=",
        "ne": "!=",
        "gt": ">",
        "gte": ">=",
        "lt": "<",
        "lte": "<="
    }

    if operator not in operators:

        raise HTTPException(
            400,
            "Unsupported filter operator"
        )

    limit = min(
        max(1, int(limit)),
        100
    )

    conn = open_dataset(file_path)

    try:

        selected = validate_column(
            conn, column
        )

        sql_operator = operators[
            operator
        ]

        records = fetch_records(
            conn,
            f"""
                SELECT *
                FROM dataset
                WHERE {selected}
                    {sql_operator} ?
                LIMIT ?
            """,
            [value, limit]
        )

        return {
            "column": column,
            "operator": operator,
            "returned_rows": len(records),
            "data": records
        }

    finally:

        conn.close()
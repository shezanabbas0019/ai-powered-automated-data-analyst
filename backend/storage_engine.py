import uuid
import shutil

from pathlib import Path

import duckdb
import polars as pl

from fastapi import HTTPException

from config import (
    RAW_DIR,
    PARQUET_DIR,
    TEMP_DIR,
    MIN_FREE_DISK_BYTES
)


# =====================================
# DUCKDB CONFIGURATION
# =====================================

def create_connection():

    conn = duckdb.connect(
        database=":memory:"
    )

    conn.execute(
        "SET memory_limit = '512MB'"
    )

    conn.execute(
        "SET threads = 2"
    )

    conn.execute(
        "SET preserve_insertion_order = false"
    )

    conn.execute(
        "SET autoinstall_known_extensions = false"
    )

    conn.execute(
        "SET autoload_known_extensions = false"
    )

    temp_path = str(
        TEMP_DIR.resolve()
    ).replace("'", "''")

    conn.execute(
        f"SET temp_directory = '{temp_path}'"
    )

    conn.execute(
        "SET max_temp_directory_size = '10GB'"
    )

    return conn


# =====================================
# VALIDATE STORAGE PATH
# =====================================

def validate_raw_path(file_path):

    path = Path(file_path).resolve()

    if not path.is_relative_to(
        RAW_DIR.resolve()
    ):

        raise HTTPException(
            400,
            "Invalid storage path"
        )

    if not path.is_file():

        raise HTTPException(
            404,
            "Source dataset not found"
        )

    return path


# =====================================
# CONVERT DATASET TO PARQUET
# =====================================

def convert_to_parquet(file_path):

    source = validate_raw_path(
        file_path
    )

    extension = source.suffix.lower()

    dataset_id = str(uuid.uuid4())

    destination = (
        PARQUET_DIR /
        f"{dataset_id}.parquet"
    )

    temporary_path = (
        PARQUET_DIR /
        f"{dataset_id}.part"
    )

    source_size = source.stat().st_size

    disk = shutil.disk_usage(
        PARQUET_DIR
    )

    if (
        disk.free
        < source_size + MIN_FREE_DISK_BYTES
    ):

        raise HTTPException(
            507,
            "Insufficient storage space"
        )

    conn = None

    try:

        conn = create_connection()

        source_sql = str(
            source
        ).replace("'", "''")

        destination_sql = str(
            temporary_path
        ).replace("'", "''")

        # CSV CONVERSION

        if extension == ".csv":

            conn.execute(f"""
                COPY (
                    SELECT *
                    FROM read_csv_auto(
                        '{source_sql}',
                        header = true
                    )
                )
                TO '{destination_sql}'
                (
                    FORMAT PARQUET,
                    COMPRESSION ZSTD,
                    ROW_GROUP_SIZE 100000
                )
            """)

        # PARQUET CONVERSION

        elif extension == ".parquet":

            conn.execute(f"""
                COPY (
                    SELECT *
                    FROM read_parquet(
                        '{source_sql}'
                    )
                )
                TO '{destination_sql}'
                (
                    FORMAT PARQUET,
                    COMPRESSION ZSTD,
                    ROW_GROUP_SIZE 100000
                )
            """)

        # EXCEL CONVERSION

        elif extension == ".xlsx":

            # Excel parsing is not fully streaming.
            # Keep a separate conservative limit.

            if source_size > 50 * 1024 ** 2:

                raise HTTPException(
                    413,
                    "Large Excel files must be "
                    "converted to CSV or Parquet first"
                )

            df = pl.read_excel(source)

            df.write_parquet(
                temporary_path,
                compression="zstd"
            )

            del df

        else:

            raise HTTPException(
                400,
                "Unsupported file format"
            )

        # VALIDATE GENERATED PARQUET

        metadata = conn.execute(f"""
            SELECT COUNT(*)
            FROM read_parquet(
                '{destination_sql}'
            )
        """).fetchone()

        row_count = int(metadata[0])

        schema = conn.execute(f"""
            DESCRIBE
            SELECT *
            FROM read_parquet(
                '{destination_sql}'
            )
        """).fetchall()

        column_names = [
            str(column[0])
            for column in schema
        ]

        column_types = {
            str(column[0]): str(column[1])
            for column in schema
        }

        if row_count == 0:

            raise HTTPException(
                400,
                "Dataset contains no rows"
            )

        temporary_path.replace(
            destination
        )

        parquet_size = (
            destination.stat().st_size
        )

        return {
            "dataset_id": dataset_id,

            "path": str(destination),

            "format": "parquet",

            "rows": row_count,

            "columns": len(column_names),

            "column_names": column_names,

            "dtypes": column_types,

            "original_size_bytes": source_size,

            "parquet_size_bytes": parquet_size,

            "original_size_mb": round(
                source_size / 1024 ** 2, 2
            ),

            "parquet_size_mb": round(
                parquet_size / 1024 ** 2, 2
            ),

            "storage_reduction": round(
                (
                    1 - parquet_size / source_size
                ) * 100,
                2
            ) if source_size else 0,

            "status": "converted"
        }

    except HTTPException:

        destination.unlink(
            missing_ok=True
        )

        raise

    except Exception as exc:

        destination.unlink(
            missing_ok=True
        )

        raise HTTPException(
            400,
            "Dataset conversion failed"
        ) from exc

    finally:

        if conn is not None:
            conn.close()

        temporary_path.unlink(
            missing_ok=True
        )


# =====================================
# PARQUET METADATA
# =====================================

def get_parquet_metadata(file_path):

    path = Path(file_path).resolve()

    if not path.is_relative_to(
        PARQUET_DIR.resolve()
    ):

        raise HTTPException(
            400,
            "Invalid dataset path"
        )

    if not path.is_file():

        raise HTTPException(
            404,
            "Dataset not found"
        )

    conn = create_connection()

    try:

        path_sql = str(
            path
        ).replace("'", "''")

        rows = conn.execute(f"""
            SELECT COUNT(*)
            FROM read_parquet('{path_sql}')
        """).fetchone()[0]

        schema = conn.execute(f"""
            DESCRIBE
            SELECT *
            FROM read_parquet('{path_sql}')
        """).fetchall()

        return {
            "rows": int(rows),

            "columns": len(schema),

            "column_names": [
                str(item[0])
                for item in schema
            ],

            "dtypes": {
                str(item[0]): str(item[1])
                for item in schema
            },

            "size_mb": round(
                path.stat().st_size / 1024 ** 2,
                2
            ),

            "format": "parquet"
        }

    finally:

        conn.close()
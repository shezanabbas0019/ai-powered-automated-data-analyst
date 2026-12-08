import uuid
from pathlib import Path

import polars as pl

from fastapi import HTTPException

from config import PARQUET_DIR

from query_engine import (
    validate_dataset_path,
    dataset_overview,
    missing_value_analysis
)


# =====================================
# LAZY DATASET LOADER
# =====================================

def load_lazy_dataset(file_path):

    path = validate_dataset_path(
        file_path
    )

    return pl.scan_parquet(path)


# =====================================
# DATA QUALITY PROFILE
# =====================================

def profile_large_dataset(file_path):

    overview = dataset_overview(
        file_path
    )

    missing = missing_value_analysis(
        file_path
    )

    lf = load_lazy_dataset(
        file_path
    )

    schema = lf.collect_schema()

    numeric_columns = [
        name
        for name, dtype in schema.items()
        if dtype.is_numeric()
    ]

    categorical_columns = [
        name
        for name, dtype in schema.items()
        if dtype == pl.String
    ]

    return {

        "rows": overview["rows"],

        "columns": overview["columns"],

        "column_names": overview[
            "column_names"
        ],

        "dtypes": overview["dtypes"],

        "missing_values": missing[
            "total_missing"
        ],

        "completeness": missing[
            "completeness"
        ],

        "quality_score": missing[
            "completeness"
        ],

        "numeric_columns": numeric_columns,

        "categorical_columns":
            categorical_columns,

        "column_quality": missing[
            "columns"
        ],

        "processing_engine": "Polars + DuckDB"

    }


# =====================================
# AUTOMATED DATA CLEANING
# =====================================

def clean_large_dataset(
    file_path,
    numeric_strategy="median",
    categorical_strategy="unknown",
    remove_duplicates=False,
    drop_columns=None
):

    allowed_numeric = {
        "mean",
        "median",
        "zero",
        "drop",
        "none"
    }

    allowed_categorical = {
        "unknown",
        "mode",
        "drop",
        "none"
    }

    if numeric_strategy not in allowed_numeric:

        raise HTTPException(
            400,
            "Invalid numeric cleaning strategy"
        )

    if (
        categorical_strategy
        not in allowed_categorical
    ):

        raise HTTPException(
            400,
            "Invalid categorical strategy"
        )

    lf = load_lazy_dataset(
        file_path
    )

    original = dataset_overview(
        file_path
    )

    schema = lf.collect_schema()

    cleaning_log = []

    # =================================
    # REMOVE SELECTED COLUMNS
    # =================================

    if drop_columns:

        invalid = [
            column
            for column in drop_columns
            if column not in schema
        ]

        if invalid:

            raise HTTPException(
                400,
                f"Unknown columns: {invalid}"
            )

        if len(set(drop_columns)) >= len(schema):

            raise HTTPException(
                400,
                "Cannot remove every column"
            )

        lf = lf.drop(drop_columns)

        cleaning_log.append(
            f"Removed columns: {drop_columns}"
        )

    schema = lf.collect_schema()

    # =================================
    # NUMERIC CLEANING
    # =================================

    numeric_columns = [
        name
        for name, dtype in schema.items()
        if dtype.is_numeric()
    ]

    for column in numeric_columns:

        expression = pl.col(column)

        if schema[column].is_float():

            expression = expression.fill_nan(
                None
            )

            expression = (
                pl.when(expression.is_infinite())
                .then(None)
                .otherwise(expression)
            )

        lf = lf.with_columns(
            expression.alias(column)
        )

        if numeric_strategy == "mean":

            lf = lf.with_columns(

                pl.col(column)
                .fill_null(
                    pl.col(column).mean()
                )
                .alias(column)

            )

        elif numeric_strategy == "median":

            lf = lf.with_columns(

                pl.col(column)
                .fill_null(
                    pl.col(column).median()
                )
                .alias(column)

            )

        elif numeric_strategy == "zero":

            lf = lf.with_columns(

                pl.col(column)
                .fill_null(0)
                .alias(column)

            )

        elif numeric_strategy == "drop":

            lf = lf.drop_nulls(
                subset=[column]
            )

    cleaning_log.append(
        f"Numeric strategy: {numeric_strategy}"
    )

    # =================================
    # CATEGORICAL CLEANING
    # =================================

    categorical_columns = [
        name
        for name, dtype in schema.items()
        if dtype == pl.String
    ]

    for column in categorical_columns:

        lf = lf.with_columns(

            pl.when(
                pl.col(column)
                .str.strip_chars() == ""
            )
            .then(None)
            .otherwise(
                pl.col(column)
                .str.strip_chars()
            )
            .alias(column)

        )

        if categorical_strategy == "unknown":

            lf = lf.with_columns(

                pl.col(column)
                .fill_null("Unknown")
                .alias(column)

            )

        elif categorical_strategy == "mode":

            lf = lf.with_columns(

                pl.col(column)
                .fill_null(
                    pl.col(column)
                    .mode()
                    .sort()
                    .first()
                    .fill_null("Unknown")
                )
                .alias(column)

            )

        elif categorical_strategy == "drop":

            lf = lf.drop_nulls(
                subset=[column]
            )

    cleaning_log.append(
        f"Categorical strategy: "
        f"{categorical_strategy}"
    )

    # =================================
    # REMOVE DUPLICATES
    # =================================

    if remove_duplicates:

        lf = lf.unique(
            maintain_order=False
        )

        cleaning_log.append(
            "Duplicate removal enabled"
        )

    # =================================
    # SAVE CLEANED DATASET
    # =================================

    dataset_id = str(uuid.uuid4())

    destination = PARQUET_DIR / (
        f"{dataset_id}.parquet"
    )

    temporary_path = PARQUET_DIR / (
        f"{dataset_id}.part"
    )

    try:

        lf.sink_parquet(

            temporary_path,

            compression="zstd",

            row_group_size=100000

        )

        temporary_path.replace(
            destination
        )

        cleaned = dataset_overview(
            destination
        )

        quality = missing_value_analysis(
            destination
        )

        return {

            "dataset_id": dataset_id,

            "path": str(destination),

            "original_rows": original["rows"],

            "cleaned_rows": cleaned["rows"],

            "removed_rows": (
                original["rows"]
                - cleaned["rows"]
            ),

            "columns": cleaned["columns"],

            "column_names": cleaned[
                "column_names"
            ],

            "missing_values": quality[
                "total_missing"
            ],

            "completeness": quality[
                "completeness"
            ],

            "cleaning_log": cleaning_log,

            "processing_engine": "Polars",

            "status": "success"

        }

    except Exception as exc:

        destination.unlink(
            missing_ok=True
        )

        raise HTTPException(
            400,
            "Large dataset cleaning failed"
        ) from exc

    finally:

        temporary_path.unlink(
            missing_ok=True
        )
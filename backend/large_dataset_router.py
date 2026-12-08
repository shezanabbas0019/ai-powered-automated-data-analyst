import sqlite3
import logging

from pathlib import Path
from datetime import datetime, timezone
from contextlib import closing, contextmanager
from threading import BoundedSemaphore
from typing import Literal

from fastapi import (
    APIRouter,
    UploadFile,
    File,
    HTTPException,
    Query
)

from pydantic import BaseModel, Field

from starlette.concurrency import run_in_threadpool

from config import MAX_UPLOAD_GB

from large_file_engine import save_large_file

from storage_engine import convert_to_parquet

from query_engine import (
    validate_dataset_path,
    preview_dataset,
    numerical_statistics,
    group_by_analysis,
    filter_dataset
)

from polars_engine import (
    profile_large_dataset,
    clean_large_dataset
)


logger = logging.getLogger(__name__)

# Limit heavy operations on the local backend.
processing_slots = BoundedSemaphore(1)


@contextmanager
def processing_slot():

    if not processing_slots.acquire(blocking=False):

        raise HTTPException(
            503,
            "Analytics engine is busy. Try again shortly."
        )

    try:
        yield
    finally:
        processing_slots.release()


# =====================================
# REQUEST MODELS
# =====================================

class FilterRequest(BaseModel):

    column: str

    operator: Literal[
        "eq", "ne", "gt",
        "gte", "lt", "lte"
    ] = "eq"

    value: str | int | float | bool

    limit: int = Field(
        default=100,
        ge=1,
        le=100
    )


class AggregateRequest(BaseModel):

    group_column: str

    value_column: str | None = None

    aggregation: Literal[
        "count", "sum", "avg", "min", "max"
    ] = "count"

    limit: int = Field(
        default=100,
        ge=1,
        le=1000
    )


class CleaningRequest(BaseModel):

    numeric_strategy: Literal[
        "mean", "median", "zero",
        "drop", "none"
    ] = "median"

    categorical_strategy: Literal[
        "unknown", "mode", "drop", "none"
    ] = "unknown"

    remove_duplicates: bool = False

    drop_columns: list[str] = Field(
        default_factory=list,
        max_length=200
    )


# =====================================
# LARGE DATASET ROUTER
# =====================================
def get_large_dataset_record(
    database_path,
    get_owner_id,
    dataset_id
):
    with closing(
        sqlite3.connect(
            str(database_path),
            timeout=30
        )
    ) as conn:

        conn.row_factory = sqlite3.Row

        row = conn.execute("""
            SELECT *
            FROM large_datasets
            WHERE id = ?
            AND owner_id = ?
        """, (
            dataset_id,
            get_owner_id()
        )).fetchone()

    if row is None:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found"
        )

    result = dict(row)

    result["path"] = str(
        validate_dataset_path(result["path"])
    )

    return result
def make_large_dataset_router(
    database_path,
    get_owner_id
):

    router = APIRouter(
        prefix="/large",
        tags=["Large Dataset Analytics"]
    )

    # =================================
    # DATABASE CONNECTION
    # =================================

    def connect():

        conn = sqlite3.connect(
            str(database_path),
            timeout=30
        )

        conn.row_factory = sqlite3.Row

        conn.execute(
            "PRAGMA foreign_keys = ON"
        )

        return conn

    # =================================
    # CREATE DATABASE TABLE
    # =================================

    with closing(connect()) as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS
            large_datasets (

                id TEXT PRIMARY KEY,

                owner_id TEXT NOT NULL,

                filename TEXT NOT NULL,

                path TEXT NOT NULL,

                rows INTEGER NOT NULL,

                columns INTEGER NOT NULL,

                size_bytes INTEGER NOT NULL,

                created_at TEXT NOT NULL,

                FOREIGN KEY(owner_id)
                REFERENCES users(id)
            )
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_large_dataset_owner

            ON large_datasets(owner_id)
        """)

        conn.commit()

    # =================================
    # REGISTER DATASET
    # =================================

    def register_dataset(
        user_id,
        dataset_id,
        filename,
        path,
        rows,
        columns
    ):

        path = validate_dataset_path(path)

        created_at = datetime.now(
            timezone.utc
        ).isoformat()

        size_bytes = path.stat().st_size

        with closing(connect()) as conn:

            conn.execute("""
                INSERT INTO large_datasets (

                    id,
                    owner_id,
                    filename,
                    path,
                    rows,
                    columns,
                    size_bytes,
                    created_at

                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (

                dataset_id,
                user_id,
                filename,
                str(path),
                rows,
                columns,
                size_bytes,
                created_at

            ))

            conn.commit()

        return {
            "id": dataset_id,
            "filename": filename,
            "rows": rows,
            "columns": columns,
            "size_bytes": size_bytes,
            "created_at": created_at,
            "format": "parquet",
            "engine": "large"
        }

    # =================================
    # SECURE DATASET ACCESS
    # =================================

    def get_dataset(dataset_id):

        user_id = get_owner_id()

        with closing(connect()) as conn:

            row = conn.execute("""
                SELECT *
                FROM large_datasets

                WHERE id = ?
                AND owner_id = ?
            """, (

                dataset_id,
                user_id

            )).fetchone()

        if row is None:

            raise HTTPException(
                404,
                "Dataset not found"
            )

        result = dict(row)

        result["path"] = str(
            validate_dataset_path(
                result["path"]
            )
        )

        return result

    # =================================
    # ENGINE CONFIGURATION
    # =================================

    @router.get("/config")
    def engine_config():

        get_owner_id()

        return {
            "max_upload_gb": MAX_UPLOAD_GB,
            "supported_formats": [
                "csv",
                "xlsx",
                "parquet"
            ],
            "excel_limit_mb": 50,
            "storage_format": "parquet",
            "query_engine": "DuckDB",
            "analytics_engine": "Polars"
        }

    # =================================
    # LARGE DATASET UPLOAD
    # =================================

    def process_uploaded_file(
        uploaded,
        user_id
    ):

        converted = None
        registered = False

        try:

            converted = convert_to_parquet(
                uploaded["path"]
            )

            metadata = register_dataset(

                user_id=user_id,

                dataset_id=converted[
                    "dataset_id"
                ],

                filename=uploaded[
                    "filename"
                ],

                path=converted["path"],

                rows=converted["rows"],

                columns=converted["columns"]

            )

            registered = True

            return {

                **metadata,

                "original_size_mb": converted[
                    "original_size_mb"
                ],

                "parquet_size_mb": converted[
                    "parquet_size_mb"
                ],

                "storage_reduction": converted[
                    "storage_reduction"
                ],

                "status": "ready"

            }

        finally:

            Path(
                uploaded["path"]
            ).unlink(missing_ok=True)

            if converted and not registered:

                Path(
                    converted["path"]
                ).unlink(missing_ok=True)

    @router.post("/upload", status_code=201)
    async def upload_large_dataset(
        file: UploadFile = File(...)
    ):

        user_id = get_owner_id()

        with processing_slot():

            uploaded = await save_large_file(
                file
            )

            return await run_in_threadpool(
                process_uploaded_file,
                uploaded,
                user_id
            )

    # =================================
    # DATASET HISTORY
    # =================================

    @router.get("/datasets")
    def list_large_datasets():

        user_id = get_owner_id()

        with closing(connect()) as conn:

            rows = conn.execute("""
                SELECT

                    id,
                    filename,
                    rows,
                    columns,
                    size_bytes,
                    created_at

                FROM large_datasets

                WHERE owner_id = ?

                ORDER BY created_at DESC

            """, (user_id,)).fetchall()

        return [

            {
                **dict(row),
                "format": "parquet",
                "engine": "large"
            }

            for row in rows

        ]

    # =================================
    # DATASET PROFILE
    # =================================

    @router.get("/{dataset_id}/profile")
    def large_profile(dataset_id: str):

        with processing_slot():

            dataset = get_dataset(dataset_id)

            profile = profile_large_dataset(
                dataset["path"]
            )

            return {

                "id": dataset_id,

                "filename": dataset["filename"],

                "size_bytes": dataset["size_bytes"],

                **profile

            }

    # =================================
    # PAGINATED PREVIEW
    # =================================

    @router.get("/{dataset_id}/preview")
    def large_preview(

        dataset_id: str,

        page: int = Query(
            default=1,
            ge=1
        ),

        page_size: int = Query(
            default=20,
            ge=1,
            le=100
        )

    ):

        with processing_slot():

            dataset = get_dataset(dataset_id)

            result = preview_dataset(

                dataset["path"],

                page=page,

                page_size=page_size

            )

            return {
                "id": dataset_id,
                **result
            }

    # =================================
    # NUMERICAL STATISTICS
    # =================================

    @router.get("/{dataset_id}/statistics")
    def large_statistics(

        dataset_id: str,

        column: str

    ):

        with processing_slot():

            dataset = get_dataset(dataset_id)

            return numerical_statistics(

                dataset["path"],

                column

            )

    # =================================
    # FILTER DATASET
    # =================================

    @router.post("/{dataset_id}/filter")
    def large_filter(

        dataset_id: str,

        request: FilterRequest

    ):

        with processing_slot():

            dataset = get_dataset(dataset_id)

            return filter_dataset(

                dataset["path"],

                column=request.column,

                operator=request.operator,

                value=request.value,

                limit=request.limit

            )

    # =================================
    # GROUP BY AGGREGATION
    # =================================

    @router.post("/{dataset_id}/aggregate")
    def large_aggregate(

        dataset_id: str,

        request: AggregateRequest

    ):

        with processing_slot():

            dataset = get_dataset(dataset_id)

            return group_by_analysis(

                dataset["path"],

                group_column=request.group_column,

                value_column=request.value_column,

                aggregation=request.aggregation,

                limit=request.limit

            )

    # =================================
    # AUTOMATED CLEANING
    # =================================

    @router.post("/{dataset_id}/clean")
    def large_clean(

        dataset_id: str,

        request: CleaningRequest

    ):

        with processing_slot():

            dataset = get_dataset(dataset_id)

            user_id = get_owner_id()

            cleaned = clean_large_dataset(

                dataset["path"],

                numeric_strategy=request.numeric_strategy,

                categorical_strategy=request.categorical_strategy,

                remove_duplicates=request.remove_duplicates,

                drop_columns=request.drop_columns

            )

            try:

                metadata = register_dataset(

                    user_id=user_id,

                    dataset_id=cleaned["dataset_id"],

                    filename=(
                        "cleaned_" + dataset["filename"]
                    ),

                    path=cleaned["path"],

                    rows=cleaned["cleaned_rows"],

                    columns=cleaned["columns"]

                )

            except Exception:

                Path(
                    cleaned["path"]
                ).unlink(missing_ok=True)

                raise

            return {

                **metadata,

                "source_dataset_id": dataset_id,

                "removed_rows": cleaned[
                    "removed_rows"
                ],

                "missing_values": cleaned[
                    "missing_values"
                ],

                "completeness": cleaned[
                    "completeness"
                ],

                "cleaning_log": cleaned[
                    "cleaning_log"
                ],

                "status": "success"

            }

    # =================================
    # DELETE DATASET
    # =================================

    @router.delete("/{dataset_id}")
    def delete_large_dataset(dataset_id: str):

        with processing_slot():

            dataset = get_dataset(dataset_id)

            user_id = get_owner_id()

            with closing(connect()) as conn:

                cursor = conn.execute("""
                    DELETE FROM large_datasets

                    WHERE id = ?

                    AND owner_id = ?

                """, (

                    dataset_id,
                    user_id

                ))

                if cursor.rowcount != 1:

                    raise HTTPException(
                        404,
                        "Dataset not found"
                    )

                conn.commit()

            try:

                Path(
                    dataset["path"]
                ).unlink(missing_ok=True)

            except OSError:

                logger.exception(
                    "Dataset file cleanup failed"
                )

                return {
                    "id": dataset_id,
                    "message": "Dataset removed from history",
                    "storage_cleanup_pending": True
                }

            return {

                "id": dataset_id,

                "message": "Dataset deleted successfully"

            }

    return router
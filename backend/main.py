import os
import logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(name)s - %(message)s",
    force=True
)

logger = logging.getLogger("analyst.performance")

from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address
SLOW_API_THRESHOLD = 1.0
# API rate limiting
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=["120/minute"]
)

import time
from monitoring import get_system_metrics
from contextvars import ContextVar
from fastapi import Request
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer
)
security = HTTPBearer()
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
import io
import json
import sqlite3
import uuid
import zipfile
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np
import pandas as pd
import requests

from fastapi import (
    FastAPI, File, UploadFile,
    HTTPException, Body, Query, Depends
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph,
    Spacer, Table, TableStyle
)

from eda_engine import (
    profile_advanced,
    clean_advanced,
    eda_chart
)
from advanced_analytics import create_analytics_router
from ai_insights import (
    generate_insights,
    detect_anomalies,
    recommend_charts
)


# =====================================
# CONFIGURATION
# =====================================

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
# Upload security limits
MAX_UPLOAD_SIZE = 20 * 1024 * 1024  # 20 MB
MAX_XLSX_UNCOMPRESSED_SIZE = 100 * 1024 * 1024  # 100 MB

# Must match the existing SQLite database.
DATABASE_PATH = BASE_DIR / "analyst.db"

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = "gemini-3.5-flash-lite"
GEMINI_URL = (
    "https://generativelanguage.googleapis.com/v1beta/"
    f"models/{GEMINI_MODEL}:generateContent"
)


# =====================================
# FASTAPI APPLICATION
# =====================================

app = FastAPI(
    title="AI-Powered Automated Data Analyst",
    description="Complete Phase 1–5 Analytics API",
    version="5.0.0"
)
# Register rate limiting
app.state.limiter = limiter

app.add_exception_handler(
    RateLimitExceeded,
    _rate_limit_exceeded_handler
)

app.add_middleware(SlowAPIMiddleware)






# =====================================
# SQLITE DATABASE
# =====================================


def get_connection():
    conn = sqlite3.connect(
        DATABASE_PATH,
        timeout=30
    )

    conn.row_factory = sqlite3.Row

    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 30000")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA synchronous = NORMAL")

    return conn



def init_database():
    # Create the datasets table if it does not exist.
    with get_connection() as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS datasets (
                id TEXT PRIMARY KEY,
                filename TEXT NOT NULL,
                path TEXT NOT NULL,
                rows INTEGER NOT NULL,
                columns INTEGER NOT NULL,
                created_at TEXT
            )
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_datasets_created_at
            ON datasets(created_at)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_datasets_filename
            ON datasets(filename)
        """)

        conn.commit()


def dataset_schema():
    with get_connection() as conn:
        columns = conn.execute(
            "PRAGMA table_info(datasets)"
        ).fetchall()

    return {
        column["name"]: dict(column)
        for column in columns
    }


init_database()
# =====================================
# AUTHENTICATION AND DATASET OWNERSHIP
# =====================================

from auth_engine import make_auth_router

auth_router, get_current_user = make_auth_router(
    DATABASE_PATH,
    limiter
)

app.include_router(auth_router)


# Safely migrate the existing database.
with get_connection() as conn:

    if "owner_id" not in dataset_schema():

        conn.execute("""
            ALTER TABLE datasets
            ADD COLUMN owner_id TEXT
            REFERENCES users(id)
        """)

    conn.execute("""
        CREATE INDEX IF NOT EXISTS
        idx_datasets_owner
        ON datasets(owner_id)
    """)

    conn.commit()


# Store the authenticated user for each request.
request_owner = ContextVar(
    "request_owner",
    default=None
)


def owner_id():

    value = request_owner.get()

    if value is None:

        raise HTTPException(
            401,
            "Authentication required"
        )

    return value



@app.middleware("http")
async def authenticate_request(request: Request, call_next):
    start_time = time.perf_counter()
    auth_header = request.headers.get("Authorization", "")

    logger.info(
    "AUTH DEBUG | path=%s | header_present=%s | scheme=%s",
    request.url.path,
    bool(auth_header),
    auth_header.partition(" ")[0]
)

    public_get_routes = {
        "/",
        "/docs",
        "/redoc",
        "/openapi.json",
        "/docs/oauth2-redirect",

    }

    public_post_routes = {
        "/auth/login",
        "/auth/register"
    }

    if request.method == "OPTIONS":
        response = await call_next(request)

    elif (
        request.method == "GET"
        and request.url.path in public_get_routes
    ):
        response = await call_next(request)

    elif (
        request.method == "POST"
        and request.url.path in public_post_routes
    ):
        response = await call_next(request)

    else:
        scheme, _, token = request.headers.get(
            "Authorization", ""
        ).partition(" ")

        try:
            credentials = (
                HTTPAuthorizationCredentials(
                    scheme="Bearer",
                    credentials=token
                )
                if scheme.lower() == "bearer" and token
                else None
            )
            user = await run_in_threadpool(
    get_current_user,
    credentials
)


        except HTTPException as exc:
            return JSONResponse(
                {"detail": exc.detail},
                status_code=exc.status_code,
                headers=exc.headers
            )

        marker = request_owner.set(user["id"])

        try:
            response = await call_next(request)
        finally:
            request_owner.reset(marker)

    process_time = time.perf_counter() - start_time

    logger.info(
        "%s %s completed in %.3f seconds",
        request.method,
        request.url.path,
        process_time
    )

    if process_time > SLOW_API_THRESHOLD:
        logger.warning(
            "Slow API: %s %s took %.3f seconds",
            request.method,
            request.url.path,
            process_time
        )

    response.headers["X-Process-Time"] = str(
        round(process_time, 4)
    )

    return response





# =====================================
# HELPERS
# =====================================

def safe_value(value):
    if value is None:
        return None

    if isinstance(value, (pd.Timestamp, datetime)):
        return value.isoformat()

    if isinstance(value, pd.Timedelta):
        return str(value)

    if isinstance(value, np.generic):
        return safe_value(value.item())

    if isinstance(value, (float, np.floating)):
        if not np.isfinite(value):
            return None

    if isinstance(value, (list, dict, set)):
        return str(value)

    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass

    return value


def safe_records(df):
    return [
        {
            str(key): safe_value(value)
            for key, value in record.items()
        }
        for record in df.to_dict(orient="records")
    ]

def get_dataset_row(dataset_id):

    with get_connection() as conn:

        row = conn.execute(
            """
            SELECT *
            FROM datasets
            WHERE id = ?
            AND owner_id = ?
            """,
            (dataset_id, owner_id())
        ).fetchone()

    if row is None:

        raise HTTPException(
            status_code=404,
            detail="Dataset not found"
        )

    return dict(row)


def dataset_path(row):
    stored_path = row.get("path") or row.get("file_path")
    if not stored_path:
        raise HTTPException(500, "Dataset record has no saved file path")

    path = Path(stored_path)
    if not path.is_absolute():
        # Some previous versions stored paths relative to project root.
        candidates = [BASE_DIR / path, BASE_DIR.parent / path]
        path = next((candidate for candidate in candidates if candidate.is_file()), candidates[0])

    resolved = path.resolve()
    allowed_roots = (UPLOAD_DIR.resolve(), (BASE_DIR / "data").resolve())
    if not any(resolved.is_relative_to(root) for root in allowed_roots):
        raise HTTPException(500, "Dataset path is outside allowed storage directories")
    return resolved

def load_large_compatible_dataset(dataset_id):
    import pyarrow.parquet as pq

    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT *
            FROM large_datasets
            WHERE id = ?
            AND owner_id = ?
            """,
            (dataset_id, owner_id())
        ).fetchone()

    if row is None:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found"
        )

    metadata = dict(row)

    from query_engine import validate_dataset_path

    path = validate_dataset_path(metadata["path"])

    parquet_file = pq.ParquetFile(path)

    # Protect memory when using older analytics functions.
    max_rows = 500000
    max_bytes = 256 * 1024 * 1024

    if parquet_file.metadata.num_rows > max_rows:
        raise HTTPException(
            status_code=413,
            detail="This operation requires a scalable analytics endpoint."
        )

    total_bytes = sum(
        parquet_file.metadata.row_group(i).total_byte_size
        for i in range(parquet_file.metadata.num_row_groups)
    )

    if total_bytes > max_bytes:
        raise HTTPException(
            status_code=413,
            detail="Dataset exceeds the compatibility memory limit."
        )

    df = pd.read_parquet(path)

    return df, metadata


def load_dataset(dataset_id):

    try:
        row = get_dataset_row(dataset_id)

    except HTTPException as exc:

        if exc.status_code != 404:
            raise

        return load_large_compatible_dataset(dataset_id)

    path = dataset_path(row)

    if not path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Saved dataset file not found"
        )

    try:

        suffix = path.suffix.lower()

        if suffix in (".pkl", ".pickle"):
            # Only read trusted pickle files created by this application.
            df = pd.read_pickle(path)

        elif suffix == ".csv":
            df = pd.read_csv(path)

        elif suffix in (".xlsx", ".xls"):
            df = pd.read_excel(path)

        elif suffix == ".parquet":
            df = pd.read_parquet(path)

        else:
            raise ValueError(
                f"Unsupported stored dataset format: {suffix}"
            )

    except Exception:
        logger.exception("Unable to load dataset")
        raise HTTPException(
            status_code=500,
            detail="Unable to load dataset. Please try again."
    )

    if not isinstance(df, pd.DataFrame):
        raise HTTPException(
            status_code=500,
            detail="Invalid saved dataset"
        )

    return df, row
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://ai-powered-automated-data-analyst-eosin.vercel.app"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)




app.include_router(
    create_analytics_router(load_dataset)
)
from phase6_engine import make_phase6_router

app.include_router(
    make_phase6_router(
        load_dataset,
        lambda dataset_id: get_large_dataset_record(
            DATABASE_PATH,
            owner_id,
            dataset_id
        )
    )
)

# =====================================
# PHASE 7 — MULTI-COLUMN VISUALIZATION
# =====================================

from chart_builder import make_chart_router

app.include_router(make_chart_router(load_dataset))
# BUSINESS INTELLIGENCE REPORTS

from report_engine import make_report_router

app.include_router(make_report_router(load_dataset))
# AI SQL ANALYST

from sql_engine import make_sql_router

app.include_router(
    make_sql_router(
        load_dataset,
        lambda dataset_id: get_large_dataset_record(
            DATABASE_PATH,
            owner_id,
            dataset_id
        )
    )
)

# DATASET COMPARISON

from comparison_engine import make_comparison_router

app.include_router(
    make_comparison_router(load_dataset)

)
# =====================================
# PHASE 12 — LARGE DATASET ANALYTICS
# =====================================

from large_dataset_router import (
    make_large_dataset_router,
    get_large_dataset_record
)

app.include_router(

    make_large_dataset_router(

        DATABASE_PATH,

        owner_id

    )

)



def save_dataset(df, filename):
    # Match the ID type of the *existing* database, rather than assuming
    # cursor.lastrowid works for a UUID/TEXT primary key.
    schema = dataset_schema()
    id_type = str(schema["id"]["type"] or "").upper()
    integer_id = id_type == "INTEGER" and schema["id"]["pk"] == 1
    dataset_id = None if integer_id else str(uuid.uuid4())
    path = UPLOAD_DIR / f"{uuid.uuid4().hex}.pkl"
    df.to_pickle(path)

    values = {
        "filename": filename,
        "owner_id": owner_id(),
        "rows": int(len(df)),
        "columns": int(len(df.columns)),
        "created_at": datetime.now().isoformat(),
    }
    if "path" in schema:
        values["path"] = str(path)
    elif "file_path" in schema:
        values["file_path"] = str(path)
    else:
        path.unlink(missing_ok=True)
        raise RuntimeError("Database has no path or file_path column")
    if not integer_id:
        values["id"] = dataset_id

    # Preserve existing schema and fill any optional metadata columns.
    keys = list(values)
    placeholders = ", ".join("?" for _ in keys)
    column_names = ", ".join('"' + key + '"' for key in keys)
    try:
        with get_connection() as conn:
            cursor = conn.execute(
                f"INSERT INTO datasets ({column_names}) VALUES ({placeholders})",
                [values[key] for key in keys]
            )
            if integer_id:
                dataset_id = str(cursor.lastrowid)
            conn.commit()
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return dataset_id


def basic_profile(df):
    return {
        "rows": int(len(df)),
        "columns": int(len(df.columns)),
        "column_names": [str(c) for c in df.columns],
        "missing_values": int(df.isna().sum().sum()),
        "duplicate_rows": int(df.duplicated().sum()),
        "dtypes": {
            str(column): str(dtype)
            for column, dtype in df.dtypes.items()
        }
    }


def dataset_response(dataset_id):
    df, row = load_dataset(dataset_id)

    return {
        "id": str(dataset_id),
        "filename": row["filename"],
        "profile": basic_profile(df),
        "preview": safe_records(df.head(10))
    }


def pdf_table(rows):
    table = Table(rows, repeatRows=1)
    table.setStyle(TableStyle([
        (
            "BACKGROUND",
            (0, 0), (-1, 0),
            colors.HexColor("#0d9488")
        ),
        (
            "TEXTCOLOR",
            (0, 0), (-1, 0),
            colors.white
        ),
        (
            "GRID",
            (0, 0), (-1, -1),
            0.4, colors.grey
        ),
        (
            "PADDING",
            (0, 0), (-1, -1),
            9
        )
    ]))
    return table


# =====================================
# HEALTH CHECK
# =====================================

@app.get("/")
def home():
    return {
        "message": "AI-Powered Automated Data Analyst",
        "version": "5.0.0",
        "status": "running"
    }


# =====================================
# UPLOAD CSV / EXCEL
# =====================================



@app.post("/upload")
async def upload_dataset(
    file: UploadFile = File(...),
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    # 1. Safely extract the filename
    original_name = (file.filename or "").replace("\\", "/")
    filename = original_name.rsplit("/", 1)[-1].strip()

    if not filename or filename in (".", ".."):
        raise HTTPException(
            status_code=400,
            detail="Invalid filename"
        )

    extension = Path(filename).suffix.lower()

    # 2. Validate file extension
    if extension not in (".csv", ".xlsx"):
        raise HTTPException(
            status_code=400,
            detail="Only CSV and XLSX files are supported"
        )

    # 3. Read with a strict size limit
    try:
        content = await file.read(MAX_UPLOAD_SIZE + 1)
    finally:
        await file.close()

    if not content:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty"
        )

    if len(content) > MAX_UPLOAD_SIZE:
        raise HTTPException(
            status_code=413,
            detail="Maximum file size is 20 MB"
        )

    # 4. Validate actual file content
    if extension == ".csv":
        if b"\x00" in content:
            raise HTTPException(
                status_code=400,
                detail="Invalid CSV file content"
            )

    elif extension == ".xlsx":
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as archive:

                names = set(archive.namelist())

                required_files = {
                    "[Content_Types].xml",
                    "xl/workbook.xml"
                }

                if not required_files.issubset(names):
                    raise HTTPException(
                        status_code=400,
                        detail="Invalid Excel workbook"
                    )

                # Protect against oversized decompressed workbooks
                total_uncompressed = sum(
                    item.file_size
                    for item in archive.infolist()
                )

                if total_uncompressed > MAX_XLSX_UNCOMPRESSED_SIZE:
                    raise HTTPException(
                        status_code=413,
                        detail="Excel file expands beyond the allowed limit"
                    )

                # Reject encrypted archive entries
                if any(
                    item.flag_bits & 0x1
                    for item in archive.infolist()
                ):
                    raise HTTPException(
                        status_code=400,
                        detail="Encrypted Excel files are not supported"
                    )

        except HTTPException:
            raise

        except Exception:
            raise HTTPException(
                status_code=400,
                detail="Invalid or corrupted Excel file"
            )

    # 5. Parse the dataset
    try:
        if extension == ".csv":
            df = pd.read_csv(io.BytesIO(content))
        else:
            df = pd.read_excel(io.BytesIO(content))

        if df.empty or len(df.columns) == 0:
            raise ValueError("Dataset is empty")

        df.columns = [str(column) for column in df.columns]

        if not df.columns.is_unique:
            raise ValueError("Duplicate column names")

    except Exception:
        logger.exception("Unable to read uploaded file")

        raise HTTPException(
            status_code=400,
            detail="Unable to read file. Please upload a valid, non-empty CSV or Excel file."
        )

    # 6. Save using existing ownership and database logic
    try:
        dataset_id = save_dataset(df, filename)

        return dataset_response(dataset_id)

    except HTTPException:
        raise

    except Exception:
        logger.exception("Unable to save dataset")

        raise HTTPException(
            status_code=500,
            detail="Unable to save dataset. Please try again."
        )


# =====================================
# DATASET HISTORY
# =====================================

@app.get("/datasets")
async def get_datasets(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):

    with get_connection() as conn:

        rows = conn.execute("""
            SELECT
                id,
                filename,
                rows,
                columns,
                created_at

            FROM datasets

            WHERE owner_id = ?

            ORDER BY id DESC

        """, (owner_id(),)).fetchall()

    return [
        {
            **dict(row),
            "id": str(row["id"])
        }
        for row in rows
        if row["id"] is not None
    ]


# =====================================
# PROFILE
# =====================================

@app.get("/datasets/{dataset_id}/profile")
def get_profile(dataset_id: str):
    df, _ = load_dataset(dataset_id)
    return basic_profile(df)


# =====================================
# PAGINATED PREVIEW
# =====================================

@app.get("/datasets/{dataset_id}/preview")
def preview_dataset(
    dataset_id: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100)
):
    df, _ = load_dataset(dataset_id)

    total_rows = len(df)
    total_pages = max(
        1,
        (total_rows + page_size - 1) // page_size
    )

    start = (page - 1) * page_size
    rows = safe_records(df.iloc[start:start + page_size])

    return {
        "id": dataset_id,
        "page": page,
        "page_size": page_size,
        "total_rows": total_rows,
        "total_pages": total_pages,
        "columns": list(df.columns),
        "preview": rows,
        "data": rows
    }


# =====================================
# DELETE DATASET
# =====================================

@app.delete("/datasets/{dataset_id}")
def delete_dataset(dataset_id: str):

    row = get_dataset_row(dataset_id)

    path = dataset_path(row)

    with get_connection() as conn:

        cursor = conn.execute(
            """
            DELETE FROM datasets
            WHERE id = ?
            AND owner_id = ?
            """,
            (dataset_id, owner_id())
        )

        if cursor.rowcount != 1:
            raise HTTPException(
                404, "Dataset not found"
            )

        conn.commit()

    if path.exists():
        path.unlink()

    return {
        "message": "Dataset deleted successfully",
        "id": dataset_id
    }

# =====================================
# PHASE 3 — ADVANCED PROFILING
# =====================================

@app.get("/datasets/{dataset_id}/advanced-profile")
def advanced_profile(dataset_id: str):
    df, _ = load_dataset(dataset_id)
    return profile_advanced(df)


# =====================================
# PHASE 3 — AUTOMATED CLEANING
# =====================================

@app.post("/datasets/{dataset_id}/clean")
def clean_dataset(
    dataset_id: str,
    options: dict = Body(default={})
):
    df, row = load_dataset(dataset_id)

    try:
        cleaned, cleaning_log = clean_advanced(
            df,
            numeric_strategy=options.get(
                "numeric_strategy", "median"
            ),
            categorical_strategy=options.get(
                "categorical_strategy", "mode"
            ),
            remove_duplicates=options.get(
                "remove_duplicates", True
            ),
            outlier_strategy=options.get(
                "outlier_strategy", "none"
            )
        )
    except Exception:
        logger.exception("Dataset cleaning failed")
        raise HTTPException(
            status_code=400,
            detail="Dataset cleaning failed. Please check your cleaning options."
    )

    new_id = save_dataset(
        cleaned,
        f"cleaned_{row['filename']}"
    )

    return {
        **dataset_response(new_id),
        "source_dataset_id": dataset_id,
        "cleaning_log": cleaning_log
    }


# =====================================
# PHASE 3 — EDA
# =====================================

@app.get("/datasets/{dataset_id}/eda")
def get_eda(
    dataset_id: str,
    column: str,
    kind: str = "frequency"
):
    df, _ = load_dataset(dataset_id)

    if column not in df.columns:
        raise HTTPException(400, "Column not found")

    try:
        result = eda_chart(df, column, kind=kind)
    except Exception:
        logger.exception("EDA generation failed")
        raise HTTPException(
            status_code=400,
            detail="Unable to generate EDA. Please check the selected column and chart type."
        )

    return {
        "column": column,
        "kind": kind,
        "data": result
    }


# =====================================
# BASIC CHART
# =====================================

@app.get("/datasets/{dataset_id}/chart")
def get_chart(dataset_id: str, column: str):
    df, _ = load_dataset(dataset_id)

    if column not in df.columns:
        raise HTTPException(400, "Column not found")

    result = eda_chart(df, column, kind="frequency")

    return {
        "column": column,
        "data": result
    }


# =====================================
# OLLAMA AI CHAT
# =====================================

class QuestionRequest(BaseModel):
    question: str


@app.post("/datasets/{dataset_id}/ask")
def ask_ai(dataset_id: str, request: QuestionRequest):
    df, row = load_dataset(dataset_id)

    context = {
        "filename": row["filename"],
        "profile": basic_profile(df),
        "sample": safe_records(df.head(5))
    }

    prompt = f"""
You are a professional data analyst.

Dataset information:
{json.dumps(context, default=str)}

Question:
{request.question}

Answer using only the supplied information.
If the question requires a calculation that is
not supplied, say so instead of guessing.
"""


    try:
        response = None

        for attempt in range(3):
            response = requests.post(
                GEMINI_URL,
                headers={
                    "Content-Type": "application/json",
                    "x-goog-api-key": GEMINI_API_KEY
                },
                json={
                    "contents": [
                        {
                            "parts": [
                                {"text": prompt}
                            ]
                        }
                    ],
                    "generationConfig": {
                        "temperature": 0
                    }
                },
                timeout=180
            )

            if response.status_code in (429, 500, 502, 503, 504):
                if attempt < 2:
                    delay = 2 * (attempt + 1)

                    logger.warning(
                        "Gemini temporarily unavailable. "
                        "Retrying attempt %s in %s seconds.",
                        attempt + 2,
                        delay
                    )

                    time.sleep(delay)
                    continue

            response.raise_for_status()
            break

        data = response.json()

        summary = (
            data["candidates"][0]
            ["content"]["parts"][0]["text"].strip()
        )

        return {
            "answer": summary,
            "summary": summary,
            "model": GEMINI_MODEL
        }

    except requests.HTTPError as exc:
        status = (
            exc.response.status_code
            if exc.response is not None
            else "unknown"
        )
        error_body = (
            exc.response.text[:2000]
            if exc.response is not None
            else str(exc)
        )
        print(
            f"GEMINI SUMMARY ERROR {status}: {error_body}",
            flush=True
        )
        logger.error(
            "Gemini Ask AI HTTP error %s: %s",
            status,
            error_body
        )

        raise HTTPException(
            status_code=503,
            detail="Gemini service request failed. Check backend logs."
        )

    except requests.RequestException:
        logger.exception("Gemini Ask AI connection failed")
        raise HTTPException(
            status_code=503,
            detail="Gemini service is currently unavailable."
        )

    except (KeyError, IndexError, TypeError):
        logger.exception("Gemini Ask AI returned an unexpected response")
        raise HTTPException(
            status_code=502,
            detail="Gemini returned an unexpected response."
        )

# =====================================
# BASIC PDF REPORT
# =====================================

@app.get("/datasets/{dataset_id}/report")
def generate_report(dataset_id: str):
    df, row = load_dataset(dataset_id)
    profile = basic_profile(df)

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    styles = getSampleStyleSheet()

    story = [
        Paragraph(
            "AI-Powered Data Analysis Report",
            styles["Title"]
        ),
        Spacer(1, 15),
        Paragraph(
            "Dataset: " + escape(row["filename"]),
            styles["Normal"]
        ),
        Spacer(1, 15),
        pdf_table([
            ["Metric", "Value"],
            ["Rows", str(profile["rows"])],
            ["Columns", str(profile["columns"])],
            ["Missing Cells", str(profile["missing_values"])],
            ["Duplicate Rows", str(profile["duplicate_rows"])]
        ]),
        Spacer(1, 20),
        Paragraph("Column Information", styles["Heading2"])
    ]

    for column in df.columns:
        story.append(
            Paragraph(
                escape(str(column)) + ": " +
                escape(str(df[column].dtype)),
                styles["Normal"]
            )
        )

    doc.build(story)
    buffer.seek(0)

    return StreamingResponse(
        buffer,
        media_type="application/pdf",
        headers={
            "Content-Disposition":
            f'attachment; filename="report_{dataset_id}.pdf"'
        }
    )


# =====================================
# PHASE 5 — AUTOMATIC INSIGHTS
# =====================================

@app.get("/datasets/{dataset_id}/insights")
def get_ai_insights(dataset_id: str):
    df, _ = load_dataset(dataset_id)

    try:
        return generate_insights(df)

    except Exception:
        logger.exception("Insight generation failed")
        raise HTTPException(
            status_code=500,
            detail="Unable to generate insights. Please try again."
        )

# =====================================
# PHASE 5 — ANOMALY DETECTION
# =====================================

@app.get("/datasets/{dataset_id}/anomalies")
def get_anomalies(
    dataset_id: str,
    contamination: float = Query(
        default=0.05, ge=0.001, le=0.25
    )
):
    df, _ = load_dataset(dataset_id)

    try:
        return detect_anomalies(
            df,
            contamination=contamination
        )
    except Exception:
        logger.exception("Anomaly detection failed")
        raise HTTPException(
            status_code=400,
            detail="Unable to perform anomaly detection. Please try again."
    )


# =====================================
# PHASE 5 — CHART RECOMMENDATIONS
# =====================================

@app.get("/datasets/{dataset_id}/chart-recommendations")
def get_chart_recommendations(dataset_id: str):
    df, _ = load_dataset(dataset_id)

    return {
        "recommendations": recommend_charts(df)
    }


# =====================================
# PHASE 5 — OLLAMA EXECUTIVE SUMMARY
# =====================================

@app.get("/datasets/{dataset_id}/ai-summary")
def get_ai_summary(dataset_id: str):
    df, row = load_dataset(dataset_id)
    calculated = generate_insights(df)

    prompt = f"""
You are a senior data analyst.

Dataset: {row["filename"]}

Verified calculated findings:
{json.dumps(calculated, default=str)}

Write:
1. Executive summary
2. Data quality findings
3. Numeric observations
4. Practical recommendations

Use only the provided statistics.
Do not invent values, trends, or causal claims.
"""

    try:
        response = requests.post(
            GEMINI_URL,
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": GEMINI_API_KEY
            },
            json={
                "contents": [
                    {
                        "parts": [
                            {"text": prompt}
                        ]
                    }
                ],
                "generationConfig": {
                    "temperature": 0
                }
            },
            timeout=180
        )

        response.raise_for_status()
        data = response.json()

        summary = (
            data["candidates"][0]
            ["content"]["parts"][0]["text"].strip()
        )

        return {
            "summary": summary,
            "model": GEMINI_MODEL
        }
    except requests.HTTPError as exc:
        status = (
            exc.response.status_code
            if exc.response is not None
            else "unknown"
        )
        error_body = (
            exc.response.text[:2000]
            if exc.response is not None
            else str(exc)
        )
        print(
            f"GEMINI SUMMARY ERROR {status}: {error_body}",
            flush=True
        )

        logger.error(
            "Gemini executive summary HTTP error %s: %s",
            status,
            error_body
        )

        raise HTTPException(
            status_code=503,
            detail="Gemini executive summary request failed. Check backend logs."
        )

    except requests.RequestException:
        logger.exception("Gemini executive summary connection failed")
        raise HTTPException(
            status_code=503,
            detail="AI summary service is currently unavailable. Please try again later."
        )

    except (KeyError, IndexError, TypeError):
        logger.exception("Gemini returned an unexpected executive summary response")
        raise HTTPException(
            status_code=502,
            detail="Gemini returned an unexpected response."
        )

    
    
@app.get("/system/metrics")
def system_metrics():
    return {
        "status": "healthy",
        "metrics": get_system_metrics()
    }

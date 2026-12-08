import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

# Configurable upload capacity
MAX_UPLOAD_GB = float(
    os.getenv("MAX_UPLOAD_GB", "5")
)

MAX_UPLOAD_BYTES = int(
    MAX_UPLOAD_GB * 1024 ** 3
)

# Read files in 8 MB chunks
CHUNK_SIZE = 8 * 1024 * 1024

# Minimum free disk space to preserve
MIN_FREE_DISK_BYTES = 2 * 1024 ** 3

# Storage directories
STORAGE_DIR = BASE_DIR / "storage"

RAW_DIR = STORAGE_DIR / "raw"

PARQUET_DIR = STORAGE_DIR / "parquet"

TEMP_DIR = STORAGE_DIR / "temp"

for directory in (
    RAW_DIR,
    PARQUET_DIR,
    TEMP_DIR
):
    directory.mkdir(
        parents=True,
        exist_ok=True
    )

# Supported large file formats
ALLOWED_EXTENSIONS = {
    ".csv",
    ".xlsx",
    ".parquet"
}
REDIS_URL = os.getenv(
    "REDIS_URL",
    "redis://127.0.0.1:6379/0"
)

JOB_TIMEOUT = 3600

QUEUE_NAME = "dataset_processing"
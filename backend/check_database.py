
import sqlite3
from pathlib import Path

db = Path(__file__).resolve().parent / "analyst.db"

print("Database:", db)
print("Exists:", db.exists())

if not db.exists():
    raise SystemExit("Database file not found")

conn = sqlite3.connect(db)

tables = conn.execute(
    "SELECT name FROM sqlite_master WHERE type='table'"
).fetchall()

print("Tables:", tables)

if ("datasets",) in tables:
    columns = conn.execute(
        "PRAGMA table_info(datasets)"
    ).fetchall()

    print("Dataset columns:")
    for col in columns:
        print(col[1], col[2])

    rows = conn.execute(
        "SELECT * FROM datasets LIMIT 5"
    ).fetchall()

    print("Sample dataset records:")
    for row in rows:
        print(row)

conn.close()

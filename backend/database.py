"""
Database connection and session management.
Uses SQLite for development, switchable to PostgreSQL for production.
"""
import sqlite3
import os
from pathlib import Path

SCHEMA_DIR = Path(os.environ.get("SCHEMA_DIR", Path(__file__).resolve().parent / "sql"))
DATA_DIR = Path(os.environ.get("DATA_DIR", Path(__file__).resolve().parent / "data"))
DB_PATH = os.environ.get("DATABASE_URL", str(DATA_DIR / "paraguay_calc.db"))
# Ensure data directory exists
DATA_DIR.mkdir(parents=True, exist_ok=True)


def get_connection() -> sqlite3.Connection:
    """Return a new database connection with WAL mode and foreign keys enabled."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    """Run schema migration. Called once at startup."""
    schema_path = SCHEMA_DIR / "001_schema.sql"
    if not schema_path.exists():
        # Fallback: look for sql dir relative to cwd
        schema_path = Path("sql") / "001_schema.sql"
    if schema_path.exists():
        conn = get_connection()
        try:
            conn.executescript(schema_path.read_text(encoding="utf-8"))
            conn.commit()
        finally:
            conn.close()

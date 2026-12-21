"""SQLite connection helper: foreign keys must be enabled on every connection."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from src.etl.loader import DB_PATH


def connect(db_path: Path = DB_PATH) -> sqlite3.Connection:
    """Open nifty100.db with foreign keys on and name-based row access."""
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row
    return conn

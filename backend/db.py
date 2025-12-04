"""
Database utilities for the Finance Dashboard.
Keeps all DB-related code in one place.
"""

import os
import sqlite3

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "finance.db")


def get_connection():
    """Return a new SQLite connection to the finance DB."""
    return sqlite3.connect(DB_PATH)


def init_db():
    """Create the expenses table if it doesn't already exist."""
    conn = get_connection()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            amount REAL,
            category TEXT,
            description TEXT,
            date TEXT
        )
        """
    )
    conn.close()

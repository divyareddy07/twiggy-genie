import sqlite3
from pathlib import Path

# Get the database folder location
BASE_DIR = Path(__file__).resolve().parent

# Database file location
DATABASE_PATH = BASE_DIR / "twiggy.db"


def get_connection():
    connection = sqlite3.connect(DATABASE_PATH)

    # Enable foreign-key protection
    connection.execute("PRAGMA foreign_keys = ON")

    # Return database rows in dictionary-like format
    connection.row_factory = sqlite3.Row

    return connection
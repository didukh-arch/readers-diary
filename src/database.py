import sqlite3
from pathlib import Path


DATABASE_DIRECTORY = Path(__file__).resolve().parent / "data"
DATABASE_PATH = DATABASE_DIRECTORY / "diary.db"


def get_database_connection() -> sqlite3.Connection:
    DATABASE_DIRECTORY.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_database() -> None:
    with get_database_connection() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                title TEXT NOT NULL,
                text TEXT NOT NULL
            )
            """
        )

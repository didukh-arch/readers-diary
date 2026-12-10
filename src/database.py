import sqlite3
from datetime import date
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


def create_entry(entry_date: str, title: str, text: str) -> None:
    title = (title or "").strip()
    text = (text or "").strip()
    entry_date = (entry_date or "").strip()
    if not title:
        raise ValueError("Заголовок обов'язковий.")

    try:
        parsed_date = date.fromisoformat(entry_date)
    except (TypeError, ValueError):
        raise ValueError("Введіть коректну дату.")

    if parsed_date > date.today():
        raise ValueError("Дата запису не може бути в майбутньому.")

    with get_database_connection() as connection:
        connection.execute(
            "INSERT INTO entries (date, title, text) VALUES (?, ?, ?)",
            (entry_date, title, text),
        )


def get_entries() -> list[sqlite3.Row]:
    with get_database_connection() as connection:
        return connection.execute(
            """
            SELECT id, date, title, text
            FROM entries
            ORDER BY date(date) DESC, id DESC
            """
        ).fetchall()


def get_entry(entry_id: int) -> sqlite3.Row | None:
    with get_database_connection() as connection:
        return connection.execute(
            "SELECT id, date, title, text FROM entries WHERE id = ?",
            (entry_id,),
        ).fetchone()


def update_entry(
    entry_id: int,
    entry_date: str,
    title: str,
    text: str,
) -> None:
    title = (title or "").strip()
    text = (text or "").strip()
    entry_date = (entry_date or "").strip()

    if not title:
        raise ValueError("Заголовок обов'язковий.")

    try:
        parsed_date = date.fromisoformat(entry_date)
    except (TypeError, ValueError):
        raise ValueError("Введіть коректну дату.")

    if parsed_date > date.today():
        raise ValueError("Дата запису не може бути в майбутньому.")

    with get_database_connection() as connection:
        connection.execute(
            """
            UPDATE entries
            SET date = ?, title = ?, text = ?
            WHERE id = ?
            """,
            (entry_date, title, text, entry_id),
        )


def delete_entry(entry_id: int) -> None:
    with get_database_connection() as connection:
        connection.execute(
            "DELETE FROM entries WHERE id = ?",
            (entry_id,),
        )

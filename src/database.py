import sqlite3
from datetime import date
from pathlib import Path


DATABASE_DIRECTORY = Path(__file__).resolve().parent / "data"
DATABASE_PATH = DATABASE_DIRECTORY / "diary.db"


def validate_entry(title: str, entry_date: str) -> tuple[bool, str | None]:
    title = (title or "").strip()
    entry_date = (entry_date or "").strip()

    if not title:
        return False, "Заголовок обов'язковий."

    try:
        parsed_date = date.fromisoformat(entry_date)
    except (TypeError, ValueError):
        return False, "Введіть коректну дату."

    if parsed_date > date.today():
        return False, "Дата запису не може бути в майбутньому."

    return True, None


def sort_entries_by_date(entries: list[sqlite3.Row]) -> list[sqlite3.Row]:
    return sorted(entries, key=lambda entry: entry["date"], reverse=True)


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
        columns = [row[1] for row in connection.execute("PRAGMA table_info(entries)").fetchall()]
        if "summary" not in columns:
            connection.execute("ALTER TABLE entries ADD COLUMN summary TEXT NOT NULL DEFAULT ''")


def create_entry(entry_date: str, title: str, text: str, summary: str = "") -> None:
    title = (title or "").strip()
    text = (text or "").strip()
    summary = (summary or "").strip()
    entry_date = (entry_date or "").strip()
    is_valid, validation_error = validate_entry(title, entry_date)
    if not is_valid:
        raise ValueError(validation_error)

    with get_database_connection() as connection:
        connection.execute(
            "INSERT INTO entries (date, title, text, summary) VALUES (?, ?, ?, ?)",
            (entry_date, title, text, summary),
        )


def get_entries() -> list[sqlite3.Row]:
    with get_database_connection() as connection:
        entries = connection.execute(
            """
            SELECT id, date, title, text, summary
            FROM entries
            ORDER BY id DESC
            """
        ).fetchall()
    return sort_entries_by_date(entries)


def get_entry(entry_id: int) -> sqlite3.Row | None:
    with get_database_connection() as connection:
        return connection.execute(
            "SELECT id, date, title, text, summary FROM entries WHERE id = ?",
            (entry_id,),
        ).fetchone()


def update_entry(
    entry_id: int,
    entry_date: str,
    title: str,
    text: str,
    summary: str | None = None,
) -> None:
    title = (title or "").strip()
    text = (text or "").strip()
    entry_date = (entry_date or "").strip()
    is_valid, validation_error = validate_entry(title, entry_date)
    if not is_valid:
        raise ValueError(validation_error)

    with get_database_connection() as connection:
        if summary is None:
            connection.execute(
                """
                UPDATE entries
                SET date = ?, title = ?, text = ?
                WHERE id = ?
                """,
                (entry_date, title, text, entry_id),
            )
        else:
            connection.execute(
                """
                UPDATE entries
                SET date = ?, title = ?, text = ?, summary = ?
                WHERE id = ?
                """,
                (entry_date, title, text, summary.strip(), entry_id),
            )


def delete_entry(entry_id: int) -> None:
    with get_database_connection() as connection:
        connection.execute(
            "DELETE FROM entries WHERE id = ?",
            (entry_id,),
        )
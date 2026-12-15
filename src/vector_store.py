import os
from urllib.parse import urlparse

import pg8000.dbapi
from dotenv import load_dotenv

load_dotenv()


def build_chunk_text(entry_date: str, title: str, text: str) -> str:
    return f"Дата: {entry_date}. Заголовок: {title}. Текст: {text}"


def _format_vector(vector: list[float]) -> str:
    return "[" + ",".join(str(float(x)) for x in vector) + "]"


class VectorStore:
    def __init__(self):
        db_url = os.getenv("RAG_DB_URL")
        if not db_url:
            raise RuntimeError("Не знайдено RAG_DB_URL у файлі .env")

        parsed = urlparse(db_url)
        self.conn = pg8000.dbapi.connect(
            user=parsed.username or "postgres",
            password=parsed.password or "postgres",
            host=parsed.hostname or "localhost",
            port=parsed.port or 5433,
            database=parsed.path.lstrip("/") or "postgres",
        )
        self.conn.autocommit = True

    def save(self, record_id: int, content: str, vector: list[float]) -> None:
        vec_str = _format_vector(vector)
        cur = self.conn.cursor()
        try:
            cur.execute(
                """
                INSERT INTO record_embeddings (record_id, content, embedding)
                VALUES (%s, %s, %s::vector)
                ON CONFLICT (record_id)
                DO UPDATE SET content = EXCLUDED.content, embedding = EXCLUDED.embedding
                """,
                (record_id, content, vec_str),
            )
        finally:
            cur.close()

    def delete(self, record_id: int) -> None:
        cur = self.conn.cursor()
        try:
            cur.execute(
                "DELETE FROM record_embeddings WHERE record_id = %s",
                (record_id,),
            )
        finally:
            cur.close()

    def search(self, question_vector: list[float], k: int = 3) -> list[str]:
        vec_str = _format_vector(question_vector)
        cur = self.conn.cursor()
        try:
            cur.execute(
                "SELECT content FROM record_embeddings ORDER BY embedding <=> %s::vector LIMIT %s",
                (vec_str, k),
            )
            rows = cur.fetchall()
        finally:
            cur.close()
        return [row[0] for row in rows]
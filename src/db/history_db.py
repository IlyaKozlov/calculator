import sqlite3
from pathlib import Path
from time import time

SESSION_TTL = 60 * 60 * 24 * 7

from db.abstract_db import AbstractDb


class HistoryDb(AbstractDb):
    _path = Path(__file__).parent / "History.db"

    def __init__(self):
        self._create_table()

    def _get_connection(self):
        print(f"DB PATH: {self._path}")
        print(f"DB EXISTS: {self._path.exists()}")
        return sqlite3.connect(self._path)

    def _create_table(self):
        connection = self._get_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
                CREATE TABLE IF NOT EXISTS calculations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    first_number REAL NOT NULL,
                    operation TEXT NOT NULL,
                    second_number REAL NOT NULL,
                    timestamp REAL NOT NULL,
                    session_id TEXT NOT NULL DEFAULT 'default',
                    user_id INTEGER
                )
            """
        )

        columns = [row[1] for row in cursor.execute("PRAGMA table_info(calculations)")]
        if "session_id" not in columns:
            cursor.execute("ALTER TABLE calculations ADD COLUMN session_id TEXT NOT NULL DEFAULT 'default'")
        if "user_id" not in columns:
            cursor.execute("ALTER TABLE calculations ADD COLUMN user_id INTEGER")
        cursor.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL, created_at REAL NOT NULL)")
        cursor.execute("CREATE TABLE IF NOT EXISTS sessions (id INTEGER PRIMARY KEY AUTOINCREMENT, token_hash TEXT NOT NULL UNIQUE, user_id INTEGER NOT NULL, created_at REAL NOT NULL, expires_at REAL NOT NULL)")

        connection.commit()
        connection.close()

    def create_user(self, username: str, password_hash: str) -> int:
        connection = self._get_connection()
        cursor = connection.cursor()
        cursor.execute("INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)", (username, password_hash, time()))
        user_id = cursor.lastrowid
        connection.commit()
        connection.close()
        return user_id

    def get_user(self, username: str) -> dict | None:
        connection = self._get_connection()
        row = connection.execute("SELECT id, username, password_hash FROM users WHERE username = ?", (username,)).fetchone()
        connection.close()
        return {"id": row[0], "username": row[1], "password_hash": row[2]} if row else None

    def create_session(self, token_hash: str, user_id: int) -> None:
        connection = self._get_connection()
        now = time()
        connection.execute("INSERT INTO sessions (token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)", (token_hash, user_id, now, now + SESSION_TTL))
        connection.commit()
        connection.close()

    def get_session_user(self, token_hash: str) -> dict | None:
        connection = self._get_connection()
        row = connection.execute("SELECT users.id, users.username FROM sessions JOIN users ON users.id = sessions.user_id WHERE sessions.token_hash = ? AND sessions.expires_at > ?", (token_hash, time())).fetchone()
        connection.close()
        return {"id": row[0], "username": row[1]} if row else None

    def delete_session(self, token_hash: str) -> None:
        connection = self._get_connection()
        connection.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
        connection.commit()
        connection.close()

    def history_save(
        self, first_number: float, operation: str, second_number: float, user_id: int
    ):
        connection = self._get_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
                        INSERT INTO calculations (first_number, operation, second_number, timestamp, user_id)
            VALUES (?, ?, ?, ?, ?)
            """
            , (first_number, operation, second_number, time(), user_id),

        )

        connection.commit()
        connection.close()

    def history_clear(self, user_id: int):
        connection = self._get_connection()
        connection.execute("DELETE FROM calculations WHERE user_id = ?", (user_id,))
        connection.commit()
        connection.close()

    def history_load(
        self, user_id: int, operation: str | None = None
    ) -> list[dict]:
        connection = self._get_connection()
        cursor = connection.cursor()
        conditions = []
        parameters = []
        if operation is not None:
            conditions.append("operation = ?")
            parameters.append(operation)
        conditions.append("user_id = ?")
        parameters.append(user_id)

        query = """
            SELECT first_number, operation, second_number, timestamp
            FROM calculations
        """
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        query += " ORDER BY id"
        cursor.execute(query, parameters)

        rows = cursor.fetchall()
        connection.close()

        return [
            {
                "first_number": row[0],
                "operation": row[1],
                "second_number": row[2],
                "timestamp": row[3]
            }
            for row in rows
        ]



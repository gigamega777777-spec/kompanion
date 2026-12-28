"""Storage — работа с SQLite.

Хранит диалоги и сообщения локально. Все операции обёрнуты в транзакции, чтобы
не допустить повреждения истории при ошибках приложения.

Схема:
    dialogues(id TEXT PRIMARY KEY, title TEXT, created_at TEXT)
    messages(id TEXT PRIMARY KEY, dialogue_id TEXT, role TEXT, text TEXT,
             created_at TEXT, FOREIGN KEY(dialogue_id) REFERENCES dialogues(id))
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterator, List, Optional
import uuid


@dataclass
class Dialogue:
    id: str
    title: str
    created_at: str


@dataclass
class Message:
    id: str
    dialogue_id: str
    role: str  # "user" | "assistant" | "system"
    text: str
    created_at: str


class StorageError(Exception):
    """Ошибка работы с хранилищем."""


class DialogueStorage:
    """Обёртка над SQLite для диалогов и сообщений."""

    def __init__(self, db_path: str = "data/kompanion.db") -> None:
        self.db_path = os_path = db_path
        directory = os.path.dirname(os_path)
        if directory and not os.path.exists(directory):
            os.makedirs(directory, exist_ok=True)
        self._init_db()

    # --- внутренние helpers --------------------------------------------------

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30, isolation_level=None)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS dialogues (
                    id        TEXT PRIMARY KEY,
                    title     TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS messages (
                    id          TEXT PRIMARY KEY,
                    dialogue_id TEXT NOT NULL,
                    role        TEXT NOT NULL,
                    text        TEXT NOT NULL,
                    created_at  TEXT NOT NULL,
                    FOREIGN KEY(dialogue_id) REFERENCES dialogues(id) ON DELETE CASCADE
                );
                CREATE INDEX IF NOT EXISTS idx_messages_dialogue
                    ON messages(dialogue_id, created_at);
                """
            )

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        conn = self._connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    # --- диалоги -------------------------------------------------------------

    def create_dialogue(self, title: str = "Новый диалог") -> Dialogue:
        dialogue_id = str(uuid.uuid4())
        now = _now_iso()
        with self._transaction() as conn:
            conn.execute(
                "INSERT INTO dialogues(id, title, created_at) VALUES (?, ?, ?)",
                (dialogue_id, title, now),
            )
        return Dialogue(id=dialogue_id, title=title, created_at=now)

    def list_dialogues(self) -> List[Dialogue]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, title, created_at FROM dialogues ORDER BY created_at DESC"
            ).fetchall()
        return [Dialogue(id=r["id"], title=r["title"], created_at=r["created_at"]) for r in rows]

    def get_dialogue(self, dialogue_id: str) -> Optional[Dialogue]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id, title, created_at FROM dialogues WHERE id = ?",
                (dialogue_id,),
            ).fetchone()
        if row is None:
            return None
        return Dialogue(id=row["id"], title=row["title"], created_at=row["created_at"])

    def update_dialogue_title(self, dialogue_id: str, title: str) -> None:
        with self._transaction() as conn:
            cur = conn.execute(
                "UPDATE dialogues SET title = ? WHERE id = ?", (title, dialogue_id)
            )
            if cur.rowcount == 0:
                raise StorageError(f"Диалог {dialogue_id} не найден")

    def delete_dialogue(self, dialogue_id: str) -> None:
        """Удаляет диалог и все его сообщения (каскадно через FK + ON DELETE CASCADE)."""
        with self._transaction() as conn:
            cur = conn.execute("DELETE FROM dialogues WHERE id = ?", (dialogue_id,))
            if cur.rowcount == 0:
                raise StorageError(f"Диалог {dialogue_id} не найден")

    # --- сообщения -----------------------------------------------------------

    def add_message(
        self, dialogue_id: str, role: str, text: str
    ) -> Message:
        message_id = str(uuid.uuid4())
        now = _now_iso()
        with self._transaction() as conn:
            cur = conn.execute(
                "SELECT 1 FROM dialogues WHERE id = ?", (dialogue_id,)
            )
            if cur.fetchone() is None:
                raise StorageError(f"Диалог {dialogue_id} не найден")
            conn.execute(
                "INSERT INTO messages(id, dialogue_id, role, text, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (message_id, dialogue_id, role, text, now),
            )
        return Message(
            id=message_id,
            dialogue_id=dialogue_id,
            role=role,
            text=text,
            created_at=now,
        )

    def get_messages(self, dialogue_id: str, limit: Optional[int] = None) -> List[Message]:
        with self._connect() as conn:
            if limit is None:
                rows = conn.execute(
                    "SELECT id, dialogue_id, role, text, created_at FROM messages "
                    "WHERE dialogue_id = ? ORDER BY created_at ASC",
                    (dialogue_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT id, dialogue_id, role, text, created_at FROM messages "
                    "WHERE dialogue_id = ? ORDER BY created_at ASC LIMIT ?",
                    (dialogue_id, limit),
                ).fetchall()
        return [
            Message(id=r["id"], dialogue_id=r["dialogue_id"], role=r["role"],
                    text=r["text"], created_at=r["created_at"])
            for r in rows
        ]

    def message_count(self, dialogue_id: str) -> int:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS c FROM messages WHERE dialogue_id = ?",
                (dialogue_id,),
            ).fetchone()
        return int(row["c"]) if row else 0


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()

"""Dialogue Manager — управление сообщениями и контекстом диалога.

Работает поверх Storage и не знает о существовании движка модели. Отвечает за:
* создание/загрузку/удаление диалогов,
* добавление сообщений (пользователь / ассистент),
* формирование контекста для генерации с учётом размера контекста.
"""

from __future__ import annotations

from dataclasses import asdict
from typing import List, Optional

from .storage import Dialogue, DialogueStorage, Message, StorageError


class DialogueError(Exception):
    """Ошибка управления диалогами."""


class DialogueManager:
    def __init__(self, storage: DialogueStorage) -> None:
        self._storage = storage
        self._current: Optional[Dialogue] = None

    # -- жизнь диалога -------------------------------------------------------

    @property
    def current(self) -> Optional[Dialogue]:
        return self._current

    def create_dialogue(self, title: str = "Новый диалог") -> Dialogue:
        dialogue = self._storage.create_dialogue(title)
        self._current = dialogue
        return dialogue

    def load_dialogue(self, dialogue_id: str) -> Dialogue:
        dialogue = self._storage.get_dialogue(dialogue_id)
        if dialogue is None:
            raise DialogueError(f"Диалог с id {dialogue_id} не найден")
        self._current = dialogue
        return dialogue

    def list_dialogues(self):
        return self._storage.list_dialogues()

    def delete_dialogue(self, dialogue_id: str) -> None:
        if self._current is not None and self._current.id == dialogue_id:
            self._current = None
        self._storage.delete_dialogue(dialogue_id)

    def set_current_title(self, title: str) -> None:
        if self._current is None:
            raise DialogueError("Нет активного диалога")
        self._storage.update_dialogue_title(self._current.id, title)
        self._current = Dialogue(
            id=self._current.id, title=title, created_at=self._current.created_at
        )

    # -- сообщения -----------------------------------------------------------

    def add_user_message(self, text: str) -> Message:
        if self._current is None:
            raise DialogueError("Нет активного диалога")
        return self._storage.add_message(self._current.id, "user", text)

    def add_assistant_message(self, text: str) -> Message:
        if self._current is None:
            raise DialogueError("Нет активного диалога")
        return self._storage.add_message(self._current.id, "assistant", text)

    def get_history(self, limit: Optional[int] = None) -> List[Message]:
        if self._current is None:
            return []
        return self._storage.get_messages(self._current.id, limit=limit)

    def message_count(self) -> int:
        if self._current is None:
            return 0
        return self._storage.message_count(self._current.id)

    # -- контекст для генерации ----------------------------------------------

    def context_messages(self, max_messages: int = 50) -> List[dict]:
        """Возвращает последние сообщения в виде списка {role, text}."""
        if self._current is None:
            return []
        messages = self._storage.get_messages(self._current.id, limit=max_messages)
        return [{"role": m.role, "text": m.text} for m in messages]

    def to_dict(self) -> Optional[dict]:
        if self._current is None:
            return None
        return asdict(self._current)

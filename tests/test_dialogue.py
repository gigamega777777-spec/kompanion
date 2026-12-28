"""Тесты Dialogue Manager."""

import pytest

from kompanion.core.dialogue import DialogueManager
from kompanion.core.storage import DialogueStorage


@pytest.fixture
def manager(tmp_path):
    return DialogueManager(DialogueStorage(str(tmp_path / "test.db")))


def test_create_load_delete(manager):
    d = manager.create_dialogue("Новый")
    assert manager.current is not None
    assert manager.current.id == d.id

    loaded = manager.load_dialogue(d.id)
    assert loaded.id == d.id

    manager.delete_dialogue(d.id)
    assert manager.current is None
    assert manager.list_dialogues() == []


def test_add_user_and_assistant_messages(manager):
    manager.create_dialogue("Д")
    manager.add_user_message("Привет")
    manager.add_assistant_message("Здравствуй")
    history = manager.get_history()
    assert [m.role for m in history] == ["user", "assistant"]
    assert manager.message_count() == 2


def test_context_messages(manager):
    manager.create_dialogue("Д")
    for i in range(5):
        manager.add_user_message(f"u{i}")
        manager.add_assistant_message(f"a{i}")
    ctx = manager.context_messages(max_messages=4)
    assert len(ctx) == 4


def test_load_nonexistent_raises(manager):
    with pytest.raises(Exception):
        manager.load_dialogue("missing-id")

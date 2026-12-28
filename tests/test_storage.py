"""Тесты Storage (SQLite)."""

import pytest

from kompanion.core.storage import DialogueStorage, Message


@pytest.fixture
def storage(tmp_path):
    return DialogueStorage(str(tmp_path / "test.db"))


def test_create_and_list_dialogue(storage):
    d = storage.create_dialogue("Первый")
    assert d.id
    assert d.title == "Первый"
    dialogues = storage.list_dialogues()
    assert len(dialogues) == 1
    assert dialogues[0].id == d.id


def test_add_and_get_messages(storage):
    d = storage.create_dialogue("Диалог")
    m1 = storage.add_message(d.id, "user", "Привет")
    m2 = storage.add_message(d.id, "assistant", "Здравствуйте")
    msgs = storage.get_messages(d.id)
    assert [m.role for m in msgs] == ["user", "assistant"]
    assert msgs[0].text == "Привет"
    assert msgs[1].text == "Здравствуйте"


def test_delete_dialogue_cascades(storage):
    d = storage.create_dialogue("Удалить")
    storage.add_message(d.id, "user", "а")
    storage.add_message(d.id, "assistant", "б")
    storage.delete_dialogue(d.id)
    assert storage.get_dialogue(d.id) is None
    assert storage.get_messages(d.id) == []
    assert storage.list_dialogues() == []


def test_delete_nonexistent_raises(storage):
    with pytest.raises(Exception):
        storage.delete_dialogue("несуществующий-id")


def test_add_message_to_nonexistent_dialogue_raises(storage):
    with pytest.raises(Exception):
        storage.add_message("bad-id", "user", "x")


def test_limit_messages(storage):
    d = storage.create_dialogue("Много")
    for i in range(10):
        storage.add_message(d.id, "user", f"msg {i}")
    msgs = storage.get_messages(d.id, limit=3)
    assert len(msgs) == 3

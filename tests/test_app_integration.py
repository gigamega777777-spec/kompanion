"""Интеграционные тесты Application Core (офлайн-заглушка)."""

from kompanion.core.app import AppController


def test_send_message_flow(tmp_path):
    cfg = tmp_path / "config.json"
    db = tmp_path / "test.db"
    controller = AppController(config_path=str(cfg), db_path=str(db))

    # Двигаемся на офлайн-заглушку, чтобы не зависеть от модели.
    controller.update_settings(engine="dummy", model_path="dummy.gguf")

    controller.create_dialogue("Первый")
    did = controller.current_dialogue_id()
    assert did is not None

    answer = controller.send_message("Привет")
    assert isinstance(answer, str) and len(answer) > 0

    history = controller.get_history()
    roles = [m.role for m in history]
    assert roles == ["user", "assistant"]

    # Переключение режима сохраняется.
    controller.update_settings(mode="advanced")
    assert controller.config.mode == "advanced"
    prompt = controller.system_prompt()
    assert "аналитический" in prompt

    # Удаление диалога.
    controller.delete_dialogue(did)
    assert controller.current_dialogue_id() is None

    # Статус модели.
    status = controller.model_status()
    assert "engine" in status

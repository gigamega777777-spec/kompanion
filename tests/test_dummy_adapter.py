"""Тесты офлайн-заглушки LLM Adapter (без реальной модели)."""

import pytest

from kompanion.core.llm_adapter import DummyLLMAdapter, LLMError


def test_dummy_generate_casual():
    adapter = DummyLLMAdapter()
    adapter.load("dummy.gguf")
    assert adapter.is_loaded()

    reply = adapter.generate(
        system_prompt="друг и компаньон",
        user_prompt="Привет, как дела?",
        temperature=0.7,
        max_tokens=128,
    )
    assert "Привет" in reply or "компаньон" in reply


def test_dummy_advanced_mode():
    adapter = DummyLLMAdapter()
    adapter.load("dummy.gguf")
    reply = adapter.generate(
        system_prompt="аналитический стиль, структура, терминология",
        user_prompt="Объясни рекурсию",
        temperature=0.5,
        max_tokens=256,
    )
    assert "### Ответ" in reply or "рекурси" in reply.lower()


def test_dummy_empty_input():
    adapter = DummyLLMAdapter()
    adapter.load("dummy.gguf")
    reply = adapter.generate("система", "", 0.7, 64)
    assert "напишите" in reply.lower()


def test_dummy_unload_and_error():
    adapter = DummyLLMAdapter()
    assert not adapter.is_loaded()
    with pytest.raises(LLMError):
        adapter.generate("s", "u", 0.7, 64)
    adapter.load("dummy.gguf")
    adapter.unload()
    assert not adapter.is_loaded()
    with pytest.raises(LLMError):
        adapter.generate("s", "u", 0.7, 64)

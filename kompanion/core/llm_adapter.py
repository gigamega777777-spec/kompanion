"""LLM Adapter — взаимодействие с языковой моделью через llama.cpp.

Адаптер инкапсулирует особенности конкретного движка, чтобы в будущем модель
или способ её запуска можно было заменить без изменения остального приложения.

Режимы:
* ``LlamaCppAdapter`` — реальная инференция через ``llama-cpp-python`` (GGUF,
  llama.cpp). ``n_gpu_layers = 0`` означает CPU-режим; больше 0 — отдача слоёв
  на GPU (Vulkan/CUDA/ROMetal, в зависимости от сборки).
* ``DummyLLMAdapter`` — детерминистичная офлайн-заглушка. Позволяет запускать
  и тестировать всё приложение без скачанной модели и без скомпилированного
  llama.cpp. Реальный движок подключается заменой одного поля в конфигурации.
"""

from __future__ import annotations

import random
import re
from abc import ABC, abstractmethod
from typing import List, Optional

from .config import AppConfig, ENGINE_DUMMY, ENGINE_LLAMA_CPP


class LLMError(Exception):
    """Ошибка работы с языковой моделью."""


class LLMAdapter(ABC):
    """Абстрактный адаптер языковой модели."""

    @abstractmethod
    def load(self, model_path: str, **kwargs) -> bool:
        """Загружает модель. Возвращает True при успехе."""

    @abstractmethod
    def is_loaded(self) -> bool:
        ...

    @abstractmethod
    def unload(self) -> None:
        ...

    @abstractmethod
    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        max_tokens: int,
        seed: int = -1,
    ) -> str:
        """Генерирует ответ на пользовательское сообщение."""

    @abstractmethod
    def health_check(self) -> dict:
        """Возвращает состояние адаптера (для диагностики и UI)."""


# ---------------------------------------------------------------------------
# Реальный бэкенд: llama.cpp (через llama-cpp-python)
# ---------------------------------------------------------------------------

class LlamaCppAdapter(LLMAdapter):
    """Адаптер поверх llama-cpp-python (llamacpp)."""

    def __init__(self) -> None:
        self._llama = None
        self._model_path: Optional[str] = None
        self._ctx_size: int = 2048
        self._n_gpu_layers: int = 0
        self._seed: int = -1

    def load(self, model_path: str, **kwargs) -> bool:
        try:
            from llama_cpp import Llama  # type: ignore
        except ImportError as exc:
            raise LLMError(
                "llama-cpp-python не установлен. Установите пакет и пересоберите его "
                "с поддержкой вашего устройства (CPU по умолчанию; Vulkan — при наличии драйвера)."
            ) from exc

        self._ctx_size = int(kwargs.get("ctx_size", 2048))
        self._n_gpu_layers = int(kwargs.get("n_gpu_layers", 0))
        self._seed = int(kwargs.get("seed", -1))

        try:
            self._llama = Llama(
                model_path=model_path,
                n_ctx=self._ctx_size,
                n_gpu_layers=self._n_gpu_layers,
                seed=self._seed,
                verbose=False,
            )
        except Exception as exc:  # файл не найден, неверный формат, нет VRAM и т.п.
            self._llama = None
            raise LLMError(f"Не удалось загрузить модель {model_path}: {exc}") from exc

        self._model_path = model_path
        return True

    def is_loaded(self) -> bool:
        return self._llama is not None

    def unload(self) -> None:
        self._llama = None
        self._model_path = None

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        max_tokens: int,
        seed: int = -1,
    ) -> str:
        if not self.is_loaded():
            raise LLMError("Модель не загружена. Укажите корректный путь к GGUF-файлу.")

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        try:
            response = self._llama.create_chat_completion(
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                seed=seed if seed != -1 else self._seed,
            )
        except Exception as exc:
            raise LLMError(f"Ошибка генерации ответа: {exc}") from exc

        content = response["choices"][0]["message"].get("content", "") or ""
        return self._postprocess(content)

    @staticmethod
    def _postprocess(content: str) -> str:
        # Qwen3 может оборачивать размышления в теги <thinking>...</thinking>.
        # Для MVP оставляем ответ пользователю как есть, но убираем пустые теги.
        content = re.sub(r"<thinking>\s*</thinking>", "", content, flags=re.DOTALL)
        return content.strip()

    def health_check(self) -> dict:
        return {
            "engine": ENGINE_LLAMA_CPP,
            "loaded": self.is_loaded(),
            "model_path": self._model_path,
            "ctx_size": self._ctx_size,
            "n_gpu_layers": self._n_gpu_layers,
            "backend": "llama-cpp-python",
        }


# ---------------------------------------------------------------------------
# Офлайн-заглушка: детерминистичные ответы без модели
# ---------------------------------------------------------------------------

class DummyLLMAdapter(LLMAdapter):
    """Заглушка для разработки и офлайн-тестирования. Не требует модели."""

    _GREETING_RE = re.compile(r"\b(привет|здравствуй|добрый|hi|hello|добрый вечер)\b", re.I)
    _NAME_RE = re.compile(r"\b(как тебя звать|кто ты|what is your name|who are you)\b", re.I)
    _MODE_RE = re.compile(r"\b(режим|mode| casual|advanced)\b", re.I)

    def __init__(self) -> None:
        self._loaded = False
        self._model_path: Optional[str] = None
        self._rng = random.Random(42)

    def load(self, model_path: str, **kwargs) -> bool:
        self._model_path = model_path
        self._loaded = True
        return True

    def is_loaded(self) -> bool:
        return self._loaded

    def unload(self) -> None:
        self._loaded = False
        self._model_path = None

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        max_tokens: int,
        seed: int = -1,
    ) -> str:
        if not self._loaded:
            raise LLMError("Адаптер не загружен")

        text = user_prompt.strip()
        mode = "advanced" if "структур" in system_prompt.lower() or "аналитич" in system_prompt.lower() else "casual"

        if not text:
            reply = "Пожалуйста, напишите что-нибудь, и я отвечу."
        elif self._GREETING_RE.search(text):
            reply = (
                "Привет! Я твой локальный ИИ-компаньон PROJECT A. "
                "Общаемся полностью офлайн, без облачных API. О чём поговорим?"
            )
        elif self._NAME_RE.search(text):
            reply = "Я PROJECT A — локальный ИИ-компаньон на базе Qwen3-0.6B (GGUF Q4_K_M), запускаемый через llama.cpp."
        else:
            base = (
                "Я получил ваше сообщение: «{}». "
                "Это демонстрационный ответ офлайн-заглушки. "
                "Чтобы пообщаться с настоящей моделью, положите GGUF-файл Qwen3-0.6B Q4_K_M "
                "в папку models/, укажите путь к нему в настройках и переключите движок на llama_cpp."
            )
            reply = base.format(text[:200])

        if mode == "advanced":
            reply = (
                "### Ответ (режим Advanced)\n\n"
                f"{reply}\n\n"
                "---\n*Примечание: сгенерировано офлайн-заглушкой. "
                "Для реальной инференции подключите llama-cpp-python и модель Qwen3-0.6B Q4_K_M.*"
            )

        return reply

    def health_check(self) -> dict:
        return {
            "engine": ENGINE_DUMMY,
            "loaded": self._loaded,
            "model_path": self._model_path,
            "backend": "dummy-offline",
            "note": "детерминистичная заглушка без реальной модели",
        }


# ---------------------------------------------------------------------------
# Фабрика
# ---------------------------------------------------------------------------

def create_adapter(config: AppConfig) -> LLMAdapter:
    """Создаёт адаптер в зависимости от настройки ``engine``.

    При ``engine == 'llama_cpp'`` пытается создать реальный адаптер llama.cpp;
    если он недоступен (нет пакета/модели/компилятора), мягко откатывается на
    ``DummyLLMAdapter``, чтобы приложение оставалось работоспособным офлайн.
    """
    if config.engine == ENGINE_DUMMY:
        adapter = DummyLLMAdapter()
        adapter.load(config.model_path)
        return adapter

    # engine == ENGINE_LLAMA_CPP
    try:
        adapter = LlamaCppAdapter()
        adapter.load(
            config.model_path,
            ctx_size=config.context_size,
            n_gpu_layers=config.n_gpu_layers,
            seed=config.seed,
        )
        return adapter
    except LLMError:
        # Фолбэк: приложение продолжает работать в офлайн-режиме.
        fallback = DummyLLMAdapter()
        fallback.load(config.model_path)
        return fallback

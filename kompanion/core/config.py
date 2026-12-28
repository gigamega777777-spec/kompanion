"""Configuration Manager.

Хранит настройки приложения в JSON-файле. Все настройки валидируются при
загрузке и сохранении, чтобы недопустить повреждений конфигурации.

Режимы общения управляются через конфигурацию, а не жёстко зашиты в интерфейс.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from typing import Any, Dict

DEFAULT_CONFIG_PATH = os.path.join(os.path.dirname(__file__), "..", "config.json")

# Допустимые режимы общения.
MODE_CASUAL = "casual"
MODE_ADVANCED = "advanced"
VALID_MODES = {MODE_CASUAL, MODE_ADVANCED}

ENGINE_LLAMA_CPP = "llama_cpp"
ENGINE_DUMMY = "dummy"
VALID_ENGINES = {ENGINE_LLAMA_CPP, ENGINE_DUMMY}

# Системные инструкции для каждого режима. Реализованы как данные конфигурации,
# а не как логика интерфейса — легко расширять новыми режимами.
MODE_SYSTEM_PROMPTS: Dict[str, str] = {
    MODE_CASUAL: (
        "Ты дружелюбный локальный ИИ-компаньон. Общайся непринуждённо, "
        "естественно и с умеренной краткостью. Сохраняй тёплый, дружелюбный тон. "
        "Не используй сложную техническую терминологию без необходимости."
    ),
    MODE_ADVANCED: (
        "Ты локальный ИИ-компаньон в режиме Advanced. Давай подробные, "
        "структурированные объяснения с использованием технической терминологии. "
        "Стиль ответов — аналитический. Разбивай длинные ответы на пункты и "
        "ясно выделяй выводы."
    ),
}


@dataclass
class AppConfig:
    """Сериализуемая модель настроек приложения."""

    model_path: str = "models/Qwen3-0.6B-Q4_K_M.gguf"
    model_name: str = "Qwen3-0.6B Q4_K_M"
    temperature: float = 0.7
    max_tokens: int = 512
    context_size: int = 2048
    mode: str = MODE_CASUAL
    engine: str = ENGINE_LLAMA_CPP  # "llama_cpp" (реальный движок) или "dummy" (офлайн-заглушка).
    n_gpu_layers: int = 0  # 0 — CPU-режим; >0 — отдача слоёв на GPU/Vulkan.
    seed: int = -1
    autosave: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AppConfig":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


class ConfigError(Exception):
    """Ошибка конфигурации (невалидные настройки)."""


class ConfigurationManager:
    """Управляет чтением и записью настроек из JSON."""

    def __init__(self, path: str = DEFAULT_CONFIG_PATH) -> None:
        self.path = os.path.abspath(path)
        self._config = AppConfig()
        self._defaults = AppConfig()

    # -- загрузка / сохранение ------------------------------------------------

    def load(self) -> AppConfig:
        """Загружает настройки из файла. При отсутствии файла — значения по умолчанию."""
        if not os.path.exists(self.path):
            self._config = AppConfig()
            return self._config

        try:
            with open(self.path, "r", encoding="utf-8") as handle:
                raw = json.load(handle)
        except (OSError, json.JSONDecodeError) as exc:
            raise ConfigError(f"Не удалось прочитать конфигурацию {self.path}: {exc}") from exc

        if not isinstance(raw, dict):
            raise ConfigError("Конфигурация должна быть JSON-объектом")

        try:
            self._config = AppConfig.from_dict(raw)
        except TypeError as exc:
            raise ConfigError(f"Некорректные поля в конфигурации: {exc}") from exc

        self._validate(self._config)
        return self._config

    def save(self, config: AppConfig | None = None) -> None:
        """Сохраняет настройки в JSON-файл."""
        target = config if config is not None else self._config
        self._validate(target)

        directory = os.path.dirname(self.path)
        if directory and not os.path.exists(directory):
            os.makedirs(directory, exist_ok=True)

        tmp_path = self.path + ".tmp"
        try:
            with open(tmp_path, "w", encoding="utf-8") as handle:
                json.dump(target.to_dict(), handle, ensure_ascii=False, indent=2)
            os.replace(tmp_path, self.path)
        except OSError as exc:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
            raise ConfigError(f"Не удалось сохранить конфигурацию: {exc}") from exc

        self._config = target

    # -- доступ --------------------------------------------------------------

    @property
    def config(self) -> AppConfig:
        return self._config

    def set(self, **kwargs: Any) -> AppConfig:
        """Обновляет поля конфигурации и сохраняет их."""
        data = self._config.to_dict()
        data.update(kwargs)
        self._config = AppConfig.from_dict(data)
        self._validate(self._config)
        self.save()
        return self._config

    def reset_to_defaults(self) -> AppConfig:
        """Сбрасывает настройки к значениям по умолчанию и сохраняет."""
        self._config = AppConfig()
        self.save()
        return self._config

    def system_prompt(self, mode: str | None = None) -> str:
        """Возвращает системную инструкцию для заданного режима общения."""
        target = mode or self._config.mode
        if target not in VALID_MODES:
            raise ConfigError(f"Неизвестный режим общения: {target!r}")
        return MODE_SYSTEM_PROMPTS[target]

    # -- валидация ------------------------------------------------------------

    @staticmethod
    def _validate(config: AppConfig) -> None:
        if not (0.0 <= config.temperature <= 2.0):
            raise ConfigError(f"temperature должен быть в [0, 2], получен {config.temperature}")
        if config.max_tokens <= 0:
            raise ConfigError(f"max_tokens должен быть > 0, получен {config.max_tokens}")
        if config.context_size <= 0:
            raise ConfigError(f"context_size должен быть > 0, получен {config.context_size}")
        if config.mode not in VALID_MODES:
            raise ConfigError(f"mode должен быть одним из {sorted(VALID_MODES)}, получен {config.mode!r}")
        if config.engine not in VALID_ENGINES:
            raise ConfigError(f"engine должен быть одним из {sorted(VALID_ENGINES)}, получен {config.engine!r}")
        if not isinstance(config.n_gpu_layers, int) or config.n_gpu_layers < 0:
            raise ConfigError(f"n_gpu_layers должен быть целым >= 0, получен {config.n_gpu_layers!r}")

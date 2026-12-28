"""Application Core — координация компонентов.

Соединяет конфигурацию, хранилище, менеджер диалогов и адаптер LLM.
Интерфейс (GUI) общается только с этим координатором, а не с базой или
движком модели напрямую.
"""

from __future__ import annotations

from typing import List, Optional

from .config import AppConfig, ConfigurationManager
from .dialogue import DialogueManager, DialogueError
from .llm_adapter import LLMAdapter, LLMError, create_adapter
from .storage import DialogueStorage, Message, StorageError


class AppController:
    """Координатор приложения. Единая точка входа для GUI."""

    def __init__(
        self,
        config_path: str = "config.json",
        db_path: str = "data/kompanion.db",
    ) -> None:
        self.config_manager = ConfigurationManager(config_path)
        self.storage = DialogueStorage(db_path)
        self.dialogue = DialogueManager(self.storage)
        self.llm: Optional[LLMAdapter] = None
        self._config: AppConfig = self.config_manager.load()
        self._ensure_model_engine()

    # -- конфигурация --------------------------------------------------------

    @property
    def config(self) -> AppConfig:
        return self._config

    def _ensure_model_engine(self) -> None:
        """Инициализирует адаптер LLM согласно текущей конфигурации."""
        self.llm = create_adapter(self._config)

    def get_settings(self) -> dict:
        return {
            "model_path": self._config.model_path,
            "model_name": self._config.model_name,
            "temperature": self._config.temperature,
            "max_tokens": self._config.max_tokens,
            "context_size": self._config.context_size,
            "mode": self._config.mode,
            "engine": self._config.engine,
            "n_gpu_layers": self._config.n_gpu_layers,
            "seed": self._config.seed,
            "autosave": self._config.autosave,
        }

    def update_settings(self, **kwargs) -> dict:
        self._config = self.config_manager.set(**kwargs)
        # При смене движка или модели переинициализируем адаптер.
        if "engine" in kwargs or "model_path" in kwargs or "n_gpu_layers" in kwargs:
            self._ensure_model_engine()
        return self.get_settings()

    def reset_settings(self) -> dict:
        self._config = self.config_manager.reset_to_defaults()
        self._ensure_model_engine()
        return self.get_settings()

    def system_prompt(self) -> str:
        return self.config_manager.system_prompt(self._config.mode)

    # -- диалоги -------------------------------------------------------------

    def create_dialogue(self, title: str = "Новый диалог"):
        self.dialogue.create_dialogue(title)

    def load_dialogue(self, dialogue_id: str) -> None:
        self.dialogue.load_dialogue(dialogue_id)

    def list_dialogues(self):
        return self.dialogue.list_dialogues()

    def delete_dialogue(self, dialogue_id: str) -> None:
        self.dialogue.delete_dialogue(dialogue_id)

    def set_dialogue_title(self, title: str) -> None:
        self.dialogue.set_current_title(title)

    def current_dialogue_id(self) -> Optional[str]:
        if self.dialogue.current is None:
            return None
        return self.dialogue.current.id

    # -- обмен сообщениями ---------------------------------------------------

    def send_message(self, user_text: str) -> str:
        """Отправляет пользовательское сообщение и возвращает ответ ассистента."""
        if not user_text or not user_text.strip():
            raise LLMError("Сообщение не может быть пустым")

        # 1. Сохраняем сообщение пользователя.
        self.dialogue.add_user_message(user_text)

        # 2. Формируем контекст для генерации.
        history = self.dialogue.context_messages(max_messages=100)
        system_prompt = self.system_prompt()

        # Собираем один пользовательский промпт из последнего сообщения + контекста.
        last_user = user_text
        context_lines = []
        for m in history[-10:]:
            prefix = "Пользователь" if m["role"] == "user" else "Ассистент"
            context_lines.append(f"{prefix}: {m['text']}")
        context = "\n".join(context_lines)
        user_prompt = (
            f"История разговора:\n{context}\n\n"
            f"Пользователь: {last_user}\n"
            "Ассистент:"
        ) if context else last_user

        # 3. Генерируем ответ через адаптер.
        if self.llm is None or not self.llm.is_loaded():
            raise LLMError("Языковая модель не загружена. Проверьте путь к модели в настройках.")

        try:
            answer = self.llm.generate(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                temperature=self._config.temperature,
                max_tokens=self._config.max_tokens,
                seed=self._config.seed,
            )
        except LLMError:
            # Сообщение пользователя уже сохранено; ответ ассистента не добавляется,
            # поэтому история остаётся целой даже при ошибке генерации.
            raise

        # 4. Сохраняем ответ ассистента. При ошибке генерации история остаётся целой,
        # так как сообщение пользователя уже сохранено, а ответ ассистента не добавляется.
        self.dialogue.add_assistant_message(answer)
        return answer

    def get_history(self) -> List[Message]:
        return self.dialogue.get_history()

    def model_status(self) -> dict:
        if self.llm is None:
            return {"loaded": False, "engine": self._config.engine, "error": "адаптер не создан"}
        return self.llm.health_check()

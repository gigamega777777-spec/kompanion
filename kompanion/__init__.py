"""PROJECT A — MVP 0.1 Lokalnyi AI-kompanion.

Пакет ``kompanion`` реализует модульную архитектуру:

* ``core.config``      — Configuration Manager (JSON).
* ``core.storage``     — Storage (SQLite).
* ``core.dialogue``    — Dialogue Manager.
* ``core.llm_adapter`` — LLM Adapter (взаимодействие с llama.cpp).
* ``core.app``         — Application Core (координация компонентов).
* ``gui``              — графический интерфейс (PySide6).

Интерфейс не обращается напрямую к движку модели или базе данных.
"""

__version__ = "0.1.0"

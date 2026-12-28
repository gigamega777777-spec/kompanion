"""Главное окно приложения PROJECT A (PySide6).

Только координатор ``AppController`` знает о базе данных и движке модели;
интерфейс вызывает методы контроллера и ничего не делает с БД/моделью напрямую.
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, QEvent, QSize
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QScrollArea,
    QSplitter,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ..core.app import AppController
from ..core.storage import Message
from .settings_dialog import SettingsDialog


class _MessageInput(QTextEdit):
    """Поле ввода: Enter отправляет, Shift + Enter — перенос строки."""

    def __init__(self, on_send) -> None:
        super().__init__()
        self._on_send = on_send

    def keyPressEvent(self, event) -> None:  # type: ignore[override]
        if event.key() in (Qt.Key_Return, Qt.Key_Enter) and not (
            event.modifiers() & Qt.ShiftModifier
        ):
            event.accept()
            self._on_send()
            return
        super().keyPressEvent(event)


class MainWindow(QMainWindow):
    def __init__(self, controller: AppController) -> None:
        super().__init__()
        self._controller = controller
        self._current_dialogue_id: Optional[str] = None

        self.setWindowTitle("PROJECT A — Lokalnyi AI-kompanion")
        self.resize(1100, 700)

        self._central = QWidget()
        self.setCentralWidget(self._central)
        self._root = QHBoxLayout(self._central)
        self._root.setContentsMargins(0, 0, 0, 0)
        self._root.setSpacing(0)

        self._build_sidebar()
        self._build_chat()

        self._apply_style()
        self.refresh_dialogue_list()
        self._update_status("Готово")

    # -- оформление ----------------------------------------------------------

    def _apply_style(self) -> None:
        import os

        style_path = os.path.join(os.path.dirname(__file__), "style.qss")
        try:
            with open(style_path, "r", encoding="utf-8") as handle:
                self.setStyleSheet(handle.read())
        except OSError:
            pass  # стиль не критичен для работы

    # -- сайдбар -------------------------------------------------------------

    def _build_sidebar(self) -> None:
        self._sidebar = QFrame()
        self._sidebar.setObjectName("sidebar")
        self._sidebar.setFixedWidth(260)
        layout = QVBoxLayout(self._sidebar)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        title = QLabel("PROJECT A")
        title.setObjectName("titleLabel")
        subtitle = QLabel("Локальный ИИ-компаньон")
        subtitle.setObjectName("subtitleLabel")

        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addSpacing(8)

        self._new_chat_btn = self._button("Новый диалог", "#newChatButton")
        self._new_chat_btn.clicked.connect(self._on_new_chat)
        layout.addWidget(self._new_chat_btn)

        layout.addSpacing(6)
        list_label = QLabel("Диалоги")
        list_label.setStyleSheet("color: #8a8a8a; font-size: 11px; font-weight: 700; letter-spacing: 0.6px; padding-top: 4px;")
        layout.addWidget(list_label)

        self._dialogue_list = QListWidget()
        self._dialogue_list.setObjectName("dialogueList")
        self._dialogue_list.currentItemChanged.connect(self._on_dialogue_selected)
        layout.addWidget(self._dialogue_list, stretch=1)

        layout.addSpacing(10)
        self._settings_btn = self._button("Настройки", "#settingsButton")
        self._settings_btn.clicked.connect(self._on_settings)
        layout.addWidget(self._settings_btn)

        layout.addSpacing(14)
        self._status_label = QLabel("Готово")
        self._status_label.setObjectName("statusLabel")
        layout.addWidget(self._status_label)

        self._root.addWidget(self._sidebar)

    @staticmethod
    def _button(text: str, object_name: str):
        from PySide6.QtWidgets import QPushButton

        btn = QPushButton(text)
        btn.setObjectName(object_name)
        btn.setCursor(Qt.PointingHandCursor)
        return btn

    # -- чат -----------------------------------------------------------------

    def _build_chat(self) -> None:
        chat = QWidget()
        layout = QVBoxLayout(chat)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QWidget()
        header.setFixedHeight(52)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(16, 8, 16, 8)

        self._dialogue_title = QLabel("Новый диалог")
        self._dialogue_title.setObjectName("dialogueTitle")
        self._mode_chip = QLabel("Casual")
        self._mode_chip.setObjectName("modeChip")
        self._mode_chip.setAlignment(Qt.AlignCenter)

        header_layout.addWidget(self._dialogue_title)
        header_layout.addStretch()
        header_layout.addWidget(self._mode_chip)

        layout.addWidget(header)

        scroll = QScrollArea()
        scroll.setObjectName("messagesScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)

        self._messages_container = QWidget()
        self._messages_container.setObjectName("messagesContainer")
        self._messages_layout = QVBoxLayout(self._messages_container)
        self._messages_layout.setContentsMargins(16, 10, 16, 10)
        self._messages_layout.setSpacing(0)
        self._messages_layout.addStretch()

        scroll.setWidget(self._messages_container)
        layout.addWidget(scroll, stretch=1)

        input_bar = QFrame()
        input_bar.setObjectName("inputBar")
        input_bar.setFixedHeight(72)
        input_layout = QHBoxLayout(input_bar)
        input_layout.setContentsMargins(10, 8, 10, 8)
        input_layout.setSpacing(10)

        self._message_input = _MessageInput(self._on_send)
        self._message_input.setPlaceholderText("Напишите сообщение…")
        self._send_btn = QPushButton("Отправить")
        self._send_btn.setObjectName("sendButton")
        self._send_btn.setCursor(Qt.PointingHandCursor)
        self._send_btn.clicked.connect(self._on_send)

        input_layout.addWidget(self._message_input, stretch=1)
        input_layout.addWidget(self._send_btn)

        layout.addWidget(input_bar)

        self._root.addWidget(chat, stretch=1)

    # -- действия ------------------------------------------------------------

    def _on_new_chat(self) -> None:
        self._controller.create_dialogue()
        self.refresh_dialogue_list()
        self._select_latest()
        self._clear_messages()
        self._current_dialogue_id = self._controller.current_dialogue_id()
        self._update_header()
        self._update_status("Новый диалог создан")

    def _on_dialogue_selected(self, current: Optional[QListWidgetItem], previous=None) -> None:
        if current is None:
            return
        dialogue_id = current.data(Qt.UserRole)
        if dialogue_id == self._current_dialogue_id:
            return
        self._controller.load_dialogue(dialogue_id)
        self._current_dialogue_id = dialogue_id
        self._clear_messages()
        self._load_history()
        self._update_header()
        self._update_status("Диалог загружен")

    def _select_latest(self) -> None:
        dialogues = self._controller.list_dialogues()
        if dialogues:
            latest = dialogues[0].id
            for i in range(self._dialogue_list.count()):
                item = self._dialogue_list.item(i)
                if item.data(Qt.UserRole) == latest:
                    self._dialogue_list.setCurrentItem(item)
                    break

    def _on_send(self) -> None:
        text = self._message_input.toPlainText().strip()
        if not text:
            return
        self._message_input.clear()
        self._send_btn.setEnabled(False)
        try:
            # Сообщение пользователя сразу отображаем (уже сохранено в БД контроллером).
            self._append_bubble("user", text)
            answer = self._controller.send_message(text)
            self._append_bubble("assistant", answer)
            self._scroll_bottom()
            self._update_status("Готово")
        except Exception as exc:  # LLMError и прочие — показываем, но не ломаем приложение
            self._show_error("Ошибка генерации", str(exc))
            self._update_status("Ошибка генерации")
        finally:
            self._send_btn.setEnabled(True)

    def _on_settings(self) -> None:
        dialog = SettingsDialog(self._controller, self)
        if dialog.exec():
            self._mode_chip.setText(
                "Advanced" if self._controller.config.mode == "advanced" else "Casual"
            )
            self._update_status("Настройки сохранены")

    # -- отображение ---------------------------------------------------------

    def refresh_dialogue_list(self) -> None:
        self._dialogue_list.blockSignals(True)
        self._dialogue_list.clear()
        for dialogue in self._controller.list_dialogues():
            item = QListWidgetItem(dialogue.title)
            item.setData(Qt.UserRole, dialogue.id)
            item.setToolTip(dialogue.created_at)
            self._dialogue_list.addItem(item)
        self._dialogue_list.blockSignals(False)

    def _clear_messages(self) -> None:
        # Удаляем все виджеты сообщений, оставляя stretch в конце.
        while self._messages_layout.count():
            item = self._messages_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._messages_layout.addStretch()

    def _load_history(self) -> None:
        for message in self._controller.get_history():
            self._append_bubble(message.role, message.text, message.created_at)
        self._scroll_bottom()

    def _append_bubble(self, role: str, text: str, time: Optional[str] = None) -> None:
        bubble = QFrame()
        bubble.setObjectName("messageBubble")
        bubble.setProperty("role", role)
        bubble.setObjectName(f"{role}Bubble")

        layout = QVBoxLayout(bubble)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        role_label = QLabel("Вы" if role == "user" else "Ассистент")
        role_label.setObjectName("messageRole")

        text_label = QLabel(text)
        text_label.setObjectName("messageText")
        text_label.setWordWrap(True)
        text_label.setTextInteractionFlags(
            Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard
        )

        time_label = QLabel(time or "")
        time_label.setObjectName("messageTime")

        layout.addWidget(role_label)
        layout.addWidget(text_label)
        layout.addWidget(time_label)

        # stretch перед stretch контейнера — вставляем сообщения над ним.
        self._messages_layout.insertWidget(self._messages_layout.count() - 1, bubble)

    def _scroll_bottom(self) -> None:
        scroll = self.findChild(QScrollArea, "messagesScroll")
        if scroll is not None:
            scroll.verticalScrollBar().setValue(scroll.verticalScrollBar().maximum())

    def _update_header(self) -> None:
        dialogue = self._controller.dialogue.current
        if dialogue is None:
            self._dialogue_title.setText("Новый диалог")
            self._mode_chip.setText("Casual")
            return
        self._dialogue_title.setText(dialogue.title)
        mode = self._controller.config.mode
        self._mode_chip.setText("Advanced" if mode == "advanced" else "Casual")

    def _update_status(self, text: str) -> None:
        self._status_label.setText(text)

    def _show_error(self, title: str, message: str) -> None:
        QMessageBox.critical(self, title, message)

    # -- закрытие ------------------------------------------------------------

    def closeEvent(self, event) -> None:  # type: ignore[override]
        try:
            if self._controller.llm is not None:
                self._controller.llm.unload()
        except Exception:
            pass
        super().closeEvent(event)

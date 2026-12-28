"""Диалог настроек проекта. Управляется через конфигурацию, а не жёстко в интерфейсе."""

from __future__ import annotations

import os
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from ..core.app import AppController


class SettingsDialog(QDialog):
    def __init__(self, controller: AppController, parent=None) -> None:
        super().__init__(parent)
        self._controller = controller
        self.setObjectName("settingsDialog")
        self.setWindowTitle("Настройки")
        self.setMinimumWidth(520)

        cfg = controller.config

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignLeft)
        form.setSpacing(10)

        # Путь к модели.
        self.model_path_edit = QLineEdit(cfg.model_path)
        browse_btn = QPushButton("Обзор…")
        browse_btn.setCursor(Qt.PointingHandCursor)
        browse_btn.clicked.connect(self._browse_model)
        path_row = QHBoxLayout()
        path_row.addWidget(self.model_path_edit, stretch=1)
        path_row.addWidget(browse_btn)
        form.addRow("Путь к модели (GGUF):", path_row)

        self.model_name_edit = QLineEdit(cfg.model_name)
        form.addRow("Название модели:", self.model_name_edit)

        # Температура.
        self.temperature_spin = QDoubleSpinBox()
        self.temperature_spin.setRange(0.0, 2.0)
        self.temperature_spin.setSingleStep(0.1)
        self.temperature_spin.setDecimals(2)
        self.temperature_spin.setValue(cfg.temperature)
        form.addRow("Температура:", self.temperature_spin)

        # Макс. длина ответа.
        self.max_tokens_spin = QSpinBox()
        self.max_tokens_spin.setRange(1, 131072)
        self.max_tokens_spin.setSingleStep(64)
        self.max_tokens_spin.setValue(cfg.max_tokens)
        form.addRow("Макс. длина ответа (токены):", self.max_tokens_spin)

        # Размер контекста.
        self.context_spin = QSpinBox()
        self.context_spin.setRange(64, 131072)
        self.context_spin.setSingleStep(256)
        self.context_spin.setValue(cfg.context_size)
        form.addRow("Размер контекста (токены):", self.context_spin)

        # Режим общения.
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["Casual", "Advanced"])
        self.mode_combo.setCurrentIndex(0 if cfg.mode == "casual" else 1)
        form.addRow("Режим общения:", self.mode_combo)

        # Движок.
        self.engine_combo = QComboBox()
        self.engine_combo.addItems(["llama.cpp (реальный)", "Офлайн (заглушка)"])
        self.engine_combo.setCurrentIndex(0 if cfg.engine == "llama_cpp" else 1)
        form.addRow("Движок инференса:", self.engine_combo)

        # Слоёв на GPU.
        self.gpu_layers_spin = QSpinBox()
        self.gpu_layers_spin.setRange(0, 1000)
        self.gpu_layers_spin.setValue(cfg.n_gpu_layers)
        self.gpu_layers_spin.setSpecialValueText("0 — CPU")
        form.addRow("Слоёв на GPU/Vulkan (0 = CPU):", self.gpu_layers_spin)

        # Сид.
        self.seed_spin = QSpinBox()
        self.seed_spin.setRange(-1, 2147483647)
        self.seed_spin.setValue(cfg.seed)
        self.seed_spin.setSpecialValueText("-1 — случайный")
        form.addRow("Сид генерации:", self.seed_spin)

        # Автосохранение.
        self.autosave_check = QCheckBox("Сохранять настройки между запусками")
        self.autosave_check.setChecked(cfg.autosave)
        form.addRow("", self.autosave_check)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addSpacing(12)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        save_btn = buttons.button(QDialogButtonBox.Save)
        save_btn.setText("Сохранить")
        save_btn.setCursor(Qt.PointingHandCursor)
        cancel_btn = buttons.button(QDialogButtonBox.Cancel)
        cancel_btn.setText("Отмена")
        cancel_btn.setObjectName("cancelButton")
        cancel_btn.setCursor(Qt.PointingHandCursor)
        buttons.accepted.connect(self._on_save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    # -- действия ------------------------------------------------------------

    def _browse_model(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Выберите файл модели GGUF", "", "GGUF (*.gguf);;Все файлы (*)"
        )
        if path:
            self.model_path_edit.setText(path)

    def _collect(self) -> dict:
        return {
            "model_path": self.model_path_edit.text().strip() or "models/Qwen3-0.6B-Q4_K_M.gguf",
            "model_name": self.model_name_edit.text().strip() or "Модель",
            "temperature": float(self.temperature_spin.value()),
            "max_tokens": int(self.max_tokens_spin.value()),
            "context_size": int(self.context_spin.value()),
            "mode": "advanced" if self.mode_combo.currentIndex() == 1 else "casual",
            "engine": "llama_cpp" if self.engine_combo.currentIndex() == 0 else "dummy",
            "n_gpu_layers": int(self.gpu_layers_spin.value()),
            "seed": int(self.seed_spin.value()),
            "autosave": bool(self.autosave_check.isChecked()),
        }

    def _on_save(self) -> None:
        try:
            self._controller.update_settings(**self._collect())
        except Exception as exc:  # ошибки валидации конфигурации
            from PySide6.QtWidgets import QMessageBox

            QMessageBox.critical(self, "Ошибка настроек", str(exc))
            return
        self.accept()

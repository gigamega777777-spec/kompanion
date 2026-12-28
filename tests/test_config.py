"""Тесты Configuration Manager."""

import json
import os

import pytest

from kompanion.core.config import (
    AppConfig,
    ConfigurationManager,
    ConfigError,
    MODE_ADVANCED,
    MODE_CASUAL,
)


def test_defaults():
    cfg = AppConfig()
    assert cfg.mode == MODE_CASUAL
    assert cfg.temperature == 0.7
    assert cfg.context_size == 2048


def test_save_load_roundtrip(tmp_path):
    path = tmp_path / "config.json"
    mgr = ConfigurationManager(str(path))
    mgr.load()
    mgr.set(temperature=0.9, max_tokens=256, mode=MODE_ADVANCED)

    mgr2 = ConfigurationManager(str(path))
    loaded = mgr2.load()
    assert loaded.temperature == 0.9
    assert loaded.max_tokens == 256
    assert loaded.mode == MODE_ADVANCED


def test_invalid_temperature_rejected(tmp_path):
    path = tmp_path / "config.json"
    mgr = ConfigurationManager(str(path))
    with pytest.raises(ConfigError):
        mgr.set(temperature=5.0)


def test_invalid_mode_rejected(tmp_path):
    path = tmp_path / "config.json"
    mgr = ConfigurationManager(str(path))
    with pytest.raises(ConfigError):
        mgr.set(mode="unknown")


def test_corrupt_json_raises(tmp_path):
    path = tmp_path / "config.json"
    path.write_text("{not valid json", encoding="utf-8")
    mgr = ConfigurationManager(str(path))
    with pytest.raises(ConfigError):
        mgr.load()


def test_system_prompt():
    mgr = ConfigurationManager()
    casual = mgr.system_prompt(MODE_CASUAL)
    advanced = mgr.system_prompt(MODE_ADVANCED)
    assert "дружелюбный" in casual
    assert "аналитический" in advanced
    with pytest.raises(ConfigError):
        mgr.system_prompt("nope")


def test_reset_to_defaults(tmp_path):
    path = tmp_path / "config.json"
    mgr = ConfigurationManager(str(path))
    mgr.set(temperature=1.5)
    mgr.reset_to_defaults()
    assert mgr.config.temperature == 0.7

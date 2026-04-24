"""Tests for configuration loading."""

from __future__ import annotations

import yaml

from cachewraith.core.config import AgentConfig, Config, HistoryConfig, UIConfig


def test_load_restores_nested_dataclasses(tmp_path, monkeypatch):
    """Nested config sections should round-trip back into dataclasses."""
    config_dir = tmp_path / "config"
    data_dir = tmp_path / "data"
    config_dir.mkdir()
    data_dir.mkdir()

    monkeypatch.setattr(
        Config,
        "get_config_dir",
        classmethod(lambda cls: config_dir),
    )
    monkeypatch.setattr(
        Config,
        "get_data_dir",
        classmethod(lambda cls: data_dir),
    )

    payload = {
        "default_agent": "claude",
        "agents": {
            "claude": {
                "enabled": True,
                "model": "claude-3-7-sonnet",
                "extra_args": ["--dangerously-skip-permissions"],
            }
        },
        "ui": {"compact_mode": True, "max_chat_history": 42},
        "history": {"max_entries": 7, "ignore_patterns": ["secret"]},
    }
    (config_dir / "config.yaml").write_text(yaml.safe_dump(payload), encoding="utf-8")

    config = Config.load()

    assert isinstance(config.agents["claude"], AgentConfig)
    assert isinstance(config.ui, UIConfig)
    assert isinstance(config.history, HistoryConfig)
    assert config.history.max_entries == 7
    assert config.ui.max_chat_history == 42
    assert config.default_provider == "claude"


def test_load_handles_malformed_history_config(tmp_path, monkeypatch):
    """Invalid nested config values should fall back safely."""
    config_dir = tmp_path / "config"
    data_dir = tmp_path / "data"
    config_dir.mkdir()
    data_dir.mkdir()

    monkeypatch.setattr(
        Config,
        "get_config_dir",
        classmethod(lambda cls: config_dir),
    )
    monkeypatch.setattr(
        Config,
        "get_data_dir",
        classmethod(lambda cls: data_dir),
    )

    payload = {
        "history": {
            "max_entries": "invalid",
            "save_to_file": "yes",
            "ignore_patterns": "token",
        }
    }
    (config_dir / "config.yaml").write_text(yaml.safe_dump(payload), encoding="utf-8")

    config = Config.load()

    assert isinstance(config.history, HistoryConfig)
    assert config.history.max_entries == HistoryConfig().max_entries
    assert config.history.save_to_file is True
    assert config.history.ignore_patterns == HistoryConfig().ignore_patterns

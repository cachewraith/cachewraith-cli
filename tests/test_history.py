"""Tests for history persistence."""

from __future__ import annotations

from cachewraith.core.config import Config, HistoryConfig
from cachewraith.core.history import HistoryManager


def test_history_records_prompt_and_response_with_redaction(tmp_path):
    """Completed prompts and responses should be written with redaction applied."""
    config = Config(history=HistoryConfig(ignore_patterns=["token"], max_entries=10))
    config._data_dir = tmp_path

    manager = HistoryManager(config)
    manager.add_entry(
        provider="gemini",
        prompt="token=abc123",
        response="here is a token",
        success=False,
        execution_time=1.5,
    )

    entry = manager.get_entries(limit=1)[0]

    assert entry.provider == "gemini"
    assert entry.success is False
    assert entry.prompt == "[REDACTED - sensitive content]"
    assert entry.response == "[REDACTED - sensitive content]"
    assert entry.execution_time == 1.5


def test_history_search_matches_response_text(tmp_path):
    """Searching history should match stored responses as well as prompts."""
    config = Config()
    config._data_dir = tmp_path

    manager = HistoryManager(config)
    manager.add_entry(
        provider="claude",
        prompt="say hello",
        response="world response",
    )

    results = manager.search("world")

    assert len(results) == 1
    assert results[0].provider == "claude"

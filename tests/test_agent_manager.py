"""Tests for agent selection logic."""

from __future__ import annotations

import cachewraith.agents
from cachewraith.agents.base import AgentStatus, BaseAgent
from cachewraith.agents.manager import AgentManager
from cachewraith.core.config import AgentConfig, Config


class FakeGeminiAgent(BaseAgent):
    name = "gemini"
    display_name = "Gemini"
    description = "Fake Gemini"
    cli_command = "fake-gemini"

    @classmethod
    def is_installed(cls) -> bool:
        return True

    @classmethod
    def get_version(cls) -> str:
        return "1.0"

    def check_status(self) -> AgentStatus:
        return AgentStatus.AVAILABLE

    def send_message(self, message, context=None):
        yield "gemini"


class FakeClaudeAgent(BaseAgent):
    name = "claude"
    display_name = "Claude"
    description = "Fake Claude"
    cli_command = "fake-claude"

    @classmethod
    def is_installed(cls) -> bool:
        return True

    @classmethod
    def get_version(cls) -> str:
        return "2.0"

    def check_status(self) -> AgentStatus:
        return AgentStatus.NOT_INSTALLED

    def send_message(self, message, context=None):
        yield "claude"


def test_startup_selection_prefers_available_agent(monkeypatch):
    """Startup selection should skip unavailable defaults and prefer Gemini first."""
    monkeypatch.setattr(
        cachewraith.agents,
        "_AGENTS",
        {"gemini": FakeGeminiAgent, "claude": FakeClaudeAgent},
    )

    config = Config(
        default_agent="claude",
        agents={
            "gemini": AgentConfig(enabled=True),
            "claude": AgentConfig(enabled=True),
        },
    )
    manager = AgentManager(config)

    assert manager.select_startup_agent() == "gemini"
    assert manager.get_available_agents() == ["gemini"]
    assert manager.switch_agent("gemini") is True


def test_status_table_data_exposes_availability(monkeypatch):
    """The UI status data should reflect normalized availability."""
    monkeypatch.setattr(
        cachewraith.agents,
        "_AGENTS",
        {"gemini": FakeGeminiAgent, "claude": FakeClaudeAgent},
    )

    manager = AgentManager(Config())
    rows = {row.name: row for row in manager.get_status_table_data()}

    assert rows["gemini"].available is True
    assert rows["claude"].available is False
    assert rows["claude"].status == "not_installed"

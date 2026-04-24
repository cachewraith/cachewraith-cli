"""Tests for shared agent helpers."""

from __future__ import annotations

from cachewraith.agents.base import AgentStatus, BaseAgent


class DummyAgent(BaseAgent):
    name = "dummy"
    display_name = "Dummy"
    description = "Dummy agent"
    cli_command = "dummy"

    def check_status(self) -> AgentStatus:
        return AgentStatus.AVAILABLE

    def send_message(self, message, context=None):
        yield message


def test_format_quota_error_is_condensed():
    """Quota errors should be summarized into a short UI-friendly message."""
    agent = DummyAgent(config={"model": "dummy-pro"})

    message = agent._format_cli_error(
        (
            "TerminalQuotaError: You have exhausted your capacity on this model. "
            "Your quota will reset after 21m42s. Full report available at: /tmp/report.json"
        ),
        1,
    )

    assert "rate limited" in message.lower()
    assert "21m42s" in message
    assert "/agent" in message


def test_get_model_name_returns_configured_model():
    """The configured model should be available for the UI."""
    agent = DummyAgent(config={"model": "dummy-pro"})

    assert agent.get_model_name() == "dummy-pro"

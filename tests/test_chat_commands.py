"""Tests for chat slash command parsing."""

from __future__ import annotations

from cachewraith.ui.chat_view import parse_slash_command


def test_parse_switch_alias():
    """The switch alias should normalize to the agent command."""
    assert parse_slash_command("/switch claude") == ("agent", "claude")


def test_parse_unknown_command_still_returns_name():
    """Unknown slash commands should still parse for UI handling."""
    assert parse_slash_command("/wat") == ("wat", "")


def test_non_command_returns_none():
    """Plain chat messages should not parse as commands."""
    assert parse_slash_command("hello world") is None

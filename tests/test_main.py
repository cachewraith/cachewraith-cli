"""Tests for the public entrypoint."""

from __future__ import annotations

from cachewraith import main as main_module


def test_main_version(capsys):
    """The version flag should print version information and exit cleanly."""
    assert main_module.main(["--version"]) == 0
    output = capsys.readouterr().out
    assert "CacheWraith" in output


def test_main_launches_app(monkeypatch):
    """Running the CLI without flags should launch the TUI app."""
    launched = []

    def fake_launch_app():
        launched.append(True)
        return 0

    monkeypatch.setattr(main_module, "launch_app", fake_launch_app)

    assert main_module.main([]) == 0
    assert launched == [True]

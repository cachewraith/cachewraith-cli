"""Main entry point for CacheWraith."""

from __future__ import annotations

import argparse
import sys

from rich.console import Console

from cachewraith import __version__
from cachewraith.core.config import get_config
from cachewraith.ui.app import CacheWraithApp

console = Console()


def build_parser() -> argparse.ArgumentParser:
    """Build the public CLI parser."""
    parser = argparse.ArgumentParser(
        prog="cachewraith-cli",
        description="CacheWraith terminal-first AI chat workspace",
    )
    parser.add_argument(
        "--version",
        action="store_true",
        help="Show version and exit.",
    )
    return parser


def launch_app() -> int:
    """Launch the Textual application."""
    config = get_config()
    app = CacheWraithApp(config=config)
    app.run()
    return 0


def main(argv: list[str] | None = None) -> int:
    """Run the public CacheWraith CLI."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.version:
        console.print(f"CacheWraith {__version__}")
        return 0

    try:
        return launch_app()
    except KeyboardInterrupt:
        return 130
    except Exception as exc:
        console.print(f"[red]Error:[/red] {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())

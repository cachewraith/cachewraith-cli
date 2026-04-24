"""Main Textual app for CacheWraith."""

from __future__ import annotations

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.widgets import Footer, Header

from cachewraith.agents.manager import AgentManager
from cachewraith.core.config import Config, get_config
from cachewraith.core.history import HistoryManager
from cachewraith.ui.agent_selector import AgentSelectorScreen
from cachewraith.ui.chat_view import ChatView


class CacheWraithApp(App):
    """Main CacheWraith terminal workspace."""

    CSS = """
    Screen {
        layout: vertical;
    }

    .chat-container {
        width: 100%;
        height: 1fr;
    }

    .chat-header {
        height: auto;
        padding: 0 1;
        background: $surface-darken-1;
        color: $text;
        text-style: bold;
    }

    .message-scroll {
        height: 1fr;
        border: round $primary-darken-2;
        background: $surface;
        padding: 1;
    }

    .messages-container {
        width: 100%;
        height: auto;
    }

    .input-area {
        height: auto;
        padding: 1 0 0 0;
    }

    #message-input {
        width: 1fr;
    }

    #send-btn {
        width: 10;
        margin-left: 1;
    }

    .status-bar {
        height: auto;
        padding: 0 1;
        margin-top: 1;
        background: $surface-darken-1;
        color: $text-muted;
    }

    .modal-panel {
        width: 90;
        max-width: 90;
        height: auto;
        padding: 1 2 2 2;
        border: round $accent;
        background: $surface;
        margin: 3 0;
    }

    .agent-selector {
        align: center middle;
    }

    .selector-title {
        text-align: center;
        text-style: bold;
        color: $accent;
        margin-bottom: 1;
    }

    .selector-subtitle {
        text-align: center;
        color: $text-muted;
        margin-bottom: 1;
    }

    .agent-list {
        width: 100%;
        height: 16;
        border: solid $primary-darken-1;
        background: $surface-darken-1;
    }

    .agent-option {
        width: 100%;
        height: auto;
        padding: 0 1 1 1;
    }

    .agent-card {
        width: 100%;
        height: 1;
    }

    .agent-name {
        width: 1fr;
        text-style: bold;
    }

    .agent-status {
        width: 18;
        text-align: right;
        color: $text-muted;
    }

    .agent-description {
        color: $text-muted;
        margin-top: 1;
        height: auto;
    }

    .selector-actions {
        height: auto;
        margin-top: 1;
    }

    #confirm-agent {
        width: 1fr;
        margin-right: 1;
    }

    #cancel-agent {
        width: 16;
    }
    """

    BINDINGS = [
        Binding("ctrl+c", "quit", "Quit", show=True),
        Binding("ctrl+s", "switch_agent", "Switch Agent", show=True),
    ]

    TITLE = "CacheWraith"
    SUB_TITLE = "Terminal-first AI chat workspace"

    def __init__(self, config: Config | None = None, **kwargs):
        self.config = config or get_config()
        self.agent_manager = AgentManager(self.config)
        self.history_manager = HistoryManager(self.config)
        self.current_agent: str | None = None
        super().__init__(**kwargs)

    def compose(self) -> ComposeResult:
        """Compose the app layout."""
        yield Header()
        yield ChatView(
            self.agent_manager,
            self.history_manager,
            id="chat-view",
        )
        yield Footer()

    def on_mount(self):
        """Initialize the startup session."""
        chat_view = self.query_one("#chat-view", ChatView)
        selected_agent = self.agent_manager.select_startup_agent()
        self.current_agent = selected_agent
        chat_view.start_session(selected_agent)

    def action_switch_agent(self):
        """Open the agent selector modal."""
        self.push_screen(
            AgentSelectorScreen(self.agent_manager),
            self._handle_agent_selected,
        )

    def _handle_agent_selected(self, agent_name: str | None):
        """Apply the selected agent and reset the chat context."""
        if not agent_name:
            return

        if not self.agent_manager.switch_agent(agent_name):
            self.notify(
                f"Agent '{agent_name}' is not available right now.",
                severity="warning",
            )
            return

        self.current_agent = agent_name
        chat_view = self.query_one("#chat-view", ChatView)
        chat_view.start_session(
            agent_name,
            notice=(
                "Switched agents. Chat context resets on agent changes so each "
                "session stays clean and predictable."
            ),
        )

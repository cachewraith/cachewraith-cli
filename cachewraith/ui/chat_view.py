"""Chat view component for CacheWraith."""

from __future__ import annotations

import asyncio
from datetime import datetime
from time import perf_counter
from typing import Optional

from rich.markdown import Markdown
from rich.panel import Panel
from rich.text import Text
from textual.containers import Horizontal, ScrollableContainer, Vertical
from textual.widgets import Button, Input, Static

from cachewraith.agents.base import Message as ChatMessage
from cachewraith.agents.manager import AgentManager
from cachewraith.core.history import HistoryManager
from cachewraith.utils import format_duration, truncate_text

SUPPORTED_COMMANDS = {
    "help",
    "agent",
    "switch",
    "status",
    "history",
    "clear",
    "exit",
}


def parse_slash_command(raw: str) -> Optional[tuple[str, str]]:
    """Parse a slash command from the message input."""
    text = raw.strip()
    if not text.startswith("/"):
        return None

    parts = text[1:].split(maxsplit=1)
    if not parts or not parts[0]:
        return ("help", "")

    command = parts[0].lower()
    argument = parts[1].strip() if len(parts) > 1 else ""
    if command == "switch":
        command = "agent"
    return (command, argument)


class MessageBubble(Static):
    """A rendered chat message."""

    def __init__(self, message: ChatMessage, **kwargs):
        self.message = message
        super().__init__(self._build_panel(), **kwargs)

    def update_message(self, message: ChatMessage) -> None:
        """Refresh the rendered bubble from the current message state."""
        self.message = message
        self.update(self._build_panel())

    def _build_panel(self) -> Panel:
        """Build the panel renderable for the bubble."""
        return Panel(
            self._build_body(),
            title=self._build_title(),
            border_style=self._border_color(),
            padding=(0, 1),
        )

    def _build_title(self) -> str:
        """Build the panel title."""
        timestamp = self.message.timestamp.strftime("%H:%M")
        if self.message.role == "user":
            return f"You | {timestamp}"
        if self.message.role == "system":
            return f"CacheWraith | {timestamp}"
        return f"{self.message.agent_name or 'Assistant'} | {timestamp}"

    def _build_body(self):
        """Build the panel body renderable."""
        content = self.message.content or "_Thinking..._"

        if self.message.role == "user":
            return Text(content)
        return Markdown(content)

    def _border_color(self) -> str:
        """Pick the border color for the bubble."""
        if self.message.role == "user":
            return "cyan"
        if self.message.role == "system":
            return "yellow"
        return "green"


class ChatView(Static):
    """Main chat interface."""

    def __init__(
        self,
        agent_manager: AgentManager,
        history_manager: HistoryManager,
        **kwargs,
    ):
        self.agent_manager = agent_manager
        self.history_manager = history_manager
        self.agent_name: str | None = None
        self.agent = None
        self.messages: list[ChatMessage] = []
        self.is_generating = False
        super().__init__(**kwargs)

    def compose(self):
        with Vertical(classes="chat-container"):
            yield Static("", id="chat-header", classes="chat-header")
            with ScrollableContainer(id="message-scroll", classes="message-scroll"):
                yield Vertical(id="messages", classes="messages-container")
            with Horizontal(classes="input-area"):
                yield Input(
                    placeholder="Type a message or /help for commands",
                    id="message-input",
                )
                yield Button("Send", id="send-btn", variant="primary")
            yield Static("", id="status-bar", classes="status-bar")

    def on_mount(self):
        """Focus the message input after the widget mounts."""
        self.focus_message_input()

    def start_session(self, agent_name: str | None, notice: str | None = None) -> None:
        """Start or reset the visible chat session."""
        self.agent_name = agent_name
        self.agent = (
            self.agent_manager.get_agent_instance(agent_name)
            if agent_name
            else None
        )
        self.is_generating = False
        self.messages = []
        self._clear_rendered_messages()
        self._refresh_layout()

        if agent_name is None:
            self._append_system_message(self._setup_message())
            return

        agent_info = self.agent_manager.get_agent_info(agent_name)
        display_name = agent_info.display_name if agent_info else agent_name
        model = self._current_model_name()
        model_line = f"Model: `{model}`.\n\n" if model else ""
        intro = notice or (
            f"Chatting with **{display_name}**.\n\n"
            f"{model_line}"
            "Use `/help` for commands. Switching agents resets the current chat context."
        )
        self._append_system_message(intro)
        self.focus_message_input()

    def focus_message_input(self) -> None:
        """Focus the message input."""
        self.query_one("#message-input", Input).focus()

    def on_input_submitted(self, event: Input.Submitted):
        """Handle message submission from Enter."""
        if event.input.id != "message-input":
            return
        self._handle_submission(event.input.value)
        event.input.value = ""

    def on_button_pressed(self, event: Button.Pressed):
        """Handle send button clicks."""
        if event.button.id != "send-btn":
            return
        input_widget = self.query_one("#message-input", Input)
        self._handle_submission(input_widget.value)
        input_widget.value = ""

    def _handle_submission(self, content: str) -> None:
        """Handle user input from the chat box."""
        text = content.strip()
        if not text or self.is_generating:
            return

        parsed = parse_slash_command(text)
        if parsed is not None:
            command, argument = parsed
            self._run_command(command, argument)
            return

        if self.agent is None or self.agent_name is None:
            self._append_system_message(self._setup_message())
            return

        self._send_prompt(text)

    def _run_command(self, command: str, argument: str) -> None:
        """Execute an internal slash command."""
        if command not in SUPPORTED_COMMANDS:
            self._append_system_message(
                f"Unknown command `/{command}`.\n\nUse `/help` to see the supported commands."
            )
            return

        if command == "help":
            self._append_system_message(self._help_message())
            return

        if command == "agent":
            self.app.action_switch_agent()
            return

        if command == "status":
            self._append_system_message(self._status_message())
            return

        if command == "history":
            limit = 10
            if argument.isdigit():
                limit = max(1, min(int(argument), 20))
            self._append_system_message(self._history_message(limit))
            return

        if command == "clear":
            self.start_session(
                self.agent_name,
                notice=(
                    "Chat cleared. This session is ready for a fresh conversation."
                    if self.agent_name
                    else self._setup_message()
                ),
            )
            return

        if command == "exit":
            self.app.exit()

    def _send_prompt(self, prompt: str) -> None:
        """Append a user message and begin streaming the assistant response."""
        user_message = ChatMessage(
            role="user",
            content=prompt,
            timestamp=datetime.now(),
        )
        self._append_message(user_message)

        agent_info = self.agent_manager.get_agent_info(self.agent_name)
        assistant_message = ChatMessage(
            role="assistant",
            content="",
            timestamp=datetime.now(),
            agent_name=agent_info.display_name if agent_info else self.agent_name,
            metadata={"error": False, "streaming": True},
        )
        bubble = self._append_message(assistant_message)

        self.is_generating = True
        self._refresh_layout()
        self.run_worker(
            self._stream_response(prompt, assistant_message, bubble),
            exclusive=True,
        )

    async def _stream_response(
        self,
        prompt: str,
        assistant_message: ChatMessage,
        bubble: MessageBubble,
    ) -> None:
        """Stream the selected agent response into the live bubble."""
        started = perf_counter()

        try:
            await asyncio.to_thread(
                self._read_agent_stream,
                prompt,
                assistant_message,
                bubble,
            )
        except Exception as exc:
            assistant_message.content = f"Error: {exc}"
            assistant_message.metadata = {"error": True, "streaming": False}
            bubble.update_message(assistant_message)
        finally:
            if not assistant_message.content.strip():
                assistant_message.content = "No response received."
                assistant_message.metadata = {"error": True, "streaming": False}
                bubble.update_message(assistant_message)

            if assistant_message.metadata is None:
                assistant_message.metadata = {}
            assistant_message.metadata["streaming"] = False

            self.is_generating = False
            self._refresh_layout()
            self.scroll_to_bottom()
            self.history_manager.add_entry(
                provider=self.agent_name or "unknown",
                prompt=prompt,
                response=assistant_message.content,
                success=not assistant_message.metadata.get("error", False),
                execution_time=perf_counter() - started,
            )

    def _read_agent_stream(
        self,
        prompt: str,
        assistant_message: ChatMessage,
        bubble: MessageBubble,
    ) -> None:
        """Read the agent stream from a worker thread."""
        if self.agent is None:
            raise RuntimeError("No active agent is available.")

        chunks: list[str] = []
        for chunk in self.agent.send_message(prompt, context=self.messages):
            chunks.append(chunk)
            current = "".join(chunks).strip()
            self.app.call_from_thread(
                self._update_streaming_bubble,
                assistant_message,
                bubble,
                current,
            )

    def _update_streaming_bubble(
        self,
        assistant_message: ChatMessage,
        bubble: MessageBubble,
        text: str,
    ) -> None:
        """Refresh the visible assistant bubble while a response streams."""
        assistant_message.content = text or assistant_message.content
        assistant_message.metadata = {
            "error": False,
            "streaming": True,
        }
        bubble.update_message(assistant_message)
        self.scroll_to_bottom()

    def _append_message(self, message: ChatMessage) -> MessageBubble:
        """Append a message to state and UI."""
        self.messages.append(message)
        bubble = MessageBubble(message, classes=f"message-bubble {message.role}")
        self.query_one("#messages", Vertical).mount(bubble)
        self.scroll_to_bottom()
        return bubble

    def _append_system_message(self, content: str) -> None:
        """Append a system bubble."""
        self._append_message(
            ChatMessage(
                role="system",
                content=content,
                timestamp=datetime.now(),
                agent_name="CacheWraith",
            )
        )

    def _clear_rendered_messages(self) -> None:
        """Remove all visible message widgets."""
        container = self.query_one("#messages", Vertical)
        for child in list(container.children):
            child.remove()

    def scroll_to_bottom(self) -> None:
        """Scroll to the latest message."""
        try:
            scroll = self.query_one("#message-scroll", ScrollableContainer)
            scroll.scroll_end(animate=False)
        except Exception:
            return

    def _refresh_layout(self) -> None:
        """Refresh header and status text."""
        header = self.query_one("#chat-header", Static)
        status_bar = self.query_one("#status-bar", Static)
        input_widget = self.query_one("#message-input", Input)
        send_button = self.query_one("#send-btn", Button)

        if self.agent_name:
            agent_info = self.agent_manager.get_agent_info(self.agent_name)
            if agent_info:
                model = self._current_model_name()
                model_suffix = f" [{model}]" if model else ""
                header.update(
                    f"[b]CacheWraith[/b] | {agent_info.icon} {agent_info.display_name}{model_suffix}"
                )
                status = (
                    f"Current agent: {agent_info.display_name} | "
                    f"Model: {model or 'default'} | "
                    "Ctrl+S or /agent to switch | /help for commands"
                )
            else:
                header.update("[b]CacheWraith[/b]")
                status = "Use /help for commands."
        else:
            header.update("[b]CacheWraith[/b] | Setup")
            status = "Install Gemini CLI or Claude Code, then restart CacheWraith."

        if self.is_generating:
            status = f"{status} | Streaming response..."

        status_bar.update(f"[dim]{status}[/dim]")
        input_widget.disabled = False
        send_button.disabled = self.is_generating

    def _help_message(self) -> str:
        """Return help text for slash commands."""
        return "\n".join(
            [
                "## Commands",
                "",
                "- `/help` shows this command list.",
                "- `/agent` or `/switch` opens the agent selector.",
                "- `/status` shows Gemini and Claude availability.",
                "- `/history [n]` shows recent prompts and results.",
                "- `/clear` clears the visible chat and resets the session.",
                "- `/exit` closes CacheWraith.",
                "",
                "Switching agents resets the active chat context on purpose.",
            ]
        )

    def _status_message(self) -> str:
        """Return a status summary for the supported agents."""
        lines = ["## Agent Status", ""]
        for row in self.agent_manager.get_status_table_data():
            availability = "available" if row.available else row.status.replace("_", " ")
            agent = self.agent_manager.get_agent_instance(row.name)
            model = agent.get_model_name() if agent else None
            model_text = f" | model `{model}`" if model else ""
            lines.append(
                f"- `{row.name}`: **{availability}** | version `{row.version}`{model_text}"
            )
        return "\n".join(lines)

    def _history_message(self, limit: int) -> str:
        """Return a recent history summary."""
        entries = self.history_manager.get_entries(limit=limit)
        if not entries:
            return "## Recent History\n\nNo completed prompts have been saved yet."

        lines = ["## Recent History", ""]
        for entry in entries:
            status = "ok" if entry.success else "failed"
            duration = (
                format_duration(entry.execution_time)
                if entry.execution_time is not None
                else "-"
            )
            prompt = truncate_text(entry.prompt.replace("\n", " "), 60)
            response = truncate_text(entry.response.replace("\n", " "), 60)
            lines.append(
                f"- `{entry.provider}` | {status} | {duration} | "
                f"prompt: `{prompt}` | response: `{response}`"
            )
        return "\n".join(lines)

    def _setup_message(self) -> str:
        """Return the in-app setup help shown when no agents are ready."""
        return "\n".join(
            [
                "## Setup Required",
                "",
                "No supported agents are available yet.",
                "",
                "Install one of these CLIs and restart CacheWraith:",
                "",
                "- `npm install -g @google/gemini-cli`",
                "- `npm install -g @anthropic-ai/claude-code`",
                "",
                "You can still use `/status` to inspect what CacheWraith detects.",
            ]
        )

    def _current_model_name(self) -> Optional[str]:
        """Return the configured model for the active agent."""
        if self.agent is None:
            return None
        return self.agent.get_model_name()

"""Agent selector modal for CacheWraith."""

from __future__ import annotations

from typing import Optional

from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Label, ListItem, ListView, Static

from cachewraith.agents.base import AgentInfo, AgentStatus
from cachewraith.agents.manager import AgentManager


class AgentOption(ListItem):
    """A selectable list item that displays agent information."""

    def __init__(self, agent_info: AgentInfo, is_current: bool = False, **kwargs):
        self.agent_info = agent_info
        self.is_current = is_current
        super().__init__(disabled=not agent_info.available, **kwargs)

    def compose(self):
        with Vertical(classes="agent-option"):
            with Horizontal(classes="agent-card"):
                name = self.agent_info.display_name
                if self.is_current:
                    name = f"{name} (current)"

                icon_label = Label(
                    f"{self.agent_info.icon} {name}",
                    classes="agent-name",
                )
                icon_label.styles.color = self.agent_info.color
                yield icon_label
                yield Label(self._get_status_text(), classes="agent-status")

            description = self.agent_info.description
            if self.agent_info.version:
                description = f"{description}\nVersion: {self.agent_info.version}"
            yield Static(description, classes="agent-description")

    def _get_status_text(self) -> str:
        """Get status indicator text."""
        if self.agent_info.available:
            return "Available"
        if self.agent_info.status == AgentStatus.NOT_INSTALLED:
            return "Not Installed"
        if self.agent_info.status == AgentStatus.NOT_CONFIGURED:
            return "Not Configured"
        if self.agent_info.status == AgentStatus.RATE_LIMITED:
            return "Rate Limited"
        return self.agent_info.status.value.replace("_", " ").title()


class AgentSelectorScreen(ModalScreen[Optional[str]]):
    """Modal agent selector used from the chat workspace."""

    BINDINGS = [
        Binding("escape", "cancel", "Close", show=False),
        Binding("enter", "choose", "Choose", show=False),
    ]

    def __init__(self, agent_manager: AgentManager):
        super().__init__()
        self.agent_manager = agent_manager

    def compose(self):
        agents = self._get_sorted_agents()
        current_agent = self.agent_manager.get_current_agent()
        initial_index = self._get_initial_index(agents)

        with Vertical(classes="agent-selector modal-panel"):
            yield Static("[b]Switch Agent[/b]", classes="selector-title")
            yield Static(
                "[dim]Select Gemini or Claude. Switching agents starts a fresh chat context.[/dim]",
                classes="selector-subtitle",
            )

            yield ListView(
                *[
                    AgentOption(agent_info, is_current=agent_info.name == current_agent)
                    for agent_info in agents
                ],
                id="agent-list",
                classes="agent-list",
                initial_index=initial_index,
            )

            with Horizontal(classes="selector-actions"):
                yield Button("Use Agent", id="confirm-agent", variant="primary")
                yield Button("Cancel", id="cancel-agent", variant="default")

    def on_mount(self):
        """Focus the list when the modal opens."""
        self.query_one("#agent-list", ListView).focus()

    def on_list_view_selected(self, event: ListView.Selected):
        """Apply the selected agent immediately."""
        if event.list_view.id != "agent-list":
            return
        item = event.item
        if isinstance(item, AgentOption):
            self._dismiss_agent(item.agent_info.name)

    def on_button_pressed(self, event: Button.Pressed):
        """Handle modal buttons."""
        if event.button.id == "confirm-agent":
            self.action_choose()
            return
        if event.button.id == "cancel-agent":
            self.dismiss(None)

    def action_choose(self):
        """Choose the currently highlighted agent."""
        list_view = self.query_one("#agent-list", ListView)
        item = list_view.highlighted_child
        if isinstance(item, AgentOption):
            self._dismiss_agent(item.agent_info.name)
            return
        self.notify("Choose an available agent first.", severity="warning")

    def action_cancel(self):
        """Close the selector without changing agents."""
        self.dismiss(None)

    def _dismiss_agent(self, agent_name: str) -> None:
        """Dismiss the modal if the agent can be selected."""
        info = self.agent_manager.get_agent_info(agent_name)
        if info is None or not info.available:
            self.notify(f"Agent '{agent_name}' is not available.", severity="warning")
            return
        self.dismiss(agent_name)

    def _get_sorted_agents(self) -> list[AgentInfo]:
        """Sort agents so current and available agents appear first."""
        current = self.agent_manager.get_current_agent()
        priority = {"gemini": 0, "claude": 1}

        return sorted(
            self.agent_manager.get_all_agents(),
            key=lambda info: (
                0 if info.name == current else 1,
                0 if info.available else 1,
                priority.get(info.name, 99),
                info.display_name.lower(),
            ),
        )

    @staticmethod
    def _get_initial_index(agents: list[AgentInfo]) -> Optional[int]:
        """Pick the highlighted agent when the list opens."""
        for index, agent in enumerate(agents):
            if agent.available:
                return index
        return None

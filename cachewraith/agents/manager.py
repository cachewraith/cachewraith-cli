"""Agent manager for CacheWraith."""

from dataclasses import dataclass
from typing import Dict, List, Optional

from cachewraith.agents import get_agent
from cachewraith.agents.base import AgentInfo, AgentStatus, BaseAgent
from cachewraith.core.config import Config, get_config


@dataclass
class AgentState:
    """State of an agent."""
    info: AgentInfo
    instance: Optional[BaseAgent] = None


@dataclass
class AgentStatusRow:
    """Normalized agent status data for the UI."""

    name: str
    display_name: str
    description: str
    icon: str
    color: str
    status: str
    version: str
    available: bool


class AgentManager:
    """Manages AI agents and their states."""
    
    def __init__(self, config: Optional[Config] = None):
        self.config = config or get_config()
        self._agents: Dict[str, AgentState] = {}
        self._current_agent: Optional[str] = None
        self._refresh_states()
    
    def _refresh_states(self) -> None:
        """Refresh all agent states."""
        from cachewraith.agents import list_agents
        
        refreshed: Dict[str, AgentState] = {}
        for name in list_agents():
            agent_class = get_agent(name)
            agent_config = self.config.agents.get(name)
            config_dict = agent_config.__dict__ if agent_config else {}
            
            instance = agent_class(config=config_dict)
            info = instance.get_info()
            if not self._is_enabled(name):
                info.available = False
                if info.status == AgentStatus.AVAILABLE:
                    info.status = AgentStatus.NOT_CONFIGURED

            refreshed[name] = AgentState(
                info=info,
                instance=instance if self._is_enabled(name) else None,
            )

        self._agents = refreshed

    def _is_enabled(self, name: str) -> bool:
        """Return whether the configured agent is enabled."""
        agent_config = self.config.agents.get(name)
        return True if agent_config is None else agent_config.enabled

    def refresh(self) -> None:
        """Refresh agent state from the current environment."""
        self._refresh_states()
    
    def get_available_agents(self) -> List[str]:
        """Get list of available (installed + configured) agents."""
        self.refresh()
        return [
            name for name, state in self._agents.items()
            if self._is_enabled(name) and state.info.available
        ]
    
    def get_all_agents(self) -> List[AgentInfo]:
        """Get info for all agents."""
        self.refresh()
        return [state.info for state in self._agents.values()]
    
    def get_agent_info(self, name: str) -> Optional[AgentInfo]:
        """Get info for a specific agent."""
        if name in self._agents:
            return self._agents[name].info
        return None
    
    def get_agent_instance(self, name: str) -> Optional[BaseAgent]:
        """Get an active agent instance."""
        if not self._is_enabled(name):
            return None

        if name in self._agents:
            state = self._agents[name]
            if state.instance is None:
                agent_class = get_agent(name)
                agent_config = self.config.agents.get(name)
                state.instance = agent_class(config=agent_config.__dict__ if agent_config else {})
            return state.instance
        return None
    
    def switch_agent(self, name: str) -> bool:
        """Set the current active agent."""
        self.refresh()

        if name not in self._agents:
            return False
        
        state = self._agents[name]
        if not self._is_enabled(name) or not state.info.available:
            return False
        
        self._current_agent = name
        self.config.default_agent = name
        self.config.default_provider = name
        self.config.save()
        return True

    def set_current_agent(self, name: str) -> bool:
        """Backward-compatible alias for switching agents."""
        return self.switch_agent(name)
    
    def get_current_agent(self) -> Optional[str]:
        """Get the current active agent name."""
        self.refresh()

        if self._current_agent and self._current_agent in self.get_available_agents():
            return self._current_agent

        return self._pick_preferred_agent()
    
    def get_current_agent_instance(self) -> Optional[BaseAgent]:
        """Get the current active agent instance."""
        current = self.get_current_agent()
        if current:
            return self.get_agent_instance(current)
        return None
    
    def auto_select(self) -> Optional[str]:
        """Auto-select the best available agent."""
        selected = self._pick_preferred_agent()
        if selected:
            self.switch_agent(selected)
        return selected

    def select_startup_agent(self) -> Optional[str]:
        """Resolve the preferred startup agent without forcing the user through a selector."""
        selected = self._pick_preferred_agent()
        self._current_agent = selected
        return selected

    def _pick_preferred_agent(self) -> Optional[str]:
        """Pick the best available agent for the current session."""
        available = self.get_available_agents()
        if not available:
            return None

        preferred = [self.config.default_agent, self.config.default_provider, "gemini", "claude"]
        for name in preferred:
            if name and name in available:
                return name
        return available[0]

    def get_status_table_data(self) -> List[AgentStatusRow]:
        """Return normalized agent status rows for UI rendering."""
        self.refresh()
        rows: List[AgentStatusRow] = []
        for info in self.get_all_agents():
            rows.append(
                AgentStatusRow(
                    name=info.name,
                    display_name=info.display_name,
                    description=info.description,
                    icon=info.icon,
                    color=info.color,
                    status=info.status.value,
                    version=info.version or "-",
                    available=self._is_enabled(info.name) and info.available,
                )
            )
        return rows

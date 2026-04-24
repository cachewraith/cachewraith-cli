"""AI agent integrations for CacheWraith."""

from .base import BaseAgent, AgentStatus
from .gemini_agent import GeminiAgent
from .claude_agent import ClaudeAgent

__all__ = ["BaseAgent", "AgentStatus", "GeminiAgent", "ClaudeAgent", "get_agent"]

_AGENTS = {
    "gemini": GeminiAgent,
    "claude": ClaudeAgent,
}


def get_agent(name: str):
    """Get an agent class by name."""
    if name not in _AGENTS:
        raise ValueError(f"Unknown agent: {name}")
    return _AGENTS[name]


def list_agents() -> list:
    """List all available agent names."""
    return list(_AGENTS.keys())

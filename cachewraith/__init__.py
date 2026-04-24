"""CacheWraith - Terminal UI for AI coding agents."""

__version__ = "1.0.0"
__author__ = "CacheWraith Contributors"

from .core.config import Config, get_config
from .agents.manager import AgentManager

__all__ = ["Config", "get_config", "AgentManager", "__version__"]

"""Configuration management for CacheWraith."""

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

import yaml
from platformdirs import user_config_dir, user_data_dir


@dataclass
class AgentConfig:
    """Configuration for an AI agent."""
    enabled: bool = True
    model: Optional[str] = None
    api_key_env: Optional[str] = None
    extra_args: List[str] = field(default_factory=list)
    color: str = "cyan"  # For UI theming
    icon: str = "🤖"


@dataclass
class UIConfig:
    """Configuration for the UI."""
    theme: str = "dark"
    show_timestamps: bool = True
    compact_mode: bool = False
    auto_save_chats: bool = True
    max_chat_history: int = 100


@dataclass
class HistoryConfig:
    """Configuration for history management."""
    max_entries: int = 1000
    save_to_file: bool = True
    ignore_patterns: List[str] = field(default_factory=lambda: ["password", "secret", "token"])


@dataclass
class Config:
    """Main configuration class - unified for CLI and TUI."""
    # CLI mode settings (from ai-switcher)
    default_provider: Optional[str] = None  # alias for default_agent
    default_agent: Optional[str] = None
    auto_fallback: bool = True
    auto_switch_on_limit: bool = True
    show_rate_limit_warnings: bool = True
    
    # Agent/provider configurations
    agents: Dict[str, AgentConfig] = field(default_factory=dict)
    providers: Dict[str, AgentConfig] = field(default_factory=dict)  # alias
    
    # UI settings (TUI mode)
    ui: UIConfig = field(default_factory=UIConfig)
    
    # History settings
    history: HistoryConfig = field(default_factory=HistoryConfig)
    
    _config_path: Optional[Path] = None
    _data_dir: Optional[Path] = None
    
    def __post_init__(self):
        """Initialize defaults and keep compatibility aliases in sync."""
        if not self.agents:
            self.agents = {
                "gemini": AgentConfig(
                    enabled=True,
                    model="gemini-2.5-pro",
                    color="blue",
                    icon="🔷"
                ),
                "claude": AgentConfig(
                    enabled=True,
                    model="claude-3-opus",
                    color="orange",
                    icon="🟠"
                ),
                "gpt": AgentConfig(
                    enabled=False,
                    model="gpt-4",
                    api_key_env="OPENAI_API_KEY",
                    color="green",
                    icon="🟢"
                ),
            }

        if not self.providers:
            self.providers = dict(self.agents)

        if self.default_provider and not self.default_agent:
            self.default_agent = self.default_provider
        elif self.default_agent and not self.default_provider:
            self.default_provider = self.default_agent
    
    @classmethod
    def get_config_dir(cls) -> Path:
        """Get the configuration directory."""
        config_dir = Path(user_config_dir("cachewraith", "cachewraith"))
        config_dir.mkdir(parents=True, exist_ok=True)
        return config_dir
    
    @classmethod
    def get_data_dir(cls) -> Path:
        """Get the data directory."""
        data_dir = Path(user_data_dir("cachewraith", "cachewraith"))
        data_dir.mkdir(parents=True, exist_ok=True)
        return data_dir
    
    @property
    def config_path(self) -> Path:
        """Get the configuration file path."""
        if self._config_path is None:
            self._config_path = self.get_config_dir() / "config.yaml"
        return self._config_path
    
    @property
    def data_dir(self) -> Path:
        """Get the data directory."""
        if self._data_dir is None:
            self._data_dir = self.get_data_dir()
        return self._data_dir
    
    def save(self) -> None:
        """Save configuration to file."""
        self.default_provider = self.default_agent or self.default_provider
        self.providers = dict(self.agents)

        config_dict = asdict(self)
        config_dict.pop("_config_path", None)
        config_dict.pop("_data_dir", None)
        
        with open(self.config_path, "w") as f:
            yaml.dump(config_dict, f, default_flow_style=False, sort_keys=False)
    
    @classmethod
    def load(cls) -> "Config":
        """Load configuration from file or create default."""
        config_path = cls.get_config_dir() / "config.yaml"
        defaults = cls()
        
        if config_path.exists():
            try:
                with open(config_path, "r") as f:
                    raw_data = yaml.safe_load(f) or {}
            except (OSError, yaml.YAMLError):
                raw_data = {}

            data = raw_data if isinstance(raw_data, dict) else {}

            providers_data = cls._ensure_mapping(data.pop("providers", {}))
            agents_data = cls._ensure_mapping(data.pop("agents", {}))
            merged_agents = {**providers_data, **agents_data}

            agents = dict(defaults.agents)
            for name, agent_data in merged_agents.items():
                if isinstance(name, str):
                    agents[name] = cls._load_agent_config(agent_data)

            config = cls(
                default_provider=cls._load_optional_str(
                    data.get("default_provider"),
                    defaults.default_provider,
                ),
                default_agent=cls._load_optional_str(
                    data.get("default_agent"),
                    defaults.default_agent,
                ),
                auto_fallback=cls._load_bool(
                    data.get("auto_fallback"),
                    defaults.auto_fallback,
                ),
                auto_switch_on_limit=cls._load_bool(
                    data.get("auto_switch_on_limit"),
                    defaults.auto_switch_on_limit,
                ),
                show_rate_limit_warnings=cls._load_bool(
                    data.get("show_rate_limit_warnings"),
                    defaults.show_rate_limit_warnings,
                ),
                agents=agents,
                providers=dict(agents),
                ui=cls._load_ui_config(data.get("ui"), defaults.ui),
                history=cls._load_history_config(data.get("history"), defaults.history),
            )
            config._config_path = config_path
            return config
        
        config = defaults
        config._config_path = config_path
        config.save()
        return config
    
    def get_enabled_agents(self) -> List[str]:
        """Get list of enabled agents."""
        return [name for name, cfg in self.agents.items() if cfg.enabled]
    
    def get_provider_config(self, name: str) -> Optional[AgentConfig]:
        """Get configuration for a specific provider/agent."""
        # Try agents first, then providers
        if name in self.agents:
            return self.agents[name]
        if name in self.providers:
            return self.providers[name]
        return None
    
    def set_default_provider(self, name: str) -> None:
        """Set the default provider/agent."""
        if name not in self.agents and name not in self.providers and name != "auto":
            raise ValueError(f"Unknown provider: {name}")
        self.default_provider = name
        self.default_agent = name  # Keep both in sync
        self.save()
    
    def get_fallback_order(self) -> List[str]:
        """Get providers in fallback order."""
        enabled = [
            (name, cfg) for name, cfg in self.agents.items()
            if cfg.enabled and hasattr(cfg, 'fallback_order')
        ]
        enabled.sort(key=lambda x: getattr(x[1], 'fallback_order', 0))
        return [name for name, _ in enabled] or self.get_enabled_agents()

    @staticmethod
    def _ensure_mapping(value: Any) -> Mapping[str, Any]:
        """Return a mapping when possible, otherwise an empty mapping."""
        if isinstance(value, dict):
            return value
        return {}

    @staticmethod
    def _load_bool(value: Any, default: bool) -> bool:
        """Load a boolean while safely falling back on invalid values."""
        if isinstance(value, bool):
            return value
        return default

    @staticmethod
    def _load_int(value: Any, default: int, minimum: int = 1) -> int:
        """Load an integer while preserving sane bounds."""
        if isinstance(value, int) and not isinstance(value, bool) and value >= minimum:
            return value
        return default

    @staticmethod
    def _load_optional_str(value: Any, default: Optional[str]) -> Optional[str]:
        """Load an optional string."""
        if value is None:
            return default
        if isinstance(value, str):
            return value
        return default

    @staticmethod
    def _load_str(value: Any, default: str) -> str:
        """Load a string value."""
        if isinstance(value, str) and value:
            return value
        return default

    @staticmethod
    def _load_str_list(value: Any, default: List[str]) -> List[str]:
        """Load a list of strings."""
        if isinstance(value, list):
            return [item for item in value if isinstance(item, str)]
        return list(default)

    @classmethod
    def _load_agent_config(cls, data: Any) -> AgentConfig:
        """Safely load an agent configuration."""
        defaults = AgentConfig()
        raw = cls._ensure_mapping(data)
        return AgentConfig(
            enabled=cls._load_bool(raw.get("enabled"), defaults.enabled),
            model=cls._load_optional_str(raw.get("model"), defaults.model),
            api_key_env=cls._load_optional_str(raw.get("api_key_env"), defaults.api_key_env),
            extra_args=cls._load_str_list(raw.get("extra_args"), defaults.extra_args),
            color=cls._load_str(raw.get("color"), defaults.color),
            icon=cls._load_str(raw.get("icon"), defaults.icon),
        )

    @classmethod
    def _load_ui_config(cls, data: Any, defaults: UIConfig) -> UIConfig:
        """Safely load UI configuration."""
        raw = cls._ensure_mapping(data)
        return UIConfig(
            theme=cls._load_str(raw.get("theme"), defaults.theme),
            show_timestamps=cls._load_bool(
                raw.get("show_timestamps"),
                defaults.show_timestamps,
            ),
            compact_mode=cls._load_bool(
                raw.get("compact_mode"),
                defaults.compact_mode,
            ),
            auto_save_chats=cls._load_bool(
                raw.get("auto_save_chats"),
                defaults.auto_save_chats,
            ),
            max_chat_history=cls._load_int(
                raw.get("max_chat_history"),
                defaults.max_chat_history,
            ),
        )

    @classmethod
    def _load_history_config(cls, data: Any, defaults: HistoryConfig) -> HistoryConfig:
        """Safely load history configuration."""
        raw = cls._ensure_mapping(data)
        return HistoryConfig(
            max_entries=cls._load_int(raw.get("max_entries"), defaults.max_entries),
            save_to_file=cls._load_bool(raw.get("save_to_file"), defaults.save_to_file),
            ignore_patterns=cls._load_str_list(
                raw.get("ignore_patterns"),
                defaults.ignore_patterns,
            ),
        )


_config: Optional[Config] = None


def get_config() -> Config:
    """Get the global configuration instance."""
    global _config
    if _config is None:
        _config = Config.load()
    return _config

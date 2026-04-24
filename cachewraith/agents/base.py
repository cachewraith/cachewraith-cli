"""Base agent class for CacheWraith."""

import re
import shutil
import subprocess
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any, Dict, Generator, List, Optional


class AgentStatus(Enum):
    """Status of an agent."""
    AVAILABLE = "available"
    NOT_INSTALLED = "not_installed"
    NOT_CONFIGURED = "not_configured"
    RATE_LIMITED = "rate_limited"
    ERROR = "error"
    BUSY = "busy"


@dataclass
class Message:
    """A chat message."""
    role: str  # "user", "assistant", "system"
    content: str
    timestamp: datetime
    agent_name: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


@dataclass
class AgentInfo:
    """Information about an agent."""
    name: str
    display_name: str
    description: str
    status: AgentStatus
    available: bool
    version: Optional[str] = None
    icon: str = "🤖"
    color: str = "cyan"


class BaseAgent(ABC):
    """Base class for all AI agents."""
    
    name: str = ""
    display_name: str = ""
    description: str = ""
    cli_command: str = ""
    install_url: str = ""
    icon: str = "🤖"
    color: str = "cyan"
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self._status: AgentStatus = AgentStatus.NOT_INSTALLED
        self._last_error: Optional[str] = None
    
    @classmethod
    def is_installed(cls) -> bool:
        """Check if the agent CLI is installed."""
        return shutil.which(cls.cli_command) is not None
    
    @abstractmethod
    def check_status(self) -> AgentStatus:
        """Check if the agent is available and configured."""
        pass
    
    @abstractmethod
    def send_message(self, message: str, context: Optional[List[Message]] = None) -> Generator[str, None, None]:
        """Send a message and yield response chunks (streaming)."""
        pass
    
    def execute_command(self, cmd: List[str], timeout: int = 300) -> tuple:
        """Execute a CLI command safely."""
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
                env=self._get_env(),
            )
            return result.returncode, result.stdout, result.stderr
        except subprocess.TimeoutExpired:
            return -1, "", "Command timed out"
        except Exception as e:
            return -1, "", str(e)
    
    def _get_env(self) -> Optional[Dict[str, str]]:
        """Get environment variables."""
        import os
        env_vars = self.config.get("env_vars", {})
        if env_vars:
            env = os.environ.copy()
            env.update(env_vars)
            return env
        return None

    def stream_command(
        self,
        cmd: List[str],
    ) -> Generator[str, None, None]:
        """Execute a subprocess and yield stdout as it arrives."""
        try:
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=self._get_env(),
                bufsize=1,
            )
        except Exception as exc:
            raise RuntimeError(str(exc)) from exc

        if process.stdout is None or process.stderr is None:
            raise RuntimeError("Streaming pipes are unavailable.")

        for output in iter(process.stdout.readline, ""):
            if output:
                yield output
            if output == "" and process.poll() is not None:
                break

        stderr = process.stderr.read().strip()
        return_code = process.wait()
        if return_code != 0:
            detail = self._format_cli_error(stderr, return_code)
            raise RuntimeError(detail)

    def get_model_name(self) -> Optional[str]:
        """Return the configured model name for display in the UI."""
        model = self.config.get("model")
        if isinstance(model, str) and model.strip():
            return model.strip()
        return None

    def _format_cli_error(self, stderr: str, return_code: int) -> str:
        """Condense noisy CLI stderr into a user-facing error summary."""
        text = stderr.strip()
        if not text:
            return f"{self.display_name} exited with code {return_code}."

        summarized = self._summarize_error_text(text)
        if summarized:
            return summarized

        first_line = next(
            (line.strip() for line in text.splitlines() if line.strip()),
            "",
        )
        return first_line or f"{self.display_name} exited with code {return_code}."

    def _summarize_error_text(self, text: str) -> Optional[str]:
        """Extract the most useful portion of an agent CLI failure."""
        lowered = text.lower()

        if any(term in lowered for term in ["quota_exhausted", "quota exhausted", "exhausted your capacity"]):
            reset_match = re.search(
                r"reset(?: after)?\s+([0-9a-zA-Z\s]+?)(?:[.,]|$)",
                text,
                re.IGNORECASE,
            )
            reset_hint = ""
            if reset_match:
                reset_hint = f" Quota resets after {reset_match.group(1).strip()}."
            return (
                f"{self.display_name} is rate limited right now."
                f"{reset_hint} Try again later or switch agents with /agent."
            )

        if any(term in lowered for term in ["rate limit", "too many requests", "429"]):
            return (
                f"{self.display_name} is rate limited right now. "
                "Try again later or switch agents with /agent."
            )

        if any(term in lowered for term in ["not authenticated", "login", "api key", "unauthorized"]):
            return (
                f"{self.display_name} is installed but not authenticated. "
                f"Complete the CLI login flow and try again."
            )

        if "full report available at:" in lowered:
            report_match = re.search(r"full report available at:\s*(\S+)", text, re.IGNORECASE)
            report_hint = f" Full report: `{report_match.group(1)}`." if report_match else ""
            return f"{self.display_name} returned an error.{report_hint}"

        return None
    
    def get_info(self) -> AgentInfo:
        """Get information about this agent."""
        status = self.check_status() if self.is_installed() else AgentStatus.NOT_INSTALLED
        return AgentInfo(
            name=self.name,
            display_name=self.display_name,
            description=self.description,
            status=status,
            available=status == AgentStatus.AVAILABLE,
            version=self.get_version(),
            icon=self.icon,
            color=self.color,
        )
    
    @classmethod
    def get_version(cls) -> Optional[str]:
        """Get the installed version."""
        try:
            result = subprocess.run(
                [cls.cli_command, "--version"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if result.returncode == 0:
                return result.stdout.strip() or result.stderr.strip()
        except Exception:
            pass
        return None

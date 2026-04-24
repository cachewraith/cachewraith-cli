"""Base provider class for CLI mode."""

import shutil
import subprocess
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Optional, List, Dict, Any, Generator


class ProviderStatus(Enum):
    """Status of a provider."""
    AVAILABLE = "available"
    NOT_INSTALLED = "not_installed"
    NOT_CONFIGURED = "not_configured"
    RATE_LIMITED = "rate_limited"
    ERROR = "error"
    DISABLED = "disabled"


@dataclass
class RateLimitInfo:
    """Information about rate limiting."""
    is_limited: bool = False
    retry_after: Optional[int] = None
    limit: Optional[int] = None
    remaining: Optional[int] = None
    reset_time: Optional[datetime] = None
    message: Optional[str] = None


@dataclass
class ExecutionResult:
    """Result of executing a command."""
    success: bool
    return_code: int
    stdout: str
    stderr: str
    rate_limit_info: Optional[RateLimitInfo] = None
    execution_time: float = 0.0


class BaseProvider(ABC):
    """Base class for all AI providers."""
    
    name: str = ""
    display_name: str = ""
    description: str = ""
    cli_command: str = ""
    install_command: str = ""
    
    rate_limit_patterns = [
        "rate limit", "rate exceeded", "too many requests",
        "429", "quota exceeded", "limit exceeded", "try again later",
    ]
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self._status: Optional[ProviderStatus] = None
        self._last_error: Optional[str] = None
    
    @classmethod
    def is_installed(cls) -> bool:
        """Check if the provider CLI is installed."""
        return shutil.which(cls.cli_command) is not None
    
    @abstractmethod
    def check_status(self) -> ProviderStatus:
        """Check if the provider is available and configured."""
        pass
    
    @abstractmethod
    def build_command(self, prompt: str, files: Optional[List[str]] = None,
                     interactive: bool = False, **kwargs) -> List[str]:
        """Build the command to execute for this provider."""
        pass
    
    def execute(self, prompt: str, files: Optional[List[str]] = None,
                interactive: bool = False, **kwargs) -> ExecutionResult:
        """Execute a command with this provider."""
        import time
        
        cmd = self.build_command(prompt, files, interactive, **kwargs)
        
        start_time = time.time()
        try:
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=300,
                env=self._get_env(),
            )
            execution_time = time.time() - start_time
            
            rate_limit_info = self._check_rate_limit(result.stdout, result.stderr)
            
            return ExecutionResult(
                success=result.returncode == 0 and not rate_limit_info.is_limited,
                return_code=result.returncode,
                stdout=result.stdout,
                stderr=result.stderr,
                rate_limit_info=rate_limit_info,
                execution_time=execution_time,
            )
        except subprocess.TimeoutExpired:
            return ExecutionResult(
                success=False, return_code=-1, stdout="",
                stderr="Command timed out after 5 minutes",
                execution_time=time.time() - start_time,
            )
        except Exception as e:
            return ExecutionResult(
                success=False, return_code=-1, stdout="",
                stderr=str(e), execution_time=time.time() - start_time,
            )
    
    def execute_streaming(self, prompt: str, files: Optional[List[str]] = None,
                       **kwargs) -> Generator[str, None, None]:
        """Execute with streaming output."""
        cmd = self.build_command(prompt, files, **kwargs)
        
        try:
            process = subprocess.Popen(
                cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, env=self._get_env(),
            )
            
            while True:
                output = process.stdout.readline()
                if output == "" and process.poll() is not None:
                    break
                if output:
                    yield output
            
            stderr = process.stderr.read()
            if stderr and process.returncode != 0:
                yield f"\n[Error: {stderr}]"
        except Exception as e:
            yield f"[Error: {str(e)}]"
    
    def _get_env(self) -> Optional[Dict[str, str]]:
        """Get environment variables."""
        import os
        env_vars = self.config.get("env_vars", {})
        if env_vars:
            env = os.environ.copy()
            env.update(env_vars)
            return env
        return None
    
    def _check_rate_limit(self, stdout: str, stderr: str) -> RateLimitInfo:
        """Check output for rate limiting."""
        combined = (stdout + stderr).lower()
        
        for pattern in self.rate_limit_patterns:
            if pattern in combined:
                retry_after = None
                import re
                match = re.search(r'(\d+)\s*(seconds?|secs?|s)', combined)
                if match:
                    retry_after = int(match.group(1))
                
                return RateLimitInfo(
                    is_limited=True, retry_after=retry_after,
                    message=f"Rate limit: {pattern}",
                )
        return RateLimitInfo(is_limited=False)
    
    def get_info(self) -> Dict[str, Any]:
        """Get provider info."""
        return {
            "name": self.name,
            "display_name": self.display_name,
            "description": self.description,
            "installed": self.is_installed(),
            "status": self.check_status().value if self.is_installed() else "not_installed",
            "install_command": self.install_command,
        }
    
    @classmethod
    def get_version(cls) -> Optional[str]:
        """Get installed version."""
        try:
            result = subprocess.run(
                [cls.cli_command, "--version"],
                capture_output=True, text=True, timeout=5,
            )
            if result.returncode == 0:
                return result.stdout.strip() or result.stderr.strip()
        except Exception:
            pass
        return None

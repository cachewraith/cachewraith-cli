"""Claude provider for CLI mode."""

from typing import List, Optional, Dict, Any

from .base import BaseProvider, ProviderStatus


class ClaudeProvider(BaseProvider):
    """Anthropic Claude Code provider."""
    
    name = "claude"
    display_name = "Claude Code"
    description = "Claude 3 Opus - Thoughtful and thorough"
    cli_command = "claude"
    install_command = "npm install -g @anthropic-ai/claude-code"
    
    rate_limit_patterns = BaseProvider.rate_limit_patterns + [
        "anthropic", "claude rate", "billing", "payment", "credit",
    ]
    
    def check_status(self) -> ProviderStatus:
        """Check if Claude is available."""
        if not self.is_installed():
            return ProviderStatus.NOT_INSTALLED
        
        code, stdout, stderr = self.execute_command([self.cli_command, "--version"], timeout=10)
        
        if code == 0:
            return ProviderStatus.AVAILABLE
        
        error_lower = (stdout + stderr).lower()
        if any(x in error_lower for x in ["not authenticated", "login", "api key", "auth"]):
            return ProviderStatus.NOT_CONFIGURED
        if any(x in error_lower for x in ["rate", "limit", "quota"]):
            return ProviderStatus.RATE_LIMITED
        
        return ProviderStatus.ERROR
    
    def build_command(self, prompt: str, files: Optional[List[str]] = None,
                     interactive: bool = False, **kwargs) -> List[str]:
        """Build Claude CLI command."""
        cmd = [self.cli_command]
        
        model = self.config.get("model")
        if model:
            cmd.extend(["--model", model])
        
        extra_args = self.config.get("extra_args", [])
        if extra_args:
            cmd.extend(extra_args)
        
        if files:
            for f in files:
                cmd.extend(["--file", f])
        
        cmd.append(prompt)
        return cmd

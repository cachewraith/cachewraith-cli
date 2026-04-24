"""Aider provider for CLI mode."""

from typing import List, Optional, Dict, Any

from .base import BaseProvider, ProviderStatus


class AiderProvider(BaseProvider):
    """Aider coding assistant provider."""
    
    name = "aider"
    display_name = "Aider"
    description = "Aider - AI pair programming (requires API keys)"
    cli_command = "aider"
    install_command = "pip install aider-chat"
    
    rate_limit_patterns = BaseProvider.rate_limit_patterns + [
        "openai", "anthropic api", "api error", "invalid api key",
    ]
    
    def check_status(self) -> ProviderStatus:
        """Check if Aider is available."""
        if not self.is_installed():
            return ProviderStatus.NOT_INSTALLED
        
        code, stdout, stderr = self.execute_command([self.cli_command, "--version"], timeout=10)
        
        if code == 0:
            import os
            has_openai = bool(os.environ.get("OPENAI_API_KEY"))
            has_anthropic = bool(os.environ.get("ANTHROPIC_API_KEY"))
            
            if not has_openai and not has_anthropic:
                return ProviderStatus.NOT_CONFIGURED
            return ProviderStatus.AVAILABLE
        
        return ProviderStatus.ERROR
    
    def build_command(self, prompt: str, files: Optional[List[str]] = None,
                     interactive: bool = False, **kwargs) -> List[str]:
        """Build Aider command."""
        cmd = [self.cli_command]
        
        model = self.config.get("model")
        if model:
            cmd.extend(["--model", model])
        
        extra_args = self.config.get("extra_args", [])
        if extra_args:
            cmd.extend(extra_args)
        
        cmd.extend(["--message", prompt])
        
        if files:
            cmd.extend(files)
        
        return cmd

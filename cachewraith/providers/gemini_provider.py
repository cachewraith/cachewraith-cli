"""Gemini provider for CLI mode."""

from typing import List, Optional, Dict, Any

from .base import BaseProvider, ProviderStatus


class GeminiProvider(BaseProvider):
    """Google Gemini CLI provider."""
    
    name = "gemini"
    display_name = "Gemini CLI"
    description = "Google Gemini 2.5 Pro - Fast and capable"
    cli_command = "gemini"
    install_command = "npm install -g @google/gemini-cli"
    
    rate_limit_patterns = BaseProvider.rate_limit_patterns + [
        "quota", "daily limit", "resource exhausted", "gemini api error",
    ]
    
    def check_status(self) -> ProviderStatus:
        """Check if Gemini is available."""
        if not self.is_installed():
            return ProviderStatus.NOT_INSTALLED
        
        code, stdout, stderr = self.execute_command([self.cli_command, "--version"], timeout=10)
        
        if code == 0:
            return ProviderStatus.AVAILABLE
        
        if "not authenticated" in stderr.lower() or "login" in stderr.lower():
            return ProviderStatus.NOT_CONFIGURED
        
        return ProviderStatus.ERROR
    
    def build_command(self, prompt: str, files: Optional[List[str]] = None,
                     interactive: bool = False, **kwargs) -> List[str]:
        """Build Gemini CLI command."""
        cmd = [self.cli_command]
        
        model = self.config.get("model", "gemini-2.5-pro")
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

"""Gemini agent integration."""

from typing import Generator, List, Optional

from .base import BaseAgent, AgentStatus, Message


class GeminiAgent(BaseAgent):
    """Google Gemini agent."""
    
    name = "gemini"
    display_name = "Gemini"
    description = "Google Gemini 2.5 Pro - Fast and capable"
    cli_command = "gemini"
    install_url = "https://github.com/google-gemini/gemini-cli"
    icon = "🔷"
    color = "blue"
    
    def check_status(self) -> AgentStatus:
        """Check if Gemini is available."""
        if not self.is_installed():
            return AgentStatus.NOT_INSTALLED
        
        code, stdout, stderr = self.execute_command([self.cli_command, "--version"], timeout=10)
        
        if code == 0:
            return AgentStatus.AVAILABLE
        
        if "not authenticated" in stderr.lower() or "login" in stderr.lower():
            return AgentStatus.NOT_CONFIGURED
        
        return AgentStatus.ERROR
    
    def send_message(self, message: str, context: Optional[List[Message]] = None) -> Generator[str, None, None]:
        """Send message to Gemini and stream response."""
        cmd = [self.cli_command]

        model = self.config.get("model", "gemini-2.5-pro")
        if model:
            cmd.extend(["--model", model])

        extra_args = self.config.get("extra_args", [])
        if extra_args:
            cmd.extend(extra_args)

        cmd.append(message)
        yield from self.stream_command(cmd)

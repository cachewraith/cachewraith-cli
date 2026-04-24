"""Claude agent integration."""

from typing import Generator, List, Optional

from .base import BaseAgent, AgentStatus, Message


class ClaudeAgent(BaseAgent):
    """Anthropic Claude agent."""
    
    name = "claude"
    display_name = "Claude"
    description = "Claude 3 Opus - Thoughtful and thorough"
    cli_command = "claude"
    install_url = "https://github.com/anthropics/claude-code"
    icon = "🟠"
    color = "orange"
    
    def check_status(self) -> AgentStatus:
        """Check if Claude is available."""
        if not self.is_installed():
            return AgentStatus.NOT_INSTALLED
        
        code, stdout, stderr = self.execute_command([self.cli_command, "--version"], timeout=10)
        
        if code == 0:
            return AgentStatus.AVAILABLE
        
        error_lower = (stdout + stderr).lower()
        if any(x in error_lower for x in ["not authenticated", "login", "api key"]):
            return AgentStatus.NOT_CONFIGURED
        
        if any(x in error_lower for x in ["rate", "limit", "quota"]):
            return AgentStatus.RATE_LIMITED
        
        return AgentStatus.ERROR
    
    def send_message(self, message: str, context: Optional[List[Message]] = None) -> Generator[str, None, None]:
        """Send message to Claude and stream response."""
        cmd = [self.cli_command]

        model = self.config.get("model")
        if model:
            cmd.extend(["--model", model])

        extra_args = self.config.get("extra_args", [])
        if extra_args:
            cmd.extend(extra_args)

        cmd.append(message)
        yield from self.stream_command(cmd)

"""Logging configuration for agents."""

import logging
import sys
from pathlib import Path
from typing import Optional

from ..core.config import get_settings


def setup_agent_logging(
    log_level: Optional[str] = None,
    log_file: Optional[Path] = None,
    enable_console: bool = True
) -> None:
    """Set up logging configuration for agents.
    
    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: Path to log file (uses config default if None)
        enable_console: Whether to enable console logging
    """
    settings = get_settings()
    
    # Use provided values or fall back to settings
    if log_level is None:
        log_level = settings.log_level
    
    if log_file is None:
        log_file = settings.log_file
    
    # Convert string level to logging constant
    numeric_level = getattr(logging, log_level.upper(), logging.INFO)
    
    # Create formatter
    formatter = logging.Formatter(
        fmt='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Get root logger for agents
    logger = logging.getLogger('agents')
    logger.setLevel(numeric_level)
    
    # Clear existing handlers
    logger.handlers.clear()
    
    # Add console handler if enabled
    if enable_console:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(numeric_level)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)
    
    # Add file handler if log file is specified
    if log_file:
        # Ensure log directory exists
        log_file.parent.mkdir(parents=True, exist_ok=True)
        
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(numeric_level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    
    logger.info(f"Agent logging configured - Level: {log_level}, File: {log_file}")


def get_agent_logger(agent_name: str) -> logging.Logger:
    """Get a logger for a specific agent.
    
    Args:
        agent_name: Name of the agent
        
    Returns:
        Logger instance for the agent
    """
    return logging.getLogger(f'agents.{agent_name.lower()}')


def log_agent_operation(
    agent_name: str,
    operation: str,
    details: Optional[str] = None,
    level: str = "INFO"
) -> None:
    """Log an agent operation.
    
    Args:
        agent_name: Name of the agent
        operation: Operation being performed
        details: Additional details about the operation
        level: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
    """
    logger = get_agent_logger(agent_name)
    log_level = getattr(logging, level.upper(), logging.INFO)
    
    message = f"Operation: {operation}"
    if details:
        message += f" - {details}"
    
    logger.log(log_level, message)


def log_agent_error(
    agent_name: str,
    error: Exception,
    context: Optional[str] = None
) -> None:
    """Log an agent error.
    
    Args:
        agent_name: Name of the agent
        error: Exception that occurred
        context: Additional context about the error
    """
    logger = get_agent_logger(agent_name)
    
    message = f"Error: {str(error)}"
    if context:
        message = f"{context} - {message}"
    
    logger.error(message, exc_info=True)


def log_conversation_message(
    agent_name: str,
    role: str,
    content: str,
    truncate_length: int = 200
) -> None:
    """Log a conversation message.
    
    Args:
        agent_name: Name of the agent
        role: Message role (user, assistant, system)
        content: Message content
        truncate_length: Maximum length of content to log
    """
    logger = get_agent_logger(agent_name)
    
    # Truncate long content
    if len(content) > truncate_length:
        content = content[:truncate_length] + "..."
    
    logger.debug(f"Conversation [{role}]: {content}")


class AgentLoggerAdapter(logging.LoggerAdapter):
    """Logger adapter that adds agent context to log messages."""
    
    def __init__(self, logger: logging.Logger, agent_name: str):
        """Initialize the adapter.
        
        Args:
            logger: Base logger
            agent_name: Name of the agent
        """
        super().__init__(logger, {"agent_name": agent_name})
    
    def process(self, msg, kwargs):
        """Process the log message to add agent context."""
        return f"[{self.extra['agent_name']}] {msg}", kwargs
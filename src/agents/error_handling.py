"""Error handling utilities for agents."""

import asyncio
import functools
import time
from typing import Any, Callable, Optional, Type, TypeVar, Union

from .logging_config import log_agent_error

T = TypeVar('T')


class AgentRetryError(Exception):
    """Exception raised when all retry attempts are exhausted."""
    
    def __init__(self, message: str, last_exception: Exception, attempts: int):
        super().__init__(message)
        self.last_exception = last_exception
        self.attempts = attempts


class AgentTimeoutError(Exception):
    """Exception raised when an agent operation times out."""
    pass


class AgentValidationError(Exception):
    """Exception raised when agent input validation fails."""
    pass


def retry_on_failure(
    max_retries: int = 3,
    delay: float = 1.0,
    backoff_factor: float = 2.0,
    exceptions: tuple = (Exception,),
    agent_name: Optional[str] = None
):
    """Decorator to retry agent operations on failure.
    
    Args:
        max_retries: Maximum number of retry attempts
        delay: Initial delay between retries in seconds
        backoff_factor: Factor to multiply delay by after each retry
        exceptions: Tuple of exceptions to catch and retry on
        agent_name: Name of the agent (for logging)
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs) -> T:
            last_exception = None
            current_delay = delay
            
            for attempt in range(max_retries + 1):
                try:
                    if asyncio.iscoroutinefunction(func):
                        return await func(*args, **kwargs)
                    else:
                        return func(*args, **kwargs)
                        
                except exceptions as e:
                    last_exception = e
                    
                    if agent_name:
                        log_agent_error(
                            agent_name,
                            e,
                            f"Attempt {attempt + 1}/{max_retries + 1} failed"
                        )
                    
                    if attempt < max_retries:
                        await asyncio.sleep(current_delay)
                        current_delay *= backoff_factor
                    else:
                        # All retries exhausted
                        error_msg = f"Operation failed after {max_retries + 1} attempts"
                        raise AgentRetryError(error_msg, last_exception, max_retries + 1)
            
            # This should never be reached, but just in case
            raise last_exception
        
        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs) -> T:
            last_exception = None
            current_delay = delay
            
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                        
                except exceptions as e:
                    last_exception = e
                    
                    if agent_name:
                        log_agent_error(
                            agent_name,
                            e,
                            f"Attempt {attempt + 1}/{max_retries + 1} failed"
                        )
                    
                    if attempt < max_retries:
                        time.sleep(current_delay)
                        current_delay *= backoff_factor
                    else:
                        # All retries exhausted
                        error_msg = f"Operation failed after {max_retries + 1} attempts"
                        raise AgentRetryError(error_msg, last_exception, max_retries + 1)
            
            # This should never be reached, but just in case
            raise last_exception
        
        # Return appropriate wrapper based on whether function is async
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper
    
    return decorator


def timeout_after(seconds: float, agent_name: Optional[str] = None):
    """Decorator to add timeout to agent operations.
    
    Args:
        seconds: Timeout in seconds
        agent_name: Name of the agent (for logging)
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs) -> T:
            try:
                return await asyncio.wait_for(func(*args, **kwargs), timeout=seconds)
            except asyncio.TimeoutError:
                error_msg = f"Operation timed out after {seconds} seconds"
                if agent_name:
                    log_agent_error(
                        agent_name,
                        AgentTimeoutError(error_msg),
                        "Operation timeout"
                    )
                raise AgentTimeoutError(error_msg)
        
        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs) -> T:
            # For sync functions, we can't easily implement timeout
            # This would require threading, which is complex
            # For now, just call the function normally
            return func(*args, **kwargs)
        
        # Return appropriate wrapper based on whether function is async
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper
    
    return decorator


def validate_input(
    validator: Callable[[Any], bool],
    error_message: str = "Input validation failed",
    agent_name: Optional[str] = None
):
    """Decorator to validate agent input.
    
    Args:
        validator: Function that returns True if input is valid
        error_message: Error message to raise if validation fails
        agent_name: Name of the agent (for logging)
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs) -> T:
            # Validate the first argument (typically the input)
            if args and not validator(args[0]):
                error = AgentValidationError(error_message)
                if agent_name:
                    log_agent_error(agent_name, error, "Input validation failed")
                raise error
            
            if asyncio.iscoroutinefunction(func):
                return await func(*args, **kwargs)
            else:
                return func(*args, **kwargs)
        
        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs) -> T:
            # Validate the first argument (typically the input)
            if args and not validator(args[0]):
                error = AgentValidationError(error_message)
                if agent_name:
                    log_agent_error(agent_name, error, "Input validation failed")
                raise error
            
            return func(*args, **kwargs)
        
        # Return appropriate wrapper based on whether function is async
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper
    
    return decorator


def handle_exceptions(
    exception_handlers: dict,
    default_handler: Optional[Callable[[Exception], Any]] = None,
    agent_name: Optional[str] = None
):
    """Decorator to handle specific exceptions in agent operations.
    
    Args:
        exception_handlers: Dict mapping exception types to handler functions
        default_handler: Default handler for unhandled exceptions
        agent_name: Name of the agent (for logging)
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs) -> T:
            try:
                if asyncio.iscoroutinefunction(func):
                    return await func(*args, **kwargs)
                else:
                    return func(*args, **kwargs)
                    
            except Exception as e:
                # Log the error
                if agent_name:
                    log_agent_error(agent_name, e, "Exception occurred in operation")
                
                # Find appropriate handler
                for exception_type, handler in exception_handlers.items():
                    if isinstance(e, exception_type):
                        if asyncio.iscoroutinefunction(handler):
                            return await handler(e)
                        else:
                            return handler(e)
                
                # Use default handler if available
                if default_handler:
                    if asyncio.iscoroutinefunction(default_handler):
                        return await default_handler(e)
                    else:
                        return default_handler(e)
                
                # Re-raise if no handler found
                raise
        
        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs) -> T:
            try:
                return func(*args, **kwargs)
                    
            except Exception as e:
                # Log the error
                if agent_name:
                    log_agent_error(agent_name, e, "Exception occurred in operation")
                
                # Find appropriate handler
                for exception_type, handler in exception_handlers.items():
                    if isinstance(e, exception_type):
                        return handler(e)
                
                # Use default handler if available
                if default_handler:
                    return default_handler(e)
                
                # Re-raise if no handler found
                raise
        
        # Return appropriate wrapper based on whether function is async
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper
    
    return decorator


class ErrorContext:
    """Context manager for handling agent errors."""
    
    def __init__(
        self,
        agent_name: str,
        operation: str,
        suppress_exceptions: bool = False
    ):
        """Initialize error context.
        
        Args:
            agent_name: Name of the agent
            operation: Description of the operation
            suppress_exceptions: Whether to suppress exceptions
        """
        self.agent_name = agent_name
        self.operation = operation
        self.suppress_exceptions = suppress_exceptions
        self.exception: Optional[Exception] = None
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_val:
            self.exception = exc_val
            log_agent_error(
                self.agent_name,
                exc_val,
                f"Error in operation: {self.operation}"
            )
            
            if self.suppress_exceptions:
                return True  # Suppress the exception
        
        return False  # Don't suppress the exception
    
    def has_error(self) -> bool:
        """Check if an error occurred."""
        return self.exception is not None
    
    def get_error(self) -> Optional[Exception]:
        """Get the error that occurred."""
        return self.exception
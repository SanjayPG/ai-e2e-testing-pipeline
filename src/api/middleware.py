"""FastAPI middleware for error handling and logging."""

import time
import logging
import traceback
from typing import Callable
from fastapi import Request, Response, HTTPException
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from ..agents.error_handling import (
    AgentValidationError, AgentRetryError, AgentTimeoutError
)

logger = logging.getLogger(__name__)


async def logging_middleware(request: Request, call_next: Callable) -> Response:
    """Log all HTTP requests and responses."""
    start_time = time.time()
    
    # Log request
    logger.info(
        f"Request: {request.method} {request.url.path} "
        f"from {request.client.host if request.client else 'unknown'}"
    )
    
    # Process request
    response = await call_next(request)
    
    # Calculate processing time
    process_time = time.time() - start_time
    
    # Log response
    logger.info(
        f"Response: {response.status_code} "
        f"processed in {process_time:.4f}s"
    )
    
    # Add processing time header
    response.headers["X-Process-Time"] = str(process_time)
    
    return response


async def error_handler(request: Request, call_next: Callable) -> Response:
    """Handle application errors and return appropriate responses."""
    try:
        response = await call_next(request)
        return response
    
    except AgentValidationError as e:
        logger.error(f"Validation error: {str(e)}")
        return JSONResponse(
            status_code=400,
            content={
                "error": "Validation Error",
                "message": str(e),
                "type": "validation_error",
                "details": getattr(e, 'details', None)
            }
        )
    
    except AgentRetryError as e:
        logger.error(f"Retry error: {str(e)}")
        return JSONResponse(
            status_code=422,
            content={
                "error": "Retry Error",
                "message": str(e),
                "type": "retry_error",
                "attempts": getattr(e, 'attempts', None)
            }
        )
    
    except AgentTimeoutError as e:
        logger.error(f"Timeout error: {str(e)}")
        return JSONResponse(
            status_code=408,
            content={
                "error": "Timeout Error",
                "message": str(e),
                "type": "timeout_error"
            }
        )
    
    except HTTPException as e:
        # Re-raise HTTP exceptions to let FastAPI handle them
        raise e
    
    except Exception as e:
        # Log unexpected errors with full traceback
        logger.error(f"Unexpected error: {str(e)}")
        logger.error(f"Traceback: {traceback.format_exc()}")
        
        return JSONResponse(
            status_code=500,
            content={
                "error": "Internal Server Error",
                "message": "An unexpected error occurred",
                "type": "internal_error"
            }
        )


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Simple rate limiting middleware."""
    
    def __init__(self, app, calls_per_minute: int = 60):
        super().__init__(app)
        self.calls_per_minute = calls_per_minute
        self.clients = {}
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Apply rate limiting per client IP."""
        client_ip = request.client.host if request.client else "unknown"
        current_time = time.time()
        
        # Clean old entries
        self.clients = {
            ip: timestamps for ip, timestamps in self.clients.items()
            if any(t > current_time - 60 for t in timestamps)
        }
        
        # Check rate limit
        if client_ip in self.clients:
            recent_calls = [
                t for t in self.clients[client_ip] 
                if t > current_time - 60
            ]
            if len(recent_calls) >= self.calls_per_minute:
                return JSONResponse(
                    status_code=429,
                    content={
                        "error": "Rate Limit Exceeded",
                        "message": f"Maximum {self.calls_per_minute} calls per minute allowed"
                    }
                )
            self.clients[client_ip] = recent_calls + [current_time]
        else:
            self.clients[client_ip] = [current_time]
        
        response = await call_next(request)
        return response
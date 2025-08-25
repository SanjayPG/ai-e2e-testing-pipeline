"""Main FastAPI application entry point."""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import logging
import uvicorn

from .routers import pipeline, downloads, status, websocket, human_review
from .middleware import error_handler, logging_middleware
from ..core.config import get_settings
from ..agents.logging_config import setup_agent_logging


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    setup_agent_logging()
    logger = logging.getLogger(__name__)
    logger.info("Starting E2E Testing Flow API")
    
    yield
    
    # Shutdown
    logger.info("Shutting down E2E Testing Flow API")


def create_app() -> FastAPI:
    """Create and configure FastAPI application."""
    settings = get_settings()
    
    app = FastAPI(
        title="E2E Testing Flow API",
        description="Automated end-to-end testing pipeline with human-in-the-loop capabilities",
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan
    )
    
    # Add CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # Configure appropriately for production
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # Add custom middleware
    app.middleware("http")(logging_middleware)
    app.middleware("http")(error_handler)
    
    # Include routers
    app.include_router(pipeline.router, prefix="/api/v1/pipeline", tags=["pipeline"])
    app.include_router(downloads.router, prefix="/api/v1/downloads", tags=["downloads"])
    app.include_router(status.router, prefix="/api/v1/status", tags=["status"])
    app.include_router(websocket.router, prefix="/api/v1/ws", tags=["websocket"])
    app.include_router(human_review.router, prefix="/api/v1/review", tags=["human-review"])
    
    @app.get("/")
    async def root():
        """Root endpoint."""
        return {
            "message": "E2E Testing Flow API",
            "version": "1.0.0",
            "docs": "/docs"
        }
    
    @app.get("/health")
    async def health_check():
        """Health check endpoint."""
        return {
            "status": "healthy",
            "service": "e2e-testing-flow-api"
        }
    
    return app


# Create the app instance
app = create_app()


if __name__ == "__main__":
    settings = get_settings()
    uvicorn.run(
        "src.api.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
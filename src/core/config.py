"""Configuration management for the E2E Testing Flow application."""

import os
from pathlib import Path
from typing import List, Optional, Union

from pydantic import Field, field_validator, ConfigDict
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )
    
    # OpenAI Configuration
    openai_api_key: Optional[str] = Field(default=None, description="OpenAI API key")
    openai_model: str = Field(default="gpt-4o-mini", description="OpenAI model to use")
    openai_base_url: str = Field(default="https://api.openai.com/v1", description="OpenAI API base URL")
    
    # Application Configuration
    app_name: str = Field(default="E2E Testing Flow", description="Application name")
    app_version: str = Field(default="0.1.0", description="Application version")
    debug: bool = Field(default=False, description="Enable debug mode")
    log_level: str = Field(default="INFO", description="Logging level")
    
    # Server Configuration
    host: str = Field(default="0.0.0.0", description="Server host")
    port: int = Field(default=8000, description="Server port")
    reload: bool = Field(default=False, description="Enable auto-reload")
    
    # File Storage Configuration
    upload_dir: Path = Field(default=Path("./uploads"), description="Upload directory")
    output_dir: Path = Field(default=Path("./outputs"), description="Output directory")
    max_file_size: int = Field(default=16777216, description="Maximum file size in bytes")  # 16MB
    
    # Pipeline Configuration
    max_pipeline_timeout: int = Field(default=3600, description="Maximum pipeline timeout in seconds")  # 1 hour
    max_concurrent_pipelines: int = Field(default=5, description="Maximum concurrent pipelines")
    enable_human_in_loop: bool = Field(default=True, description="Enable human-in-the-loop workflow")
    
    # Security Configuration
    secret_key: str = Field(default="dev-secret-key", description="Secret key for security")
    cors_origins: List[str] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://localhost:8080"],
        description="CORS allowed origins"
    )
    
    # MCP Configuration (Optional)
    mcp_enabled: bool = Field(default=False, description="Enable MCP integration")
    mcp_server_url: str = Field(default="http://localhost:8001", description="MCP server URL")
    mcp_timeout: int = Field(default=30, description="MCP timeout in seconds")
    
    # Database Configuration
    database_url: str = Field(default="sqlite:///./e2e_testing.db", description="Database URL")
    
    # Monitoring and Logging
    enable_metrics: bool = Field(default=True, description="Enable metrics collection")
    metrics_port: int = Field(default=9090, description="Metrics server port")
    log_file: Optional[Path] = Field(default=Path("./logs/app.log"), description="Log file path")
    
    @field_validator("upload_dir", "output_dir", mode="before")
    @classmethod
    def ensure_path(cls, v):
        """Convert string paths to Path objects."""
        if isinstance(v, str):
            return Path(v)
        return v
    
    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, v):
        """Parse CORS origins from string or list."""
        if isinstance(v, str):
            # Handle comma-separated string
            return [origin.strip() for origin in v.split(",")]
        elif isinstance(v, list):
            return v
        return v
    
    @field_validator("openai_api_key")
    @classmethod
    def validate_openai_key(cls, v):
        """Validate OpenAI API key format."""
        if v is None:
            return v  # Allow None for testing
        if v == "your_openai_api_key_here":
            raise ValueError("OpenAI API key must be provided")
        if not v.startswith(("sk-", "sk-proj-")):
            raise ValueError("Invalid OpenAI API key format")
        return v
    
    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, v):
        """Validate log level."""
        valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        if v.upper() not in valid_levels:
            raise ValueError(f"Log level must be one of: {valid_levels}")
        return v.upper()
    
    def create_directories(self) -> None:
        """Create necessary directories if they don't exist."""
        directories = [self.upload_dir, self.output_dir]
        
        if self.log_file:
            directories.append(self.log_file.parent)
        
        for directory in directories:
            directory.mkdir(parents=True, exist_ok=True)
    
    def get_openai_config(self) -> dict:
        """Get OpenAI configuration dictionary."""
        return {
            "api_key": self.openai_api_key,
            "model": self.openai_model,
            "base_url": self.openai_base_url,
        }


# Global settings instance (initialized lazily)
_settings: Optional[Settings] = None


def get_settings() -> Settings:
    """Get the global settings instance."""
    global _settings
    if _settings is None:
        _settings = Settings()
        _settings.create_directories()
    return _settings


def reload_settings() -> Settings:
    """Reload settings from environment variables."""
    global _settings
    _settings = Settings()
    _settings.create_directories()
    return _settings


# Initialize settings if OpenAI key is available
try:
    if os.getenv("OPENAI_API_KEY"):
        _settings = Settings()
        _settings.create_directories()
except Exception:
    # Settings will be initialized when first accessed
    pass
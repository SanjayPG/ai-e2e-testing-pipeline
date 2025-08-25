"""Tests for configuration management."""

import os
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest
from pydantic import ValidationError

from src.core.config import Settings, get_settings, reload_settings


class TestSettings:
    """Test cases for Settings class."""
    
    def test_default_settings(self):
        """Test default settings values."""
        with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test123"}):
            settings = Settings()
            
            assert settings.app_name == "E2E Testing Flow"
            assert settings.app_version == "0.1.0"
            assert settings.debug is False
            assert settings.log_level == "INFO"
            assert settings.host == "0.0.0.0"
            assert settings.port == 8000
            assert settings.openai_model == "gpt-4o-mini"
    
    def test_environment_override(self):
        """Test that environment variables override defaults."""
        env_vars = {
            "OPENAI_API_KEY": "sk-test123",
            "APP_NAME": "Custom App",
            "DEBUG": "true",
            "PORT": "9000",
            "LOG_LEVEL": "DEBUG"
        }
        
        with patch.dict(os.environ, env_vars):
            settings = Settings()
            
            assert settings.app_name == "Custom App"
            assert settings.debug is True
            assert settings.port == 9000
            assert settings.log_level == "DEBUG"
    
    def test_openai_key_validation(self):
        """Test OpenAI API key validation."""
        # Test missing key
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(ValidationError):
                Settings()
        
        # Test invalid key format
        with patch.dict(os.environ, {"OPENAI_API_KEY": "invalid-key"}):
            with pytest.raises(ValidationError):
                Settings()
        
        # Test valid key formats
        valid_keys = ["sk-test123", "sk-proj-test123"]
        for key in valid_keys:
            with patch.dict(os.environ, {"OPENAI_API_KEY": key}):
                settings = Settings()
                assert settings.openai_api_key == key
    
    def test_log_level_validation(self):
        """Test log level validation."""
        valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        
        for level in valid_levels:
            env_vars = {"OPENAI_API_KEY": "sk-test123", "LOG_LEVEL": level.lower()}
            with patch.dict(os.environ, env_vars):
                settings = Settings()
                assert settings.log_level == level.upper()
        
        # Test invalid log level
        env_vars = {"OPENAI_API_KEY": "sk-test123", "LOG_LEVEL": "INVALID"}
        with patch.dict(os.environ, env_vars):
            with pytest.raises(ValidationError):
                Settings()
    
    def test_path_conversion(self):
        """Test path string to Path object conversion."""
        env_vars = {
            "OPENAI_API_KEY": "sk-test123",
            "UPLOAD_DIR": "/tmp/uploads",
            "OUTPUT_DIR": "/tmp/outputs"
        }
        
        with patch.dict(os.environ, env_vars):
            settings = Settings()
            
            assert isinstance(settings.upload_dir, Path)
            assert isinstance(settings.output_dir, Path)
            # Use Path comparison instead of string comparison for cross-platform compatibility
            assert settings.upload_dir == Path("/tmp/uploads")
            assert settings.output_dir == Path("/tmp/outputs")
    
    def test_cors_origins_parsing(self):
        """Test CORS origins parsing from JSON string."""
        env_vars = {
            "OPENAI_API_KEY": "sk-test123",
            "CORS_ORIGINS": '["http://localhost:3000", "http://localhost:8080", "https://example.com"]'
        }
        
        with patch.dict(os.environ, env_vars):
            settings = Settings()
            
            expected = ["http://localhost:3000", "http://localhost:8080", "https://example.com"]
            assert settings.cors_origins == expected
    
    def test_create_directories(self):
        """Test directory creation."""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            upload_dir = temp_path / "uploads"
            output_dir = temp_path / "outputs"
            log_file = temp_path / "logs" / "app.log"
            
            env_vars = {
                "OPENAI_API_KEY": "sk-test123",
                "UPLOAD_DIR": str(upload_dir),
                "OUTPUT_DIR": str(output_dir),
                "LOG_FILE": str(log_file)
            }
            
            with patch.dict(os.environ, env_vars):
                settings = Settings()
                settings.create_directories()
                
                assert upload_dir.exists()
                assert output_dir.exists()
                assert log_file.parent.exists()
    
    def test_get_openai_config(self):
        """Test OpenAI configuration dictionary generation."""
        env_vars = {
            "OPENAI_API_KEY": "sk-test123",
            "OPENAI_MODEL": "gpt-4",
            "OPENAI_BASE_URL": "https://custom.openai.com/v1"
        }
        
        with patch.dict(os.environ, env_vars):
            settings = Settings()
            config = settings.get_openai_config()
            
            expected = {
                "api_key": "sk-test123",
                "model": "gpt-4",
                "base_url": "https://custom.openai.com/v1"
            }
            assert config == expected


class TestGlobalSettings:
    """Test cases for global settings functions."""
    
    def test_get_settings(self):
        """Test get_settings function."""
        with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test123"}):
            settings = get_settings()
            assert isinstance(settings, Settings)
            assert settings.openai_api_key == "sk-test123"
    
    def test_reload_settings(self):
        """Test reload_settings function."""
        with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test123", "DEBUG": "false"}):
            settings1 = get_settings()
            assert settings1.debug is False
        
        with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test123", "DEBUG": "true"}):
            settings2 = reload_settings()
            assert settings2.debug is True
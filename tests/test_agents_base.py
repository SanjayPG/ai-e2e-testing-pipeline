"""Tests for agent base infrastructure."""

import asyncio
import logging
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.agents.base import (
    AgentConfig,
    AgentError,
    AgentFactory,
    BaseAgent,
    get_agent_factory,
)
from src.agents.error_handling import (
    AgentRetryError,
    AgentTimeoutError,
    AgentValidationError,
    ErrorContext,
    handle_exceptions,
    retry_on_failure,
    timeout_after,
    validate_input,
)
from src.agents.logging_config import (
    get_agent_logger,
    log_agent_error,
    log_agent_operation,
    log_conversation_message,
    setup_agent_logging,
)
from src.core.models import ConversationMessage, LLMConfig


class TestAgent(BaseAgent):
    """Test implementation of BaseAgent for testing."""
    
    async def process_response(self, response: str, context=None) -> str:
        """Simple test implementation."""
        return f"Processed: {response}"


class TestBaseAgent:
    """Test cases for BaseAgent class."""
    
    @pytest.fixture
    def llm_config(self):
        """Create test LLM configuration."""
        return LLMConfig(
            model="gpt-4o-mini",
            api_key="sk-test123",
            temperature=0.7,
            max_tokens=1000,
            timeout=30
        )
    
    @pytest.fixture
    def test_agent(self, llm_config):
        """Create test agent instance."""
        return TestAgent(
            name="TestAgent",
            system_message="You are a test agent.",
            llm_config=llm_config,
            description="Test agent for unit tests"
        )
    
    def test_agent_initialization(self, test_agent, llm_config):
        """Test agent initialization."""
        assert test_agent.name == "TestAgent"
        assert test_agent.system_message == "You are a test agent."
        assert test_agent.description == "Test agent for unit tests"
        assert test_agent.llm_config == llm_config
        assert len(test_agent.conversation_history) == 0
        assert test_agent.logger.name == "agents.testagent"
    
    def test_agent_initialization_with_defaults(self):
        """Test agent initialization with default values."""
        with patch('src.agents.base.get_settings') as mock_settings:
            mock_settings.return_value.openai_model = "gpt-4"
            mock_settings.return_value.openai_api_key = "sk-default"
            mock_settings.return_value.openai_base_url = "https://api.openai.com/v1"
            
            agent = TestAgent(
                name="DefaultAgent",
                system_message="Default system message"
            )
            
            assert agent.name == "DefaultAgent"
            assert agent.llm_config.model == "gpt-4"
            assert agent.llm_config.api_key == "sk-default"
    
    @pytest.mark.asyncio
    async def test_process_message(self, test_agent):
        """Test message processing."""
        # Mock the OpenAI client response
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "Test response from LLM"
        
        # Create an async mock
        async_mock = AsyncMock(return_value=mock_response)
        
        with patch.object(test_agent.openai_client.chat.completions, 'create', async_mock):
            result = await test_agent.process_message("Test message")
            
            assert result == "Processed: Test response from LLM"
            assert len(test_agent.conversation_history) == 2  # User + Assistant
            
            # Check conversation history
            user_msg = test_agent.conversation_history[0]
            assert user_msg.role == "user"
            assert user_msg.content == "Test message"
            
            assistant_msg = test_agent.conversation_history[1]
            assert assistant_msg.role == "assistant"
            assert assistant_msg.content == "Test response from LLM"
    
    @pytest.mark.asyncio
    async def test_process_message_error(self, test_agent):
        """Test error handling in message processing."""
        with patch.object(test_agent.openai_client.chat.completions, 'create', side_effect=Exception("Test error")):
            with pytest.raises(AgentError):
                await test_agent.process_message("Test message")
    
    def test_conversation_history_management(self, test_agent):
        """Test conversation history management."""
        # Add some messages
        msg1 = ConversationMessage(role="user", content="Message 1", name="user")
        msg2 = ConversationMessage(role="assistant", content="Response 1", name="TestAgent")
        
        test_agent.conversation_history.extend([msg1, msg2])
        
        # Test get history
        history = test_agent.get_conversation_history()
        assert len(history) == 2
        assert history[0].content == "Message 1"
        assert history[1].content == "Response 1"
        
        # Test clear history
        test_agent.clear_conversation_history()
        assert len(test_agent.conversation_history) == 0
    
    def test_get_agent_info(self, test_agent):
        """Test getting agent information."""
        info = test_agent.get_agent_info()
        
        assert info["name"] == "TestAgent"
        assert info["description"] == "Test agent for unit tests"
        assert info["model"] == "gpt-4o-mini"
        assert info["conversation_length"] == 0
        assert info["system_message"] == "You are a test agent."
    
    @pytest.mark.asyncio
    async def test_validate_input(self, test_agent):
        """Test input validation."""
        # Valid inputs
        assert await test_agent.validate_input("Valid input") is True
        assert await test_agent.validate_input({"key": "value"}) is True
        
        # Invalid inputs
        assert await test_agent.validate_input("") is False
        assert await test_agent.validate_input("   ") is False
        assert await test_agent.validate_input(None) is False
    
    @pytest.mark.asyncio
    async def test_handle_error(self, test_agent):
        """Test error handling."""
        error = ValueError("Test error")
        result = await test_agent.handle_error(error)
        
        assert "I encountered an error" in result
        assert "Test error" in result
        
        # Check error was added to conversation history
        assert len(test_agent.conversation_history) == 1
        error_msg = test_agent.conversation_history[0]
        assert error_msg.role == "system"
        assert "Error occurred" in error_msg.content


class TestAgentConfig:
    """Test cases for AgentConfig class."""
    
    def test_agent_config_creation(self):
        """Test agent configuration creation."""
        llm_config = LLMConfig(model="gpt-4", api_key="sk-test")
        
        config = AgentConfig(
            name="TestAgent",
            system_message="Test system message",
            llm_config=llm_config,
            description="Test description",
            max_retries=5,
            retry_delay=2.0,
            enable_logging=False
        )
        
        assert config.name == "TestAgent"
        assert config.system_message == "Test system message"
        assert config.llm_config == llm_config
        assert config.description == "Test description"
        assert config.max_retries == 5
        assert config.retry_delay == 2.0
        assert config.enable_logging is False
    
    def test_agent_config_defaults(self):
        """Test agent configuration with default values."""
        config = AgentConfig(
            name="TestAgent",
            system_message="Test system message"
        )
        
        assert config.max_retries == 3
        assert config.retry_delay == 1.0
        assert config.enable_logging is True
        assert config.description is None
    
    def test_config_to_dict(self):
        """Test configuration serialization to dictionary."""
        llm_config = LLMConfig(model="gpt-4", api_key="sk-test")
        config = AgentConfig(
            name="TestAgent",
            system_message="Test message",
            llm_config=llm_config
        )
        
        config_dict = config.to_dict()
        
        assert config_dict["name"] == "TestAgent"
        assert config_dict["system_message"] == "Test message"
        assert config_dict["llm_config"]["model"] == "gpt-4"
        assert config_dict["max_retries"] == 3
    
    def test_config_from_dict(self):
        """Test configuration deserialization from dictionary."""
        config_dict = {
            "name": "TestAgent",
            "system_message": "Test message",
            "llm_config": {
                "model": "gpt-4",
                "api_key": "sk-test",
                "base_url": "https://api.openai.com/v1",
                "temperature": 0.7,
                "max_tokens": 2000,
                "timeout": 60
            },
            "max_retries": 5,
            "retry_delay": 2.0,
            "enable_logging": False
        }
        
        config = AgentConfig.from_dict(config_dict)
        
        assert config.name == "TestAgent"
        assert config.system_message == "Test message"
        assert config.llm_config.model == "gpt-4"
        assert config.max_retries == 5
        assert config.retry_delay == 2.0
        assert config.enable_logging is False


class TestAgentFactory:
    """Test cases for AgentFactory class."""
    
    @pytest.fixture
    def factory(self):
        """Create test agent factory."""
        return AgentFactory()
    
    @pytest.fixture
    def agent_config(self):
        """Create test agent configuration."""
        return AgentConfig(
            name="TestAgent",
            system_message="Test system message",
            llm_config=LLMConfig(model="gpt-4o-mini", api_key="sk-test")
        )
    
    def test_register_agent_type(self, factory):
        """Test registering agent types."""
        factory.register_agent_type("test", TestAgent)
        
        assert "test" in factory.list_agent_types()
        assert factory._agent_registry["test"] == TestAgent
    
    def test_register_invalid_agent_type(self, factory):
        """Test registering invalid agent type."""
        class InvalidAgent:
            pass
        
        with pytest.raises(ValueError):
            factory.register_agent_type("invalid", InvalidAgent)
    
    def test_create_agent(self, factory, agent_config):
        """Test creating an agent."""
        factory.register_agent_type("test", TestAgent)
        
        agent = factory.create_agent("test", agent_config)
        
        assert isinstance(agent, TestAgent)
        assert agent.name == "TestAgent"
        assert "TestAgent" in factory.list_created_agents()
    
    def test_create_unknown_agent_type(self, factory, agent_config):
        """Test creating unknown agent type."""
        with pytest.raises(ValueError):
            factory.create_agent("unknown", agent_config)
    
    def test_get_agent(self, factory, agent_config):
        """Test getting created agent."""
        factory.register_agent_type("test", TestAgent)
        created_agent = factory.create_agent("test", agent_config)
        
        retrieved_agent = factory.get_agent("TestAgent")
        assert retrieved_agent is created_agent
        
        # Test getting non-existent agent
        assert factory.get_agent("NonExistent") is None
    
    def test_remove_agent(self, factory, agent_config):
        """Test removing an agent."""
        factory.register_agent_type("test", TestAgent)
        factory.create_agent("test", agent_config)
        
        assert factory.remove_agent("TestAgent") is True
        assert "TestAgent" not in factory.list_created_agents()
        
        # Test removing non-existent agent
        assert factory.remove_agent("NonExistent") is False
    
    def test_clear_all_agents(self, factory, agent_config):
        """Test clearing all agents."""
        factory.register_agent_type("test", TestAgent)
        factory.create_agent("test", agent_config)
        
        assert len(factory.list_created_agents()) == 1
        
        factory.clear_all_agents()
        assert len(factory.list_created_agents()) == 0
    
    def test_global_factory(self):
        """Test global factory instance."""
        factory1 = get_agent_factory()
        factory2 = get_agent_factory()
        
        assert factory1 is factory2  # Should be the same instance


class TestLoggingConfig:
    """Test cases for logging configuration."""
    
    def test_setup_agent_logging(self):
        """Test setting up agent logging."""
        with tempfile.TemporaryDirectory() as temp_dir:
            log_file = Path(temp_dir) / "test.log"
            
            # Mock the settings to avoid OpenAI API key requirement
            with patch('src.agents.logging_config.get_settings') as mock_settings:
                mock_settings.return_value.log_level = "INFO"
                mock_settings.return_value.log_file = None
                
                setup_agent_logging(
                    log_level="DEBUG",
                    log_file=log_file,
                    enable_console=True
                )
                
                logger = logging.getLogger('agents')
                assert logger.level == logging.DEBUG
                assert len(logger.handlers) >= 1  # At least console handler
                
                # Test that log file is created
                logger.info("Test message")
                assert log_file.exists()
                
                # Clean up handlers to avoid file lock issues
                for handler in logger.handlers[:]:
                    handler.close()
                    logger.removeHandler(handler)
    
    def test_get_agent_logger(self):
        """Test getting agent logger."""
        logger = get_agent_logger("TestAgent")
        assert logger.name == "agents.testagent"
    
    def test_log_agent_operation(self):
        """Test logging agent operations."""
        with patch('src.agents.logging_config.get_agent_logger') as mock_logger:
            mock_log = MagicMock()
            mock_logger.return_value = mock_log
            
            log_agent_operation("TestAgent", "test_operation", "test details")
            
            mock_log.log.assert_called_once()
            args = mock_log.log.call_args[0]
            assert args[0] == logging.INFO
            assert "test_operation" in args[1]
            assert "test details" in args[1]
    
    def test_log_agent_error(self):
        """Test logging agent errors."""
        with patch('src.agents.logging_config.get_agent_logger') as mock_logger:
            mock_log = MagicMock()
            mock_logger.return_value = mock_log
            
            error = ValueError("Test error")
            log_agent_error("TestAgent", error, "test context")
            
            mock_log.error.assert_called_once()
            args = mock_log.error.call_args[0]
            assert "test context" in args[0]
            assert "Test error" in args[0]
    
    def test_log_conversation_message(self):
        """Test logging conversation messages."""
        with patch('src.agents.logging_config.get_agent_logger') as mock_logger:
            mock_log = MagicMock()
            mock_logger.return_value = mock_log
            
            long_content = "x" * 300
            log_conversation_message("TestAgent", "user", long_content, truncate_length=100)
            
            mock_log.debug.assert_called_once()
            args = mock_log.debug.call_args[0]
            assert len(args[0]) < 300  # Should be truncated
            assert "..." in args[0]


class TestErrorHandling:
    """Test cases for error handling utilities."""
    
    @pytest.mark.asyncio
    async def test_retry_on_failure_success(self):
        """Test retry decorator with successful operation."""
        call_count = 0
        
        @retry_on_failure(max_retries=3, delay=0.1)
        async def test_func():
            nonlocal call_count
            call_count += 1
            return "success"
        
        result = await test_func()
        assert result == "success"
        assert call_count == 1
    
    @pytest.mark.asyncio
    async def test_retry_on_failure_with_retries(self):
        """Test retry decorator with failures then success."""
        call_count = 0
        
        @retry_on_failure(max_retries=3, delay=0.01)
        async def test_func():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ValueError("Temporary error")
            return "success"
        
        result = await test_func()
        assert result == "success"
        assert call_count == 3
    
    @pytest.mark.asyncio
    async def test_retry_on_failure_exhausted(self):
        """Test retry decorator with all retries exhausted."""
        @retry_on_failure(max_retries=2, delay=0.01)
        async def test_func():
            raise ValueError("Persistent error")
        
        with pytest.raises(AgentRetryError):
            await test_func()
    
    @pytest.mark.asyncio
    async def test_timeout_after(self):
        """Test timeout decorator."""
        @timeout_after(0.1)
        async def slow_func():
            await asyncio.sleep(0.2)
            return "completed"
        
        with pytest.raises(AgentTimeoutError):
            await slow_func()
    
    @pytest.mark.asyncio
    async def test_validate_input_decorator(self):
        """Test input validation decorator."""
        @validate_input(lambda x: x > 0, "Input must be positive")
        async def test_func(value):
            return value * 2
        
        # Valid input
        result = await test_func(5)
        assert result == 10
        
        # Invalid input
        with pytest.raises(AgentValidationError):
            await test_func(-1)
    
    @pytest.mark.asyncio
    async def test_handle_exceptions_decorator(self):
        """Test exception handling decorator."""
        def handle_value_error(e):
            return f"Handled: {str(e)}"
        
        def handle_default(e):
            return f"Default: {str(e)}"
        
        @handle_exceptions(
            {ValueError: handle_value_error},
            default_handler=handle_default
        )
        async def test_func(error_type):
            if error_type == "value":
                raise ValueError("Value error")
            elif error_type == "type":
                raise TypeError("Type error")
            else:
                return "success"
        
        # Handled exception
        result = await test_func("value")
        assert result == "Handled: Value error"
        
        # Default handler
        result = await test_func("type")
        assert result == "Default: Type error"
        
        # No exception
        result = await test_func("none")
        assert result == "success"
    
    def test_error_context_manager(self):
        """Test error context manager."""
        # Test with no error
        with ErrorContext("TestAgent", "test_operation") as ctx:
            pass
        
        assert not ctx.has_error()
        assert ctx.get_error() is None
        
        # Test with error (not suppressed)
        with pytest.raises(ValueError):
            with ErrorContext("TestAgent", "test_operation") as ctx:
                raise ValueError("Test error")
        
        assert ctx.has_error()
        assert isinstance(ctx.get_error(), ValueError)
        
        # Test with error (suppressed)
        with ErrorContext("TestAgent", "test_operation", suppress_exceptions=True) as ctx:
            raise ValueError("Test error")
        
        assert ctx.has_error()
        assert isinstance(ctx.get_error(), ValueError)
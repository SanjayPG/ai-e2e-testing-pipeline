"""Base agent infrastructure for AutoGen agents."""

import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Union

from openai import AsyncOpenAI

from ..core.config import get_settings
from ..core.models import ConversationMessage, LLMConfig


class BaseAgent(ABC):
    """Base class for all AutoGen agents in the E2E testing pipeline."""
    
    def __init__(
        self,
        name: str,
        system_message: str,
        llm_config: Optional[LLMConfig] = None,
        description: Optional[str] = None
    ):
        """Initialize the base agent.
        
        Args:
            name: Agent name
            system_message: System message defining agent behavior
            llm_config: LLM configuration (uses default if None)
            description: Agent description
        """
        self.name = name
        self.system_message = system_message
        self.description = description or f"{name} agent for E2E testing pipeline"
        
        # Set up logging
        self.logger = logging.getLogger(f"agents.{name.lower()}")
        
        # Configure LLM
        if llm_config is None:
            settings = get_settings()
            llm_config = LLMConfig(
                model=settings.openai_model,
                api_key=settings.openai_api_key,
                base_url=settings.openai_base_url
            )
        
        self.llm_config = llm_config
        
        # Create OpenAI client (only if API key is available)
        if self.llm_config.api_key:
            self.openai_client = AsyncOpenAI(
                api_key=self.llm_config.api_key,
                base_url=self.llm_config.base_url,
                timeout=self.llm_config.timeout
            )
        else:
            self.openai_client = None
            self.logger.warning(f"No OpenAI API key provided for {self.name} agent - running in mock mode")
        
        # Conversation history
        self.conversation_history: List[ConversationMessage] = []
        
        self.logger.info(f"Initialized {self.name} agent with model {self.llm_config.model}")
    
    async def process_message(
        self, 
        message: str, 
        context: Optional[Dict[str, Any]] = None
    ) -> str:
        """Process a message and return the agent's response.
        
        Args:
            message: Input message to process
            context: Optional context information
            
        Returns:
            Agent's response as string
        """
        try:
            self.logger.debug(f"Processing message: {message[:100]}...")
            
            # Add user message to history
            user_msg = ConversationMessage(
                role="user",
                content=message,
                name="user"
            )
            self.conversation_history.append(user_msg)
            
            # Prepare messages for OpenAI API
            messages = [
                {"role": "system", "content": self.system_message},
                {"role": "user", "content": message}
            ]
            
            # Get response from OpenAI (or mock response if no client)
            if self.openai_client:
                response = await self.openai_client.chat.completions.create(
                    model=self.llm_config.model,
                    messages=messages,
                    temperature=self.llm_config.temperature,
                    max_tokens=self.llm_config.max_tokens
                )
                response_content = response.choices[0].message.content
            else:
                # Mock response when no API key is available
                response_content = f"Mock response from {self.name} agent for: {message[:50]}..."
            
            # Add assistant response to history
            assistant_msg = ConversationMessage(
                role="assistant",
                content=response_content,
                name=self.name
            )
            self.conversation_history.append(assistant_msg)
            
            self.logger.debug(f"Generated response: {response_content[:100]}...")
            
            # Process the response through agent-specific logic
            processed_response = await self.process_response(response_content, context)
            
            return processed_response
            
        except Exception as e:
            error_msg = f"Error processing message in {self.name}: {str(e)}"
            self.logger.error(error_msg)
            raise AgentError(error_msg) from e
    
    @abstractmethod
    async def process_response(
        self, 
        response: str, 
        context: Optional[Dict[str, Any]] = None
    ) -> str:
        """Process the raw LLM response into the final output.
        
        This method should be implemented by each specific agent to handle
        their unique response processing logic.
        
        Args:
            response: Raw response from the LLM
            context: Optional context information
            
        Returns:
            Processed response
        """
        pass
    
    def get_conversation_history(self) -> List[ConversationMessage]:
        """Get the conversation history for this agent."""
        return self.conversation_history.copy()
    
    def clear_conversation_history(self) -> None:
        """Clear the conversation history."""
        self.conversation_history.clear()
        self.logger.info(f"Cleared conversation history for {self.name}")
    
    def get_agent_info(self) -> Dict[str, Any]:
        """Get information about this agent."""
        return {
            "name": self.name,
            "description": self.description,
            "model": self.llm_config.model,
            "conversation_length": len(self.conversation_history),
            "system_message": self.system_message
        }
    
    def update_system_message(self, new_system_message: str) -> None:
        """Update the agent's system message."""
        self.system_message = new_system_message
        # Note: AutoGen agents don't support runtime system message updates
        # This would require recreating the agent
        self.logger.info(f"System message updated for {self.name}")
    
    async def validate_input(self, input_data: Any) -> bool:
        """Validate input data before processing.
        
        Args:
            input_data: Data to validate
            
        Returns:
            True if valid, False otherwise
        """
        if not input_data:
            return False
        
        if isinstance(input_data, str) and not input_data.strip():
            return False
        
        return True
    
    async def handle_error(self, error: Exception, context: Optional[Dict[str, Any]] = None) -> str:
        """Handle errors that occur during processing.
        
        Args:
            error: The exception that occurred
            context: Optional context information
            
        Returns:
            Error response message
        """
        error_msg = f"Error in {self.name}: {str(error)}"
        self.logger.error(error_msg)
        
        # Add error to conversation history
        error_conv_msg = ConversationMessage(
            role="system",
            content=f"Error occurred: {error_msg}",
            name=self.name
        )
        self.conversation_history.append(error_conv_msg)
        
        return f"I encountered an error while processing your request: {str(error)}"


class AgentError(Exception):
    """Custom exception for agent-related errors."""
    pass


class AgentConfig:
    """Configuration class for managing agent settings."""
    
    def __init__(
        self,
        name: str,
        system_message: str,
        llm_config: Optional[LLMConfig] = None,
        description: Optional[str] = None,
        max_retries: int = 3,
        retry_delay: float = 1.0,
        enable_logging: bool = True
    ):
        """Initialize agent configuration.
        
        Args:
            name: Agent name
            system_message: System message for the agent
            llm_config: LLM configuration
            description: Agent description
            max_retries: Maximum number of retries for failed operations
            retry_delay: Delay between retries in seconds
            enable_logging: Whether to enable detailed logging
        """
        self.name = name
        self.system_message = system_message
        self.llm_config = llm_config
        self.description = description
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.enable_logging = enable_logging
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert configuration to dictionary."""
        return {
            "name": self.name,
            "system_message": self.system_message,
            "llm_config": self.llm_config.model_dump() if self.llm_config else None,
            "description": self.description,
            "max_retries": self.max_retries,
            "retry_delay": self.retry_delay,
            "enable_logging": self.enable_logging
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AgentConfig":
        """Create configuration from dictionary."""
        llm_config = None
        if data.get("llm_config"):
            llm_config = LLMConfig.model_validate(data["llm_config"])
        
        return cls(
            name=data["name"],
            system_message=data["system_message"],
            llm_config=llm_config,
            description=data.get("description"),
            max_retries=data.get("max_retries", 3),
            retry_delay=data.get("retry_delay", 1.0),
            enable_logging=data.get("enable_logging", True)
        )


class AgentFactory:
    """Factory class for creating and managing agents."""
    
    def __init__(self):
        """Initialize the agent factory."""
        self.logger = logging.getLogger("agents.factory")
        self._agent_registry: Dict[str, type] = {}
        self._created_agents: Dict[str, BaseAgent] = {}
    
    def register_agent_type(self, agent_name: str, agent_class: type) -> None:
        """Register an agent type with the factory.
        
        Args:
            agent_name: Name of the agent type
            agent_class: Agent class to register
        """
        if not issubclass(agent_class, BaseAgent):
            raise ValueError(f"Agent class must inherit from BaseAgent")
        
        self._agent_registry[agent_name] = agent_class
        self.logger.info(f"Registered agent type: {agent_name}")
    
    def create_agent(
        self, 
        agent_type: str, 
        config: AgentConfig
    ) -> BaseAgent:
        """Create an agent instance.
        
        Args:
            agent_type: Type of agent to create
            config: Agent configuration
            
        Returns:
            Created agent instance
        """
        if agent_type not in self._agent_registry:
            raise ValueError(f"Unknown agent type: {agent_type}")
        
        agent_class = self._agent_registry[agent_type]
        
        try:
            agent = agent_class(
                name=config.name,
                system_message=config.system_message,
                llm_config=config.llm_config,
                description=config.description
            )
            
            # Store the created agent
            self._created_agents[config.name] = agent
            
            self.logger.info(f"Created agent: {config.name} of type {agent_type}")
            return agent
            
        except Exception as e:
            error_msg = f"Failed to create agent {config.name}: {str(e)}"
            self.logger.error(error_msg)
            raise AgentError(error_msg) from e
    
    def get_agent(self, agent_name: str) -> Optional[BaseAgent]:
        """Get a previously created agent by name.
        
        Args:
            agent_name: Name of the agent
            
        Returns:
            Agent instance or None if not found
        """
        return self._created_agents.get(agent_name)
    
    def list_agent_types(self) -> List[str]:
        """List all registered agent types."""
        return list(self._agent_registry.keys())
    
    def list_created_agents(self) -> List[str]:
        """List all created agent names."""
        return list(self._created_agents.keys())
    
    def remove_agent(self, agent_name: str) -> bool:
        """Remove a created agent.
        
        Args:
            agent_name: Name of the agent to remove
            
        Returns:
            True if removed, False if not found
        """
        if agent_name in self._created_agents:
            del self._created_agents[agent_name]
            self.logger.info(f"Removed agent: {agent_name}")
            return True
        return False
    
    def clear_all_agents(self) -> None:
        """Clear all created agents."""
        count = len(self._created_agents)
        self._created_agents.clear()
        self.logger.info(f"Cleared {count} agents")


# Global agent factory instance
agent_factory = AgentFactory()


def get_agent_factory() -> AgentFactory:
    """Get the global agent factory instance."""
    return agent_factory
"""Tests for AutoGen Group Chat Manager."""

import pytest
import asyncio
from datetime import datetime
from unittest.mock import Mock, AsyncMock, patch

from src.services.group_chat_manager import E2EGroupChatManager, PipelineResult
from src.core.models import (
    ExecutionMode, PipelineStage, TestCase, CucumberFile, 
    JavaScriptFile, TestExecutionResult, AnalysisResult, ReviewDecision
)


class TestE2EGroupChatManager:
    """Test cases for E2EGroupChatManager."""
    
    @pytest.fixture
    def llm_config(self):
        """Create LLM configuration for testing."""
        return {
            "model": "gpt-4",
            "temperature": 0.7,
            "max_tokens": 1000,
            "timeout": 30
        }
    
    @pytest.fixture
    def manager(self, llm_config):
        """Create a Group Chat Manager instance for testing."""
        return E2EGroupChatManager(llm_config=llm_config)
    
    @pytest.fixture
    def sample_requirements(self):
        """Create sample requirements for testing."""
        return """
        User Authentication System Requirements:
        1. Users should be able to log in with valid credentials
        2. Users should not be able to log in with invalid credentials
        3. Users should be able to reset their password
        4. Users should be able to log out
        """
    
    @pytest.fixture
    def sample_analysis_result(self):
        """Create sample analysis result for testing."""
        return AnalysisResult(
            requirements_count=4,
            complexity_score=0.6,
            estimated_test_cases=12,
            requirements=[
                "Users should be able to log in with valid credentials",
                "Users should not be able to log in with invalid credentials",
                "Users should be able to reset their password",
                "Users should be able to log out"
            ],
            gaps=[],
            suggestions=["Add two-factor authentication tests"]
        )
    
    @pytest.fixture
    def sample_test_cases(self):
        """Create sample test cases for testing."""
        return [
            TestCase(
                title="Login with valid credentials",
                description="Test successful login",
                test_type="positive",
                priority="high",
                steps=[
                    {"action": "navigate", "target": "/login"},
                    {"action": "fill", "target": "username", "value": "testuser"},
                    {"action": "fill", "target": "password", "value": "password123"},
                    {"action": "click", "target": "login-button"}
                ],
                expected_result="User is logged in successfully"
            ),
            TestCase(
                title="Login with invalid credentials",
                description="Test failed login",
                test_type="negative",
                priority="medium",
                steps=[
                    {"action": "navigate", "target": "/login"},
                    {"action": "fill", "target": "username", "value": "invalid"},
                    {"action": "fill", "target": "password", "value": "wrong"},
                    {"action": "click", "target": "login-button"}
                ],
                expected_result="Error message is displayed"
            )
        ]
    
    def test_initialization(self, manager):
        """Test manager initialization."""
        assert manager.llm_config is not None
        assert manager.max_round == 50
        assert manager.admin_name == "Admin"
        assert manager.speaker_selection_method == "auto"
        assert len(manager.agents) > 0
        assert "requirements_analyst" in manager.agents
        assert "test_case_generator" in manager.agents
        assert "test_case_reviewer" in manager.agents
        assert "cucumber_specialist" in manager.agents
        assert "javascript_developer" in manager.agents
        assert "test_executor" in manager.agents
        assert "human_proxy" in manager.agents
    
    def test_custom_initialization(self):
        """Test manager initialization with custom parameters."""
        custom_config = {
            "model": "gpt-3.5-turbo",
            "temperature": 0.5,
            "max_tokens": 500
        }
        
        manager = E2EGroupChatManager(
            llm_config=custom_config,
            max_round=30,
            admin_name="CustomAdmin",
            speaker_selection_method="round_robin"
        )
        
        assert manager.llm_config == custom_config
        assert manager.max_round == 30
        assert manager.admin_name == "CustomAdmin"
        assert manager.speaker_selection_method == "round_robin"
    
    def test_default_llm_config(self, manager):
        """Test default LLM configuration."""
        default_config = manager._get_default_llm_config()
        
        assert default_config["model"] == "gpt-4"
        assert default_config["temperature"] == 0.7
        assert default_config["max_tokens"] == 2000
        assert default_config["timeout"] == 60
    
    @patch('src.services.group_chat_manager.AUTOGEN_AVAILABLE', True)
    def test_create_group_chat_automatic_mode(self, manager):
        """Test group chat creation for automatic mode."""
        manager._create_group_chat(ExecutionMode.AUTOMATIC)
        
        assert manager.group_chat is not None
        assert manager.group_chat_manager is not None
        # Human proxy should be excluded in automatic mode
        agent_names = [agent.name for agent in manager.group_chat.agents]
        assert "HumanProxy" not in agent_names
    
    @patch('src.services.group_chat_manager.AUTOGEN_AVAILABLE', True)
    def test_create_group_chat_human_in_loop_mode(self, manager):
        """Test group chat creation for human-in-the-loop mode."""
        manager._create_group_chat(ExecutionMode.HUMAN_IN_LOOP)
        
        assert manager.group_chat is not None
        assert manager.group_chat_manager is not None
        # Human proxy should be included in human-in-the-loop mode
        agent_names = [agent.name for agent in manager.group_chat.agents]
        assert "HumanProxy" in agent_names
    
    @patch('src.services.group_chat_manager.AUTOGEN_AVAILABLE', False)
    def test_create_group_chat_autogen_not_available(self, manager):
        """Test group chat creation when AutoGen is not available."""
        with pytest.raises(RuntimeError, match="AutoGen is not available"):
            manager._create_group_chat(ExecutionMode.AUTOMATIC)
    
    @pytest.mark.asyncio
    async def test_execute_requirements_analysis(self, manager, sample_requirements, sample_analysis_result):
        """Test requirements analysis execution."""
        # Mock the requirements analyst
        manager.agents["requirements_analyst"].analyze_requirements = AsyncMock(
            return_value=sample_analysis_result
        )
        
        result = await manager._execute_requirements_analysis(sample_requirements)
        
        assert result == sample_analysis_result
        assert manager.pipeline_state["current_stage"] == PipelineStage.TEST_CASES
        assert manager.pipeline_state["artifacts"]["analysis_result"] == sample_analysis_result
    
    @pytest.mark.asyncio
    async def test_execute_test_case_generation(self, manager, sample_analysis_result, sample_test_cases):
        """Test test case generation execution."""
        # Mock the test case generator
        manager.agents["test_case_generator"].generate_test_cases = AsyncMock(
            return_value=sample_test_cases
        )
        
        result = await manager._execute_test_case_generation(sample_analysis_result)
        
        assert result == sample_test_cases
        assert manager.pipeline_state["current_stage"] == PipelineStage.CUCUMBER_FILES
        assert manager.pipeline_state["artifacts"]["test_cases"] == sample_test_cases
    
    @pytest.mark.asyncio
    async def test_execute_cucumber_generation(self, manager, sample_test_cases):
        """Test Cucumber file generation execution."""
        sample_cucumber_files = [
            CucumberFile(
                feature_name="User Authentication",
                gherkin_content="Feature: User Authentication...",
                scenarios=[{"name": "Login test", "steps": ["Given...", "When...", "Then..."]}]
            )
        ]
        
        # Mock the cucumber specialist
        manager.agents["cucumber_specialist"].convert_to_cucumber = AsyncMock(
            return_value=sample_cucumber_files
        )
        
        result = await manager._execute_cucumber_generation(sample_test_cases)
        
        assert result == sample_cucumber_files
        assert manager.pipeline_state["current_stage"] == PipelineStage.JAVASCRIPT_FILES
        assert manager.pipeline_state["artifacts"]["cucumber_files"] == sample_cucumber_files
    
    @pytest.mark.asyncio
    async def test_execute_javascript_generation(self, manager):
        """Test JavaScript file generation execution."""
        sample_cucumber_files = [
            CucumberFile(
                feature_name="User Authentication",
                gherkin_content="Feature: User Authentication...",
                scenarios=[{"name": "Login test", "steps": ["Given...", "When...", "Then..."]}]
            )
        ]
        
        sample_js_files = [
            JavaScriptFile(
                filename="login.spec.js",
                code="const { test, expect } = require('@playwright/test');",
                page_objects=[],
                helpers=[],
                explanation="Login test implementation"
            )
        ]
        
        # Mock the JavaScript developer
        manager.agents["javascript_developer"].generate_javascript = AsyncMock(
            return_value=sample_js_files
        )
        
        result = await manager._execute_javascript_generation(sample_cucumber_files)
        
        assert result == sample_js_files
        assert manager.pipeline_state["current_stage"] == PipelineStage.EXECUTION
        assert manager.pipeline_state["artifacts"]["javascript_files"] == sample_js_files
    
    @pytest.mark.asyncio
    async def test_execute_tests(self, manager):
        """Test test execution."""
        sample_js_files = [
            JavaScriptFile(
                filename="login.spec.js",
                code="const { test, expect } = require('@playwright/test');",
                page_objects=[],
                helpers=[],
                explanation="Login test implementation"
            )
        ]
        
        sample_execution_result = TestExecutionResult(
            success=True,
            total_tests=2,
            passed_tests=2,
            failed_tests=0,
            skipped_tests=0,
            execution_time=15.5,
            test_results=[
                {"name": "test1", "status": "passed", "duration": 8.2},
                {"name": "test2", "status": "passed", "duration": 7.3}
            ],
            failed_test_details=[],
            execution_mode=ExecutionMode.DIRECT,
            executed_at=datetime.now()
        )
        
        # Mock the test executor
        manager.agents["test_executor"].execute_tests = AsyncMock(
            return_value=sample_execution_result
        )
        
        result = await manager._execute_tests(sample_js_files)
        
        assert result == sample_execution_result
        assert manager.pipeline_state["artifacts"]["execution_result"] == sample_execution_result
    
    @pytest.mark.asyncio
    async def test_execute_pipeline_automatic_mode(self, manager, sample_requirements):
        """Test complete pipeline execution in automatic mode."""
        # Mock all agent methods
        sample_analysis = AnalysisResult(
            requirements_count=1,
            complexity_score=0.5,
            estimated_test_cases=2,
            requirements=[sample_requirements],
            gaps=[],
            suggestions=[]
        )
        
        sample_test_cases = [
            TestCase(
                title="Test case 1",
                description="Description",
                test_type="positive",
                priority="high",
                steps=[],
                expected_result="Success"
            )
        ]
        
        sample_cucumber_files = [
            CucumberFile(
                feature_name="Test Feature",
                gherkin_content="Feature: Test...",
                scenarios=[]
            )
        ]
        
        sample_js_files = [
            JavaScriptFile(
                filename="test.spec.js",
                code="test code",
                page_objects=[],
                helpers=[],
                explanation="Test"
            )
        ]
        
        sample_execution_result = TestExecutionResult(
            success=True,
            total_tests=1,
            passed_tests=1,
            failed_tests=0,
            skipped_tests=0,
            execution_time=10.0,
            test_results=[],
            failed_test_details=[],
            execution_mode=ExecutionMode.DIRECT,
            executed_at=datetime.now()
        )
        
        # Mock all agent methods
        manager.agents["requirements_analyst"].analyze_requirements = AsyncMock(return_value=sample_analysis)
        manager.agents["test_case_generator"].generate_test_cases = AsyncMock(return_value=sample_test_cases)
        manager.agents["cucumber_specialist"].convert_to_cucumber = AsyncMock(return_value=sample_cucumber_files)
        manager.agents["javascript_developer"].generate_javascript = AsyncMock(return_value=sample_js_files)
        manager.agents["test_executor"].execute_tests = AsyncMock(return_value=sample_execution_result)
        
        # Mock group chat creation
        with patch.object(manager, '_create_group_chat'):
            result = await manager.execute_pipeline(sample_requirements, ExecutionMode.AUTOMATIC)
        
        assert isinstance(result, PipelineResult)
        assert result.success is True
        assert len(result.stages) == 6  # All pipeline stages
        assert len(result.artifacts) == 6  # All artifacts
        assert result.execution_time > 0
    
    @pytest.mark.asyncio
    async def test_execute_pipeline_with_error(self, manager, sample_requirements):
        """Test pipeline execution with error handling."""
        # Mock an agent to raise an exception
        manager.agents["requirements_analyst"].analyze_requirements = AsyncMock(
            side_effect=Exception("Test error")
        )
        
        # Mock group chat creation
        with patch.object(manager, '_create_group_chat'):
            result = await manager.execute_pipeline(sample_requirements, ExecutionMode.AUTOMATIC)
        
        assert isinstance(result, PipelineResult)
        assert result.success is False
        assert result.execution_time > 0
    
    def test_add_human_to_loop(self, manager):
        """Test adding human proxy to the loop."""
        # Remove human proxy first
        if "human_proxy" in manager.agents:
            del manager.agents["human_proxy"]
        
        manager.add_human_to_loop()
        
        assert "human_proxy" in manager.agents
        assert manager.agents["human_proxy"].name == "HumanProxy"
    
    def test_remove_human_from_loop(self, manager):
        """Test removing human proxy from the loop."""
        # Ensure human proxy exists
        manager.add_human_to_loop()
        
        manager.remove_human_from_loop()
        
        assert "human_proxy" not in manager.agents
    
    def test_get_conversation_history_empty(self, manager):
        """Test getting conversation history when empty."""
        history = manager.get_conversation_history()
        
        assert isinstance(history, list)
        assert len(history) == 0
    
    def test_get_pipeline_state(self, manager):
        """Test getting pipeline state."""
        state = manager.get_pipeline_state()
        
        assert isinstance(state, dict)
        assert "current_stage" in state
        assert "mode" in state
        assert "artifacts_count" in state
        assert "agents_count" in state
        assert "conversation_length" in state
        assert state["agents_count"] == len(manager.agents)
    
    @pytest.mark.asyncio
    async def test_reset_pipeline(self, manager):
        """Test resetting pipeline state."""
        # Set some state first
        manager.pipeline_state = {"test": "data"}
        manager.conversation_history = [{"test": "message"}]
        
        await manager.reset_pipeline()
        
        assert manager.pipeline_state == {}
        assert manager.conversation_history == []
        assert manager.group_chat is None
        assert manager.group_chat_manager is None


class TestPipelineResult:
    """Test cases for PipelineResult class."""
    
    def test_pipeline_result_creation(self):
        """Test PipelineResult creation."""
        stages = [{"stage": "test", "success": True}]
        artifacts = [{"type": "test", "content": "data"}]
        conversation_history = [{"role": "user", "content": "test"}]
        
        result = PipelineResult(
            success=True,
            stages=stages,
            execution_time=10.5,
            artifacts=artifacts,
            conversation_history=conversation_history
        )
        
        assert result.success is True
        assert result.stages == stages
        assert result.execution_time == 10.5
        assert result.artifacts == artifacts
        assert result.conversation_history == conversation_history
        assert result.completed_at is not None
    
    def test_pipeline_result_to_dict(self):
        """Test PipelineResult serialization to dictionary."""
        stages = [{"stage": "test", "success": True}]
        artifacts = [{"type": "test", "content": "data"}]
        conversation_history = [{"role": "user", "content": "test"}]
        
        result = PipelineResult(
            success=True,
            stages=stages,
            execution_time=10.5,
            artifacts=artifacts,
            conversation_history=conversation_history
        )
        
        result_dict = result.to_dict()
        
        assert isinstance(result_dict, dict)
        assert result_dict["success"] is True
        assert result_dict["stages"] == stages
        assert result_dict["execution_time"] == 10.5
        assert result_dict["artifacts"] == artifacts
        assert result_dict["conversation_history"] == conversation_history
        assert "completed_at" in result_dict


if __name__ == "__main__":
    pytest.main([__file__])
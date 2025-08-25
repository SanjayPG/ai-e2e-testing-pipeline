"""Tests for Human Proxy Agent."""

import pytest
import asyncio
from datetime import datetime
from unittest.mock import Mock, AsyncMock, patch

from src.agents.human_proxy import (
    HumanProxyAgent, ReviewInterface, ExecutionStrategyChoice, ReviewStage
)
from src.core.models import (
    TestCase, CucumberFile, JavaScriptFile, TestExecutionResult,
    ReviewDecision, ExecutionMode, AnalysisResult, ReviewResult
)


class TestHumanProxyAgent:
    """Test cases for HumanProxyAgent."""
    
    @pytest.fixture
    def agent(self):
        """Create a HumanProxyAgent instance for testing."""
        return HumanProxyAgent()
    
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
    
    @pytest.fixture
    def sample_cucumber_files(self):
        """Create sample Cucumber files for testing."""
        return [
            CucumberFile(
                feature_name="User Authentication",
                gherkin_content="""Feature: User Authentication
                
                Scenario: Successful login
                    Given I am on the login page
                    When I enter valid credentials
                    Then I should be logged in
                """,
                scenarios=[
                    {
                        "name": "Successful login",
                        "steps": [
                            "Given I am on the login page",
                            "When I enter valid credentials",
                            "Then I should be logged in"
                        ]
                    }
                ]
            )
        ]
    
    @pytest.fixture
    def sample_js_files(self):
        """Create sample JavaScript files for testing."""
        return [
            JavaScriptFile(
                filename="login.spec.js",
                code="""const { test, expect } = require('@playwright/test');

test('Login with valid credentials', async ({ page }) => {
    await page.goto('/login');
    await page.fill('[data-testid="username"]', 'testuser');
    await page.fill('[data-testid="password"]', 'password123');
    await page.click('[data-testid="login-button"]');
    await expect(page).toHaveURL('/dashboard');
});""",
                page_objects=[],
                helpers=[],
                explanation="Login test implementation"
            )
        ]
    
    @pytest.fixture
    def sample_execution_result(self):
        """Create sample execution result for testing."""
        return TestExecutionResult(
            success=True,
            total_tests=5,
            passed_tests=4,
            failed_tests=1,
            skipped_tests=0,
            execution_time=45.2,
            test_results=[
                {"name": "test1", "status": "passed", "duration": 10.1},
                {"name": "test2", "status": "passed", "duration": 8.5},
                {"name": "test3", "status": "failed", "duration": 12.3},
                {"name": "test4", "status": "passed", "duration": 7.8},
                {"name": "test5", "status": "passed", "duration": 6.5}
            ],
            failed_test_details=[
                {
                    "name": "test3",
                    "error": "Element not found",
                    "stack_trace": "Error: Element not found at line 15"
                }
            ],
            execution_mode=ExecutionMode.DIRECT,
            executed_at=datetime.now()
        )
    
    def test_initialization(self, agent):
        """Test agent initialization."""
        assert agent.name == "HumanProxy"
        assert agent.system_message is not None
        assert "Human Proxy Agent" in agent.system_message
    
    def test_custom_initialization(self):
        """Test agent initialization with custom parameters."""
        custom_message = "Custom system message"
        agent = HumanProxyAgent(
            name="CustomProxy",
            system_message=custom_message
        )
        
        assert agent.name == "CustomProxy"
        assert agent.system_message == custom_message
    
    def test_create_execution_strategies_basic(self, agent):
        """Test creation of basic execution strategies."""
        strategies = agent.create_execution_strategies()
        
        assert len(strategies) >= 2  # At least direct and auto
        strategy_methods = [s.method for s in strategies]
        assert "direct" in strategy_methods
        assert "auto" in strategy_methods
    
    def test_create_execution_strategies_with_gherkin_and_mcp(self, agent):
        """Test creation of execution strategies with Gherkin and MCP available."""
        strategies = agent.create_execution_strategies(
            has_gherkin=True,
            mcp_available=True
        )
        
        assert len(strategies) >= 4
        strategy_methods = [s.method for s in strategies]
        assert "gherkin_mcp" in strategy_methods
        assert "javascript_mcp" in strategy_methods
        assert "direct" in strategy_methods
        assert "auto" in strategy_methods
    
    def test_create_execution_strategies_no_mcp(self, agent):
        """Test creation of execution strategies without MCP."""
        strategies = agent.create_execution_strategies(
            has_gherkin=True,
            mcp_available=False
        )
        
        strategy_methods = [s.method for s in strategies]
        assert "gherkin_mcp" not in strategy_methods
        assert "javascript_mcp" not in strategy_methods
        assert "direct" in strategy_methods
        assert "auto" in strategy_methods
    
    def test_create_execution_strategies_with_recommendation(self, agent):
        """Test creation of execution strategies with auto recommendation."""
        auto_recommendation = {
            "method": "gherkin_mcp",
            "reason": "Best option available",
            "confidence": 0.9
        }
        
        strategies = agent.create_execution_strategies(
            has_gherkin=True,
            mcp_available=True,
            auto_recommendation=auto_recommendation
        )
        
        # Find the recommended strategy
        gherkin_strategy = next(
            (s for s in strategies if s.method == "gherkin_mcp"),
            None
        )
        
        assert gherkin_strategy is not None
        assert gherkin_strategy.recommended is True
    
    @pytest.mark.asyncio
    async def test_present_execution_strategy_choice(self, agent):
        """Test presenting execution strategy choice."""
        strategies = agent.create_execution_strategies()
        auto_recommendation = {
            "method": "auto",
            "reason": "Balanced approach",
            "confidence": 0.8
        }
        context = {
            "test_files_count": 5,
            "has_gherkin": True,
            "mcp_available": True
        }
        
        result = await agent.present_execution_strategy_choice(
            strategies,
            auto_recommendation,
            context
        )
        
        assert result["type"] == "execution_strategy_choice"
        assert result["title"] == "Choose Test Execution Strategy"
        assert len(result["strategies"]) == len(strategies)
        assert result["context"]["test_files_count"] == 5
        assert result["auto_recommendation"]["method"] == "auto"
    
    @pytest.mark.asyncio
    async def test_get_user_execution_choice_success(self, agent):
        """Test getting user execution choice successfully."""
        strategies = agent.create_execution_strategies()
        auto_recommendation = {
            "method": "auto",
            "reason": "Balanced approach",
            "confidence": 0.8
        }
        
        result = await agent.get_user_execution_choice(
            strategies,
            auto_recommendation,
            timeout=1  # Short timeout for testing
        )
        
        assert result["choice"] in ["manual", "auto"]
        assert "method" in result
        assert "reason" in result
        assert "user_initiated" in result
    
    @pytest.mark.asyncio
    async def test_present_test_cases_review(self, agent, sample_test_cases):
        """Test presenting test cases for review."""
        coverage_analysis = {
            "overall_coverage": 0.85,
            "missing_scenarios": ["edge case 1", "edge case 2"]
        }
        
        result = await agent.present_test_cases_review(
            sample_test_cases,
            coverage_analysis,
            timeout=1
        )
        
        assert result["decision"] in [ReviewDecision.APPROVE, ReviewDecision.MODIFY, ReviewDecision.REGENERATE]
        assert "reason" in result
        assert "user_initiated" in result
        assert "review_id" in result
    
    @pytest.mark.asyncio
    async def test_present_cucumber_review(self, agent, sample_cucumber_files):
        """Test presenting Cucumber files for review."""
        result = await agent.present_cucumber_review(
            sample_cucumber_files,
            timeout=1
        )
        
        assert result["decision"] in [ReviewDecision.APPROVE, ReviewDecision.MODIFY, ReviewDecision.REGENERATE]
        assert "reason" in result
        assert "user_initiated" in result
        assert "review_id" in result
    
    @pytest.mark.asyncio
    async def test_present_javascript_review(self, agent, sample_js_files):
        """Test presenting JavaScript files for review."""
        result = await agent.present_javascript_review(
            sample_js_files,
            timeout=1
        )
        
        assert result["decision"] in [ReviewDecision.APPROVE, ReviewDecision.MODIFY, ReviewDecision.REGENERATE]
        assert "reason" in result
        assert "user_initiated" in result
        assert "review_id" in result
    
    @pytest.mark.asyncio
    async def test_present_execution_results_review(self, agent, sample_execution_result):
        """Test presenting execution results for review."""
        result = await agent.present_execution_results_review(
            sample_execution_result,
            timeout=1
        )
        
        assert result["decision"] in [ReviewDecision.APPROVE, ReviewDecision.DOWNLOAD]
        assert "reason" in result
        assert "user_initiated" in result
        assert "review_id" in result
    
    @pytest.mark.asyncio
    async def test_present_requirements_review(self, agent):
        """Test presenting requirements analysis for review."""
        analysis_result = AnalysisResult(
            requirements_count=5,
            complexity_score=0.7,
            estimated_test_cases=15,
            requirements=[
                "User can log in with valid credentials",
                "User cannot log in with invalid credentials",
                "User can reset password",
                "User can update profile",
                "User can log out"
            ],
            gaps=[],
            suggestions=["Add two-factor authentication test"]
        )
        
        result = await agent.present_requirements_review(
            analysis_result,
            "Sample requirements content",
            timeout=1
        )
        
        assert result["decision"] in [ReviewDecision.APPROVE, ReviewDecision.MODIFY, ReviewDecision.REGENERATE]
        assert "reason" in result
        assert "user_initiated" in result
        assert "review_id" in result
    
    @pytest.mark.asyncio
    async def test_collect_user_input_text(self, agent):
        """Test collecting text input from user."""
        result = await agent.collect_user_input(
            "Enter your name:",
            input_type="text",
            timeout=1
        )
        
        assert result["success"] is True
        assert result["value"] is not None
        assert result["user_initiated"] is True
    
    @pytest.mark.asyncio
    async def test_collect_user_input_select(self, agent):
        """Test collecting select input from user."""
        options = ["Option 1", "Option 2", "Option 3"]
        result = await agent.collect_user_input(
            "Choose an option:",
            input_type="select",
            options=options,
            timeout=1
        )
        
        assert result["success"] is True
        assert result["value"] in options
        assert result["user_initiated"] is True
    
    @pytest.mark.asyncio
    async def test_collect_user_input_boolean(self, agent):
        """Test collecting boolean input from user."""
        result = await agent.collect_user_input(
            "Do you agree?",
            input_type="boolean",
            timeout=1
        )
        
        assert result["success"] is True
        assert isinstance(result["value"], bool)
        assert result["user_initiated"] is True
    
    @pytest.mark.asyncio
    async def test_collect_user_input_multiselect(self, agent):
        """Test collecting multiselect input from user."""
        options = ["Option 1", "Option 2", "Option 3", "Option 4"]
        result = await agent.collect_user_input(
            "Choose multiple options:",
            input_type="multiselect",
            options=options,
            timeout=1
        )
        
        assert result["success"] is True
        assert isinstance(result["value"], list)
        assert all(item in options for item in result["value"])
        assert result["user_initiated"] is True
    
    @pytest.mark.asyncio
    async def test_send_notification(self, agent):
        """Test sending notification to user."""
        # This should not raise an exception
        await agent.send_notification(
            "Test notification",
            notification_type="info",
            persistent=False
        )
        
        await agent.send_notification(
            "Error notification",
            notification_type="error",
            persistent=True
        )
    
    def test_execution_strategy_choice_creation(self):
        """Test ExecutionStrategyChoice creation and serialization."""
        strategy = ExecutionStrategyChoice(
            method="test_method",
            name="Test Strategy",
            description="A test strategy",
            pros=["Pro 1", "Pro 2"],
            cons=["Con 1"],
            recommended=True,
            available=True,
            confidence=0.8
        )
        
        strategy_dict = strategy.to_dict()
        
        assert strategy_dict["method"] == "test_method"
        assert strategy_dict["name"] == "Test Strategy"
        assert strategy_dict["description"] == "A test strategy"
        assert strategy_dict["pros"] == ["Pro 1", "Pro 2"]
        assert strategy_dict["cons"] == ["Con 1"]
        assert strategy_dict["recommended"] is True
        assert strategy_dict["available"] is True
        assert strategy_dict["confidence"] == 0.8
    
    def test_review_interface_creation(self, sample_test_cases):
        """Test ReviewInterface creation and serialization."""
        review = ReviewInterface(
            stage=ReviewStage.TEST_CASES,
            title="Test Review",
            content={"test_cases": sample_test_cases},
            review_options=[ReviewDecision.APPROVE, ReviewDecision.MODIFY],
            metadata={"count": len(sample_test_cases)}
        )
        
        review_dict = review.to_dict()
        
        assert review_dict["stage"] == ReviewStage.TEST_CASES
        assert review_dict["title"] == "Test Review"
        assert "content" in review_dict
        assert review_dict["review_options"] == [ReviewDecision.APPROVE, ReviewDecision.MODIFY]
        assert review_dict["metadata"]["count"] == len(sample_test_cases)
        assert "review_id" in review_dict
        assert "created_at" in review_dict
    
    @pytest.mark.asyncio
    async def test_websocket_setup(self, agent):
        """Test WebSocket connection setup."""
        mock_websocket_manager = Mock()
        
        await agent.setup_websocket_connection(mock_websocket_manager)
        
        assert agent.websocket_manager == mock_websocket_manager
    
    @pytest.mark.asyncio
    async def test_get_user_response_with_websocket(self, agent):
        """Test getting user response via WebSocket."""
        mock_websocket_manager = AsyncMock()
        mock_websocket_manager.send_message = AsyncMock()
        mock_websocket_manager.wait_for_response = AsyncMock(
            return_value={"decision": "approved", "feedback": "Looks good"}
        )
        
        agent.websocket_manager = mock_websocket_manager
        
        payload = {"type": "test", "data": "test_data"}
        result = await agent._get_user_response(
            payload=payload,
            response_type="test_response",
            timeout=5
        )
        
        mock_websocket_manager.send_message.assert_called_once_with(payload)
        mock_websocket_manager.wait_for_response.assert_called_once_with("test_response")
        assert result["decision"] == "approved"
        assert result["feedback"] == "Looks good"
    
    @pytest.mark.asyncio
    async def test_get_user_response_fallback_to_simulation(self, agent):
        """Test fallback to simulation when no WebSocket manager."""
        payload = {"type": "test", "data": "test_data"}
        result = await agent._get_user_response(
            payload=payload,
            response_type="execution_strategy_response",
            timeout=1
        )
        
        assert "choice" in result
        assert "method" in result
        assert "user_initiated" in result
    
    @pytest.mark.asyncio
    async def test_simulate_user_choice_with_recommended_strategy(self, agent):
        """Test simulating user choice with recommended strategy."""
        strategies = [
            ExecutionStrategyChoice(
                method="method1",
                name="Strategy 1",
                description="First strategy",
                pros=["Pro 1"],
                cons=["Con 1"],
                recommended=False
            ),
            ExecutionStrategyChoice(
                method="method2",
                name="Strategy 2",
                description="Second strategy",
                pros=["Pro 2"],
                cons=["Con 2"],
                recommended=True
            )
        ]
        
        auto_recommendation = {"method": "auto", "confidence": 0.8}
        
        result = await agent._simulate_user_choice(
            strategies,
            auto_recommendation,
            timeout=5
        )
        
        assert result["choice"] == "manual"
        assert result["method"] == "method2"
        assert result["strategy_name"] == "Strategy 2"
        assert result["user_initiated"] is True
    
    @pytest.mark.asyncio
    async def test_simulate_user_choice_no_strategies(self, agent):
        """Test simulating user choice with no strategies available."""
        strategies = []
        auto_recommendation = {"method": "auto", "confidence": 0.8}
        
        result = await agent._simulate_user_choice(
            strategies,
            auto_recommendation,
            timeout=5
        )
        
        assert result["choice"] == "auto"
        assert result["method"] == "auto"
        assert result["user_initiated"] is False
        assert "No strategies available" in result["reason"]
    
    @pytest.mark.asyncio
    async def test_simulate_user_review_execution_results_success(self, agent, sample_execution_result):
        """Test simulating user review for successful execution results."""
        review_interface = ReviewInterface(
            stage=ReviewStage.EXECUTION_RESULTS,
            title="Test Results Review",
            content={"execution_result": sample_execution_result},
            review_options=[ReviewDecision.APPROVE, ReviewDecision.DOWNLOAD]
        )
        
        result = await agent._simulate_user_review(review_interface, timeout=5)
        
        assert result["decision"] == ReviewDecision.APPROVE
        assert "successfully" in result["reason"]
        assert result["user_initiated"] is True
    
    @pytest.mark.asyncio
    async def test_simulate_user_review_execution_results_failure(self, agent):
        """Test simulating user review for failed execution results."""
        failed_execution_result = TestExecutionResult(
            success=False,
            total_tests=5,
            passed_tests=2,
            failed_tests=3,
            skipped_tests=0,
            execution_time=30.5,
            test_results=[],
            failed_test_details=[],
            execution_mode=ExecutionMode.DIRECT,
            executed_at=datetime.now()
        )
        
        review_interface = ReviewInterface(
            stage=ReviewStage.EXECUTION_RESULTS,
            title="Test Results Review",
            content={"execution_result": failed_execution_result},
            review_options=[ReviewDecision.APPROVE, ReviewDecision.DOWNLOAD]
        )
        
        result = await agent._simulate_user_review(review_interface, timeout=5)
        
        assert result["decision"] == ReviewDecision.DOWNLOAD
        assert "failed" in result["reason"]
        assert result["user_initiated"] is True
    
    @pytest.mark.asyncio
    async def test_simulate_user_review_other_stages(self, agent):
        """Test simulating user review for non-execution result stages."""
        review_interface = ReviewInterface(
            stage=ReviewStage.TEST_CASES,
            title="Test Cases Review",
            content={"test_cases": []},
            review_options=[ReviewDecision.APPROVE, ReviewDecision.MODIFY]
        )
        
        result = await agent._simulate_user_review(review_interface, timeout=5)
        
        assert result["decision"] == ReviewDecision.APPROVE
        assert ReviewStage.TEST_CASES in result["reason"]
        assert result["user_initiated"] is True
        assert "feedback" in result
        assert result["feedback"]["rating"] == 4


class TestReviewInterface:
    """Test cases for ReviewInterface class."""
    
    def test_review_interface_basic_creation(self):
        """Test basic ReviewInterface creation."""
        review = ReviewInterface(
            stage=ReviewStage.TEST_CASES,
            title="Test Review",
            content={"data": "test"},
            review_options=[ReviewDecision.APPROVE]
        )
        
        assert review.stage == ReviewStage.TEST_CASES
        assert review.title == "Test Review"
        assert review.content == {"data": "test"}
        assert review.review_options == [ReviewDecision.APPROVE]
        assert review.metadata == {}
        assert review.review_id is not None
        assert review.created_at is not None
    
    def test_review_interface_with_metadata(self):
        """Test ReviewInterface creation with metadata."""
        metadata = {"count": 5, "type": "test"}
        review = ReviewInterface(
            stage=ReviewStage.CUCUMBER_FILES,
            title="Cucumber Review",
            content=[],
            review_options=[ReviewDecision.APPROVE, ReviewDecision.MODIFY],
            metadata=metadata
        )
        
        assert review.metadata == metadata
    
    def test_review_interface_serialization_dict_content(self):
        """Test ReviewInterface serialization with dict content."""
        content = {"key": "value", "number": 42}
        review = ReviewInterface(
            stage=ReviewStage.JAVASCRIPT_FILES,
            title="JS Review",
            content=content,
            review_options=[ReviewDecision.APPROVE]
        )
        
        serialized = review.to_dict()
        
        assert serialized["content"] == content
        assert serialized["stage"] == ReviewStage.JAVASCRIPT_FILES
        assert serialized["title"] == "JS Review"
    
    def test_review_interface_serialization_list_content(self):
        """Test ReviewInterface serialization with list content."""
        content = [{"item": 1}, {"item": 2}]
        review = ReviewInterface(
            stage=ReviewStage.TEST_CASES,
            title="Test Review",
            content=content,
            review_options=[ReviewDecision.APPROVE]
        )
        
        serialized = review.to_dict()
        
        assert serialized["content"] == content
    
    def test_review_interface_serialization_string_content(self):
        """Test ReviewInterface serialization with string content."""
        content = "Simple string content"
        review = ReviewInterface(
            stage=ReviewStage.REQUIREMENTS_ANALYSIS,
            title="Requirements Review",
            content=content,
            review_options=[ReviewDecision.APPROVE]
        )
        
        serialized = review.to_dict()
        
        assert serialized["content"] == {"content": content}
    
    def test_review_interface_serialization_pydantic_content(self):
        """Test ReviewInterface serialization with Pydantic model content."""
        # Create a mock object with dict method
        class MockPydanticModel:
            def dict(self):
                return {"field1": "value1", "field2": "value2"}
        
        content = MockPydanticModel()
        review = ReviewInterface(
            stage=ReviewStage.TEST_CASES,
            title="Test Review",
            content=content,
            review_options=[ReviewDecision.APPROVE]
        )
        
        serialized = review.to_dict()
        
        assert serialized["content"] == {"field1": "value1", "field2": "value2"}


if __name__ == "__main__":
    pytest.main([__file__])
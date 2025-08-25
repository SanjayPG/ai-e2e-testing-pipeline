"""Tests for Test Case Generator Agent."""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio

from src.agents.test_case_generator import TestCaseGeneratorAgent
from src.agents.base import AgentError
from src.agents.error_handling import AgentRetryError
from src.core.models import TestCase, TestStep, AnalysisResult


class TestTestCaseGeneratorAgent:
    """Test cases for TestCaseGeneratorAgent."""
    
    @pytest_asyncio.fixture
    async def agent(self):
        """Create a test agent instance."""
        with patch('src.agents.base.AsyncOpenAI'), \
             patch.dict('os.environ', {'OPENAI_API_KEY': 'sk-test-key-123456789', 'OPENAI_MODEL': 'gpt-4'}):
            agent = TestCaseGeneratorAgent()
            yield agent
    
    def test_initialization(self, agent):
        """Test agent initialization."""
        assert agent.name == "TestCaseGenerator"
        assert "Test Case Generator Agent" in agent.system_message
        assert "comprehensive" in agent.system_message
    
    def test_custom_initialization(self):
        """Test agent initialization with custom parameters."""
        with patch('src.agents.base.AsyncOpenAI'), \
             patch.dict('os.environ', {'OPENAI_API_KEY': 'sk-test-key-123456789', 'OPENAI_MODEL': 'gpt-4'}):
            custom_message = "Custom system message"
            agent = TestCaseGeneratorAgent(
                name="CustomGenerator",
                system_message=custom_message,
                description="Custom description"
            )
            
            assert agent.name == "CustomGenerator"
            assert agent.system_message == custom_message
            assert agent.description == "Custom description"
    
    @pytest.mark.asyncio
    async def test_generate_test_cases_success(self, agent):
        """Test successful test case generation."""
        # Sample requirements
        requirements = """The system shall allow users to log in with username and password."""
        
        # Sample JSON response
        json_response = [
            {
                "id": "TC-001",
                "title": "User Login - Valid Credentials",
                "description": "Test user login with valid credentials",
                "category": "Functional",
                "priority": "High",
                "type": "Positive",
                "preconditions": ["User account exists"],
                "test_data": {"username": "test@example.com", "password": "ValidPass123"},
                "steps": [
                    {
                        "step_number": 1,
                        "action": "Navigate to login page",
                        "expected_result": "Login page is displayed"
                    },
                    {
                        "step_number": 2,
                        "action": "Enter valid credentials",
                        "expected_result": "Credentials are accepted"
                    }
                ],
                "expected_result": "User is successfully logged in",
                "tags": ["login", "authentication"],
                "estimated_duration": 3
            }
        ]
        
        # Mock the process_message method
        agent.process_message = AsyncMock(return_value=json.dumps(json_response))
        
        # Call the generate_test_cases method
        result = await agent.generate_test_cases(requirements)
        
        # Verify the result
        assert isinstance(result, list)
        assert len(result) == 1
        assert isinstance(result[0], TestCase)
        
        test_case = result[0]
        assert test_case.id == "TC-001"
        assert test_case.title == "User Login - Valid Credentials"
        assert test_case.test_type == "positive"
        assert test_case.priority == "high"
        assert len(test_case.steps) == 2
        assert isinstance(test_case.steps[0], TestStep)
        assert test_case.steps[0].step_number == 1
        assert "Navigate to login page" in test_case.steps[0].action
        assert "login" in test_case.tags
    
    @pytest.mark.asyncio
    async def test_generate_test_cases_with_analysis_result(self, agent):
        """Test test case generation with analysis result context."""
        # Sample requirements and analysis result
        requirements = """User login functionality"""
        analysis_result = AnalysisResult(
            requirements_count=2,
            complexity_score=30.0,
            estimated_test_cases=5,
            key_features=["Authentication", "Security"],
            risk_areas=["Password Security"],
            recommendations=["Add MFA"]
        )
        
        # Sample JSON response
        json_response = [
            {
                "id": "TC-001",
                "title": "Login Test",
                "description": "Test login",
                "category": "Security",
                "priority": "High",
                "type": "Positive",
                "preconditions": [],
                "test_data": {},
                "steps": [
                    {
                        "step_number": 1,
                        "action": "Login",
                        "expected_result": "Success"
                    }
                ],
                "expected_result": "User logged in",
                "tags": ["security"],
                "estimated_duration": 2
            }
        ]
        
        # Mock the process_message method
        agent.process_message = AsyncMock(return_value=json.dumps(json_response))
        
        # Call the generate_test_cases method with analysis result
        result = await agent.generate_test_cases(requirements, analysis_result)
        
        # Verify the result
        assert isinstance(result, list)
        assert len(result) == 1
        
        # Verify process_message was called with context
        agent.process_message.assert_called_once()
        call_args = agent.process_message.call_args[0][0]
        assert "ANALYSIS CONTEXT:" in call_args
        assert "Requirements Count: 2" in call_args
        assert "Authentication" in call_args
    
    @pytest.mark.asyncio
    async def test_generate_test_cases_invalid_json(self, agent):
        """Test handling of invalid JSON in response."""
        # Response with invalid JSON
        response = "I couldn't format the response as JSON. Here's my analysis..."
        
        # Mock the process_message method
        agent.process_message = AsyncMock(return_value=response)
        
        # Call the generate_test_cases method and expect an error
        with pytest.raises((AgentError, AgentRetryError)):
            await agent.generate_test_cases("Sample requirements")
    
    @pytest.mark.asyncio
    async def test_generate_test_cases_empty_input(self, agent):
        """Test handling of empty input."""
        with pytest.raises((AgentError, AgentRetryError)):
            await agent.generate_test_cases("")
        
        with pytest.raises((AgentError, AgentRetryError)):
            await agent.generate_test_cases("   ")
    
    @pytest.mark.asyncio
    async def test_generate_positive_test_cases(self, agent):
        """Test generation of positive test cases."""
        # Sample requirements
        requirements = """Users can create accounts"""
        
        # Sample JSON response
        json_response = [
            {
                "id": "TC-POS-001",
                "title": "Account Creation - Valid Data",
                "description": "Test account creation with valid data",
                "category": "Functional",
                "priority": "High",
                "type": "Positive",
                "preconditions": ["Registration page is accessible"],
                "test_data": {"email": "test@example.com", "password": "ValidPass123"},
                "steps": [
                    {
                        "step_number": 1,
                        "action": "Fill registration form",
                        "expected_result": "Form accepts valid data"
                    }
                ],
                "expected_result": "Account is created successfully",
                "tags": ["registration", "positive"],
                "estimated_duration": 3
            }
        ]
        
        # Mock the process_message method
        agent.process_message = AsyncMock(return_value=json.dumps(json_response))
        
        # Call the generate_positive_test_cases method
        result = await agent.generate_positive_test_cases(requirements)
        
        # Verify the result
        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0].test_type == "positive"
        assert result[0].id == "TC-POS-001"
        assert "Valid Data" in result[0].title
    
    @pytest.mark.asyncio
    async def test_generate_negative_test_cases(self, agent):
        """Test generation of negative test cases."""
        # Sample requirements
        requirements = """Users can create accounts"""
        
        # Sample JSON response
        json_response = [
            {
                "id": "TC-NEG-001",
                "title": "Account Creation - Invalid Email",
                "description": "Test account creation with invalid email",
                "category": "Functional",
                "priority": "Medium",
                "type": "Negative",
                "preconditions": ["Registration page is accessible"],
                "test_data": {"email": "invalid-email", "password": "ValidPass123"},
                "steps": [
                    {
                        "step_number": 1,
                        "action": "Enter invalid email",
                        "expected_result": "Error message is displayed"
                    }
                ],
                "expected_result": "Account creation fails with appropriate error",
                "tags": ["registration", "negative", "validation"],
                "estimated_duration": 2
            }
        ]
        
        # Mock the process_message method
        agent.process_message = AsyncMock(return_value=json.dumps(json_response))
        
        # Call the generate_negative_test_cases method
        result = await agent.generate_negative_test_cases(requirements)
        
        # Verify the result
        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0].test_type == "negative"
        assert result[0].id == "TC-NEG-001"
        assert "Invalid" in result[0].title
    
    @pytest.mark.asyncio
    async def test_generate_edge_test_cases(self, agent):
        """Test generation of edge test cases."""
        # Sample requirements
        requirements = """Users can create accounts with passwords"""
        
        # Sample JSON response
        json_response = [
            {
                "id": "TC-EDGE-001",
                "title": "Account Creation - Minimum Password Length",
                "description": "Test account creation with minimum password length",
                "category": "Functional",
                "priority": "Medium",
                "type": "Edge",
                "preconditions": ["Registration page is accessible"],
                "test_data": {"email": "test@example.com", "password": "12345678"},
                "steps": [
                    {
                        "step_number": 1,
                        "action": "Enter minimum length password",
                        "expected_result": "Password is accepted"
                    }
                ],
                "expected_result": "Account is created with minimum password",
                "tags": ["registration", "edge", "boundary"],
                "estimated_duration": 2
            }
        ]
        
        # Mock the process_message method
        agent.process_message = AsyncMock(return_value=json.dumps(json_response))
        
        # Call the generate_edge_test_cases method
        result = await agent.generate_edge_test_cases(requirements)
        
        # Verify the result
        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0].test_type == "edge-case"
        assert result[0].id == "TC-EDGE-001"
        assert "Minimum" in result[0].title
    
    @pytest.mark.asyncio
    async def test_prioritize_test_cases(self, agent):
        """Test test case prioritization."""
        # Create sample test cases
        test_cases = [
            TestCase(
                id="TC-001",
                title="Low Priority Test",
                description="Test description",
                test_type="positive",
                priority="low",
                preconditions=[],
                steps=[
                    TestStep(
                        step_number=1,
                        action="Test action",
                        expected_outcome="Test outcome",
                        data={}
                    )
                ],
                expected_results=["Success"],
                tags=[],
                estimated_duration=1
            ),
            TestCase(
                id="TC-002",
                title="High Priority Test",
                description="Critical test",
                test_type="positive",
                priority="medium",
                preconditions=[],
                steps=[
                    TestStep(
                        step_number=1,
                        action="Critical test action",
                        expected_outcome="Critical outcome",
                        data={}
                    )
                ],
                expected_results=["Success"],
                tags=["critical"],
                estimated_duration=2
            )
        ]
        
        # Sample JSON response for prioritization
        json_response = {
            "prioritized_order": ["TC-002", "TC-001"],
            "priority_updates": {
                "TC-002": "High",
                "TC-001": "Low"
            },
            "reasoning": "TC-002 is security-related and more critical"
        }
        
        # Mock the process_message method
        agent.process_message = AsyncMock(return_value=json.dumps(json_response))
        
        # Call the prioritize_test_cases method
        result = await agent.prioritize_test_cases(test_cases)
        
        # Verify the result
        assert isinstance(result, list)
        assert len(result) == 2
        assert result[0].id == "TC-002"  # Should be first after prioritization
        assert result[1].id == "TC-001"  # Should be second
        assert result[0].priority == "High"  # Priority should be updated
        assert result[1].priority == "Low"
    
    @pytest.mark.asyncio
    async def test_prioritize_test_cases_error_handling(self, agent):
        """Test prioritization error handling."""
        # Create sample test cases
        test_cases = [
            TestCase(
                id="TC-001",
                title="Test",
                description="Test",
                test_type="positive",
                priority="medium",
                preconditions=[],
                steps=[
                    TestStep(
                        step_number=1,
                        action="Test action",
                        expected_outcome="Test outcome",
                        data={}
                    )
                ],
                expected_results=["Success"],
                tags=[],
                estimated_duration=1
            )
        ]
        
        # Mock the process_message method to return invalid response
        agent.process_message = AsyncMock(return_value="Invalid response")
        
        # Call the prioritize_test_cases method
        result = await agent.prioritize_test_cases(test_cases)
        
        # Should return original test cases on error
        assert result == test_cases
    
    @pytest.mark.asyncio
    async def test_enhance_test_cases(self, agent):
        """Test test case enhancement."""
        # Create sample test cases
        test_cases = [
            TestCase(
                id="TC-001",
                title="Basic Test",
                description="Basic description",
                test_type="positive",
                priority="medium",
                preconditions=["System is running"],
                steps=[
                    TestStep(
                        step_number=1,
                        action="Do something",
                        expected_outcome="Something happens",
                        data={}
                    )
                ],
                expected_results=["Success"],
                tags=["basic"],
                estimated_duration=2
            )
        ]
        
        # Sample JSON response for enhancement
        json_response = [
            {
                "id": "TC-001",
                "title": "Enhanced Basic Test",
                "description": "Enhanced description with more details",
                "category": "Functional",
                "priority": "High",
                "type": "Positive",
                "preconditions": ["System is running", "User is authenticated"],
                "test_data": {"user": "testuser"},
                "steps": [
                    {
                        "step_number": 1,
                        "action": "Do something specific",
                        "expected_result": "Something specific happens",
                        "test_data": {"input": "test"}
                    },
                    {
                        "step_number": 2,
                        "action": "Verify result",
                        "expected_result": "Result is correct",
                        "test_data": {}
                    }
                ],
                "expected_result": "Enhanced success criteria",
                "tags": ["basic", "enhanced", "detailed"],
                "estimated_duration": 4
            }
        ]
        
        # Mock the process_message method
        agent.process_message = AsyncMock(return_value=json.dumps(json_response))
        
        # Call the enhance_test_cases method
        result = await agent.enhance_test_cases(test_cases, "Sample requirements")
        
        # Verify the result
        assert isinstance(result, list)
        assert len(result) == 1
        enhanced_tc = result[0]
        assert enhanced_tc.id == "TC-001"
        assert "Enhanced" in enhanced_tc.title
        assert len(enhanced_tc.steps) == 2  # Should have more steps
        assert len(enhanced_tc.preconditions) == 2  # Should have more preconditions
        assert "enhanced" in enhanced_tc.tags
        assert enhanced_tc.estimated_duration == 4
    
    @pytest.mark.asyncio
    async def test_enhance_test_cases_error_handling(self, agent):
        """Test enhancement error handling."""
        # Create sample test cases
        test_cases = [
            TestCase(
                id="TC-001",
                title="Test",
                description="Test",
                test_type="positive",
                priority="medium",
                preconditions=[],
                steps=[
                    TestStep(
                        step_number=1,
                        action="Test action",
                        expected_outcome="Test outcome",
                        data={}
                    )
                ],
                expected_results=["Success"],
                tags=[],
                estimated_duration=1
            )
        ]
        
        # Mock the process_message method to return invalid response
        agent.process_message = AsyncMock(return_value="Invalid response")
        
        # Call the enhance_test_cases method
        result = await agent.enhance_test_cases(test_cases, "Requirements")
        
        # Should return original test cases on error
        assert result == test_cases
    
    @pytest.mark.asyncio
    async def test_process_response(self, agent):
        """Test process_response method."""
        response = "Test response"
        processed = await agent.process_response(response)
        assert processed == response  # Should return the same response
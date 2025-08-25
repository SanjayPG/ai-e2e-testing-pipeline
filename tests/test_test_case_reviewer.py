"""Tests for Test Case Reviewer Agent."""

import json
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio

from src.agents.test_case_reviewer import TestCaseReviewerAgent
from src.agents.base import AgentError
from src.agents.error_handling import AgentRetryError
from src.core.models import TestCase, TestStep, ReviewResult, CoverageAnalysis, RequirementGap


class TestTestCaseReviewerAgent:
    """Test cases for TestCaseReviewerAgent."""
    
    @pytest_asyncio.fixture
    async def agent(self):
        """Create a test agent instance."""
        with patch('src.agents.base.AsyncOpenAI'), \
             patch.dict('os.environ', {'OPENAI_API_KEY': 'sk-test-key-123456789', 'OPENAI_MODEL': 'gpt-4'}):
            agent = TestCaseReviewerAgent()
            yield agent
    
    def test_initialization(self, agent):
        """Test agent initialization."""
        assert agent.name == "TestCaseReviewer"
        assert "Test Case Reviewer Agent" in agent.system_message
        assert "quality assurance" in agent.system_message
    
    def test_custom_initialization(self):
        """Test agent initialization with custom parameters."""
        with patch('src.agents.base.AsyncOpenAI'), \
             patch.dict('os.environ', {'OPENAI_API_KEY': 'sk-test-key-123456789', 'OPENAI_MODEL': 'gpt-4'}):
            custom_message = "Custom system message"
            agent = TestCaseReviewerAgent(
                name="CustomReviewer",
                system_message=custom_message,
                description="Custom description"
            )
            
            assert agent.name == "CustomReviewer"
            assert agent.system_message == custom_message
            assert agent.description == "Custom description"
    
    def create_sample_test_cases(self):
        """Create sample test cases for testing."""
        return [
            TestCase(
                id="TC-001",
                title="User Login - Valid Credentials",
                description="Test user login with valid credentials",
                test_type="positive",
                priority="high",
                preconditions=["User account exists"],
                steps=[
                    TestStep(
                        step_number=1,
                        action="Navigate to login page",
                        expected_outcome="Login page is displayed",
                        data={}
                    ),
                    TestStep(
                        step_number=2,
                        action="Enter valid credentials",
                        expected_outcome="User is logged in",
                        data={"username": "test@example.com", "password": "password123"}
                    )
                ],
                expected_results=["User is successfully logged in"],
                tags=["login", "authentication"],
                estimated_duration=3
            ),
            TestCase(
                id="TC-002",
                title="User Login - Invalid Credentials",
                description="Test user login with invalid credentials",
                test_type="negative",
                priority="high",
                preconditions=["User account exists"],
                steps=[
                    TestStep(
                        step_number=1,
                        action="Navigate to login page",
                        expected_outcome="Login page is displayed",
                        data={}
                    ),
                    TestStep(
                        step_number=2,
                        action="Enter invalid credentials",
                        expected_outcome="Error message is displayed",
                        data={"username": "test@example.com", "password": "wrongpassword"}
                    )
                ],
                expected_results=["Error message is displayed", "User is not logged in"],
                tags=["login", "authentication", "negative"],
                estimated_duration=2
            )
        ]
    
    @pytest.mark.asyncio
    async def test_review_test_cases_success(self, agent):
        """Test successful test case review."""
        # Sample test cases and requirements
        test_cases = self.create_sample_test_cases()
        requirements = "Users shall be able to log in with email and password"
        
        # Sample JSON response
        json_response = {
            "approved": True,
            "score": 85.5,
            "coverage_analysis": {
                "total_requirements": 2,
                "covered_requirements": 2,
                "coverage_percentage": 100.0,
                "uncovered_requirements": [],
                "redundant_test_cases": [],
                "quality_score": 85.0
            },
            "gaps": [],
            "suggestions": [
                "Add edge case for account lockout after failed attempts",
                "Include test for password reset functionality"
            ],
            "reviewer_notes": "Good coverage of basic login functionality"
        }
        
        # Mock the process_message method
        agent.process_message = AsyncMock(return_value=json.dumps(json_response))
        
        # Call the review_test_cases method
        result = await agent.review_test_cases(test_cases, requirements)
        
        # Verify the result
        assert isinstance(result, ReviewResult)
        assert result.approved is True
        assert result.score == 85.5
        assert len(result.suggestions) == 2
        assert "edge case" in result.suggestions[0]
        assert result.reviewer_notes == "Good coverage of basic login functionality"
        
        # Verify coverage analysis
        assert isinstance(result.coverage_analysis, CoverageAnalysis)
        assert result.coverage_analysis.total_requirements == 2
        assert result.coverage_analysis.covered_requirements == 2
        assert result.coverage_analysis.coverage_percentage == 100.0
        assert result.coverage_analysis.quality_score == 85.0
    
    @pytest.mark.asyncio
    async def test_review_test_cases_with_gaps(self, agent):
        """Test test case review with identified gaps."""
        # Sample test cases and requirements
        test_cases = self.create_sample_test_cases()
        requirements = "Users shall be able to log in and reset passwords"
        
        # Sample JSON response with gaps
        json_response = {
            "approved": False,
            "score": 65.0,
            "coverage_analysis": {
                "total_requirements": 3,
                "covered_requirements": 2,
                "coverage_percentage": 66.7,
                "uncovered_requirements": ["REQ-003"],
                "redundant_test_cases": [],
                "quality_score": 70.0
            },
            "gaps": [
                {
                    "requirement_id": "REQ-003",
                    "description": "Password reset functionality not covered",
                    "severity": "high",
                    "suggested_test_cases": ["Test password reset with valid email", "Test password reset with invalid email"],
                    "impact": "Critical functionality gap"
                }
            ],
            "suggestions": [
                "Add test cases for password reset functionality",
                "Include negative test cases for password reset"
            ],
            "reviewer_notes": "Missing critical password reset functionality"
        }
        
        # Mock the process_message method
        agent.process_message = AsyncMock(return_value=json.dumps(json_response))
        
        # Call the review_test_cases method
        result = await agent.review_test_cases(test_cases, requirements)
        
        # Verify the result
        assert isinstance(result, ReviewResult)
        assert result.approved is False
        assert result.score == 65.0
        assert len(result.gaps) == 1
        assert len(result.suggestions) == 2
        
        # Verify gap details
        gap = result.gaps[0]
        assert isinstance(gap, RequirementGap)
        assert gap.requirement_id == "REQ-003"
        assert gap.description == "Password reset functionality not covered"
        assert gap.severity == "high"
        assert len(gap.suggested_test_cases) == 2
        assert gap.impact == "Critical functionality gap"
        
        # Verify coverage analysis
        assert result.coverage_analysis.coverage_percentage == 66.7
        assert "REQ-003" in result.coverage_analysis.uncovered_requirements
    
    @pytest.mark.asyncio
    async def test_review_test_cases_empty_list(self, agent):
        """Test handling of empty test cases list."""
        with pytest.raises((AgentError, AgentRetryError)):
            await agent.review_test_cases([], "Sample requirements")
    
    @pytest.mark.asyncio
    async def test_review_test_cases_empty_requirements(self, agent):
        """Test handling of empty requirements."""
        test_cases = self.create_sample_test_cases()
        
        with pytest.raises((AgentError, AgentRetryError)):
            await agent.review_test_cases(test_cases, "")
        
        with pytest.raises((AgentError, AgentRetryError)):
            await agent.review_test_cases(test_cases, "   ")
    
    @pytest.mark.asyncio
    async def test_analyze_coverage_success(self, agent):
        """Test successful coverage analysis."""
        # Sample test cases and requirements
        test_cases = self.create_sample_test_cases()
        requirements = "Users shall be able to log in with email and password"
        
        # Sample JSON response
        json_response = {
            "total_requirements": 2,
            "covered_requirements": 2,
            "coverage_percentage": 100.0,
            "uncovered_requirements": [],
            "redundant_test_cases": [],
            "quality_score": 90.0,
            "gaps": []
        }
        
        # Mock the process_message method
        agent.process_message = AsyncMock(return_value=json.dumps(json_response))
        
        # Call the analyze_coverage method
        result = await agent.analyze_coverage(test_cases, requirements)
        
        # Verify the result
        assert isinstance(result, CoverageAnalysis)
        assert result.total_requirements == 2
        assert result.covered_requirements == 2
        assert result.coverage_percentage == 100.0
        assert result.quality_score == 90.0
        assert len(result.uncovered_requirements) == 0
        assert len(result.redundant_test_cases) == 0
        assert len(result.gaps) == 0
    
    @pytest.mark.asyncio
    async def test_analyze_coverage_with_gaps(self, agent):
        """Test coverage analysis with gaps."""
        # Sample test cases and requirements
        test_cases = self.create_sample_test_cases()
        requirements = "Users shall be able to log in and reset passwords"
        
        # Sample JSON response with gaps
        json_response = {
            "total_requirements": 3,
            "covered_requirements": 2,
            "coverage_percentage": 66.7,
            "uncovered_requirements": ["REQ-003"],
            "redundant_test_cases": [],
            "quality_score": 75.0,
            "gaps": [
                {
                    "requirement_id": "REQ-003",
                    "description": "Password reset not covered",
                    "severity": "medium",
                    "suggested_test_cases": ["Test password reset"],
                    "impact": "Missing functionality"
                }
            ]
        }
        
        # Mock the process_message method
        agent.process_message = AsyncMock(return_value=json.dumps(json_response))
        
        # Call the analyze_coverage method
        result = await agent.analyze_coverage(test_cases, requirements)
        
        # Verify the result
        assert isinstance(result, CoverageAnalysis)
        assert result.coverage_percentage == 66.7
        assert len(result.gaps) == 1
        assert result.gaps[0].requirement_id == "REQ-003"
        assert "REQ-003" in result.uncovered_requirements
    
    @pytest.mark.asyncio
    async def test_identify_redundant_tests_success(self, agent):
        """Test successful identification of redundant tests."""
        # Sample test cases
        test_cases = self.create_sample_test_cases()
        
        # Add a redundant test case
        redundant_test = TestCase(
            id="TC-003",
            title="User Login - Valid Email and Password",  # Similar to TC-001
            description="Test user login with valid email and password",
            test_type="positive",
            priority="medium",
            preconditions=["User account exists"],
            steps=[
                TestStep(
                    step_number=1,
                    action="Go to login page",
                    expected_outcome="Login page shown",
                    data={}
                )
            ],
            expected_results=["User logged in successfully"],
            tags=["login", "authentication"],
            estimated_duration=3
        )
        test_cases.append(redundant_test)
        
        # Sample JSON response
        json_response = ["TC-003"]
        
        # Mock the process_message method
        agent.process_message = AsyncMock(return_value=json.dumps(json_response))
        
        # Call the identify_redundant_tests method
        result = await agent.identify_redundant_tests(test_cases)
        
        # Verify the result
        assert isinstance(result, list)
        assert len(result) == 1
        assert "TC-003" in result
    
    @pytest.mark.asyncio
    async def test_identify_redundant_tests_empty_list(self, agent):
        """Test handling of empty test cases list for redundancy check."""
        result = await agent.identify_redundant_tests([])
        assert result == []
    
    @pytest.mark.asyncio
    async def test_identify_redundant_tests_no_redundancy(self, agent):
        """Test when no redundant tests are found."""
        test_cases = self.create_sample_test_cases()
        
        # Mock response with no redundant tests
        agent.process_message = AsyncMock(return_value="No redundant tests found")
        
        # Call the identify_redundant_tests method
        result = await agent.identify_redundant_tests(test_cases)
        
        # Should return empty list when no JSON array is found
        assert result == []
    
    @pytest.mark.asyncio
    async def test_suggest_missing_tests_success(self, agent):
        """Test successful suggestion of missing tests."""
        # Sample test cases and requirements
        test_cases = self.create_sample_test_cases()
        requirements = "Users shall be able to log in and reset passwords"
        
        # Sample JSON response
        json_response = [
            {
                "title": "Test password reset with valid email",
                "description": "Verify password reset functionality with valid email",
                "test_type": "positive",
                "priority": "high",
                "rationale": "Missing critical password reset functionality",
                "related_requirement": "REQ-003"
            },
            {
                "title": "Test password reset with invalid email",
                "description": "Verify error handling for invalid email in password reset",
                "test_type": "negative",
                "priority": "medium",
                "rationale": "Missing negative test case for password reset",
                "related_requirement": "REQ-003"
            }
        ]
        
        # Mock the process_message method
        agent.process_message = AsyncMock(return_value=json.dumps(json_response))
        
        # Call the suggest_missing_tests method
        result = await agent.suggest_missing_tests(test_cases, requirements)
        
        # Verify the result
        assert isinstance(result, list)
        assert len(result) == 2
        
        # Check first suggestion
        suggestion = result[0]
        assert suggestion["title"] == "Test password reset with valid email"
        assert suggestion["test_type"] == "positive"
        assert suggestion["priority"] == "high"
        assert "password reset" in suggestion["description"]
        assert suggestion["related_requirement"] == "REQ-003"
        
        # Check second suggestion
        suggestion = result[1]
        assert suggestion["title"] == "Test password reset with invalid email"
        assert suggestion["test_type"] == "negative"
        assert suggestion["priority"] == "medium"
    
    @pytest.mark.asyncio
    async def test_suggest_missing_tests_empty_requirements(self, agent):
        """Test handling of empty requirements for suggestions."""
        test_cases = self.create_sample_test_cases()
        
        with pytest.raises((AgentError, AgentRetryError)):
            await agent.suggest_missing_tests(test_cases, "")
    
    @pytest.mark.asyncio
    async def test_suggest_missing_tests_no_suggestions(self, agent):
        """Test when no missing tests are suggested."""
        test_cases = self.create_sample_test_cases()
        requirements = "Users shall be able to log in"
        
        # Mock response with no suggestions
        agent.process_message = AsyncMock(return_value="No additional tests needed")
        
        # Call the suggest_missing_tests method
        result = await agent.suggest_missing_tests(test_cases, requirements)
        
        # Should return empty list when no JSON array is found
        assert result == []
    
    @pytest.mark.asyncio
    async def test_process_response(self, agent):
        """Test process_response method."""
        response = "Test response"
        processed = await agent.process_response(response)
        assert processed == response  # Should return the same response
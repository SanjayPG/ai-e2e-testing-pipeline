"""Integration tests for Test Case Reviewer Agent."""

import os
from pathlib import Path

import pytest

from src.agents.test_case_reviewer import TestCaseReviewerAgent
from src.agents.test_case_generator import TestCaseGeneratorAgent
from src.core.models import TestCase, TestStep, ReviewResult, CoverageAnalysis


# Skip these tests if no OpenAI API key is available
pytestmark = pytest.mark.skipif(
    os.environ.get("OPENAI_API_KEY") is None,
    reason="OpenAI API key not available"
)


# Sample requirements for testing
SAMPLE_REQUIREMENTS = """
User Management System Requirements:

1. Users shall be able to register with email and password
2. Users shall be able to log in with email and password
3. Users shall be able to reset their password via email
4. The system shall validate user credentials
5. The system shall lock accounts after 5 failed login attempts
6. Users shall be able to update their profile information
7. The system shall support user roles (admin, user)
"""


class TestTestCaseReviewerIntegration:
    """Integration tests for TestCaseReviewerAgent."""
    
    @pytest.fixture
    async def reviewer_agent(self):
        """Create a test case reviewer agent instance."""
        agent = TestCaseReviewerAgent()
        yield agent
    
    @pytest.fixture
    async def generator_agent(self):
        """Create a test case generator agent instance."""
        agent = TestCaseGeneratorAgent()
        yield agent
    
    def create_sample_test_cases(self):
        """Create sample test cases for testing."""
        return [
            TestCase(
                id="TC-001",
                title="User Registration - Valid Data",
                description="Test user registration with valid email and password",
                test_type="positive",
                priority="high",
                preconditions=["Registration page is accessible"],
                steps=[
                    TestStep(
                        step_number=1,
                        action="Navigate to registration page",
                        expected_outcome="Registration form is displayed",
                        data={}
                    ),
                    TestStep(
                        step_number=2,
                        action="Enter valid email and password",
                        expected_outcome="User account is created",
                        data={"email": "test@example.com", "password": "ValidPass123"}
                    )
                ],
                expected_results=["User account is created successfully"],
                tags=["registration", "positive"],
                estimated_duration=3
            ),
            TestCase(
                id="TC-002",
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
                        data={"email": "test@example.com", "password": "ValidPass123"}
                    )
                ],
                expected_results=["User is successfully logged in"],
                tags=["login", "authentication"],
                estimated_duration=2
            )
        ]
    
    @pytest.mark.asyncio
    async def test_review_test_cases_integration(self, reviewer_agent):
        """Test test case review with real API call."""
        test_cases = self.create_sample_test_cases()
        
        result = await reviewer_agent.review_test_cases(test_cases, SAMPLE_REQUIREMENTS)
        
        assert isinstance(result, ReviewResult)
        assert isinstance(result.approved, bool)
        assert 0 <= result.score <= 100
        assert isinstance(result.coverage_analysis, CoverageAnalysis)
        assert isinstance(result.gaps, list)
        assert isinstance(result.suggestions, list)
        
        # Coverage analysis should have meaningful data
        coverage = result.coverage_analysis
        assert coverage.total_requirements > 0
        assert coverage.covered_requirements >= 0
        assert 0 <= coverage.coverage_percentage <= 100
        assert 0 <= coverage.quality_score <= 100
    
    @pytest.mark.asyncio
    async def test_analyze_coverage_integration(self, reviewer_agent):
        """Test coverage analysis with real API call."""
        test_cases = self.create_sample_test_cases()
        
        result = await reviewer_agent.analyze_coverage(test_cases, SAMPLE_REQUIREMENTS)
        
        assert isinstance(result, CoverageAnalysis)
        assert result.total_requirements > 0
        assert result.covered_requirements >= 0
        assert 0 <= result.coverage_percentage <= 100
        assert 0 <= result.quality_score <= 100
        assert isinstance(result.uncovered_requirements, list)
        assert isinstance(result.redundant_test_cases, list)
        assert isinstance(result.gaps, list)
    
    @pytest.mark.asyncio
    async def test_identify_redundant_tests_integration(self, reviewer_agent):
        """Test redundant test identification with real API call."""
        test_cases = self.create_sample_test_cases()
        
        # Add a potentially redundant test case
        redundant_test = TestCase(
            id="TC-003",
            title="User Login - Valid Email and Password",  # Similar to TC-002
            description="Test user login functionality with valid email and password",
            test_type="positive",
            priority="medium",
            preconditions=["User account exists"],
            steps=[
                TestStep(
                    step_number=1,
                    action="Go to login page",
                    expected_outcome="Login page shown",
                    data={}
                ),
                TestStep(
                    step_number=2,
                    action="Enter valid email and password",
                    expected_outcome="User logged in successfully",
                    data={"email": "test@example.com", "password": "ValidPass123"}
                )
            ],
            expected_results=["User logged in successfully"],
            tags=["login", "authentication"],
            estimated_duration=2
        )
        test_cases.append(redundant_test)
        
        result = await reviewer_agent.identify_redundant_tests(test_cases)
        
        assert isinstance(result, list)
        # May or may not find redundancy depending on LLM analysis
        for test_id in result:
            assert isinstance(test_id, str)
            assert test_id.startswith("TC-")
    
    @pytest.mark.asyncio
    async def test_suggest_missing_tests_integration(self, reviewer_agent):
        """Test missing test suggestions with real API call."""
        test_cases = self.create_sample_test_cases()
        
        result = await reviewer_agent.suggest_missing_tests(test_cases, SAMPLE_REQUIREMENTS)
        
        assert isinstance(result, list)
        
        # Check structure of suggestions if any are returned
        for suggestion in result:
            assert isinstance(suggestion, dict)
            assert "title" in suggestion
            assert "description" in suggestion
            assert "test_type" in suggestion
            assert "priority" in suggestion
            assert isinstance(suggestion["title"], str)
            assert isinstance(suggestion["description"], str)
    
    @pytest.mark.asyncio
    async def test_complete_review_workflow_integration(self, reviewer_agent, generator_agent):
        """Test complete workflow from test generation to review."""
        # Step 1: Generate test cases
        generated_cases = await generator_agent.generate_test_cases(SAMPLE_REQUIREMENTS)
        
        # Step 2: Review the generated test cases
        review_result = await reviewer_agent.review_test_cases(generated_cases, SAMPLE_REQUIREMENTS)
        
        # Step 3: Analyze coverage in detail
        coverage_analysis = await reviewer_agent.analyze_coverage(generated_cases, SAMPLE_REQUIREMENTS)
        
        # Step 4: Identify redundant tests
        redundant_tests = await reviewer_agent.identify_redundant_tests(generated_cases)
        
        # Step 5: Suggest missing tests
        missing_tests = await reviewer_agent.suggest_missing_tests(generated_cases, SAMPLE_REQUIREMENTS)
        
        # Verify the complete workflow
        assert len(generated_cases) > 0
        assert isinstance(review_result, ReviewResult)
        assert isinstance(coverage_analysis, CoverageAnalysis)
        assert isinstance(redundant_tests, list)
        assert isinstance(missing_tests, list)
        
        # Verify review quality
        assert 0 <= review_result.score <= 100
        assert 0 <= coverage_analysis.coverage_percentage <= 100
        
        # Verify suggestions are actionable
        for suggestion in missing_tests:
            if suggestion:  # If suggestions are provided
                assert "title" in suggestion
                assert "description" in suggestion
                assert len(suggestion["title"]) > 0
                assert len(suggestion["description"]) > 0
    
    @pytest.mark.asyncio
    async def test_review_with_incomplete_coverage_integration(self, reviewer_agent):
        """Test review with intentionally incomplete test coverage."""
        # Create minimal test cases that don't cover all requirements
        minimal_cases = [
            TestCase(
                id="TC-001",
                title="Basic Login Test",
                description="Test basic login functionality",
                test_type="positive",
                priority="medium",
                preconditions=["User exists"],
                steps=[
                    TestStep(
                        step_number=1,
                        action="Login with credentials",
                        expected_outcome="User logged in",
                        data={}
                    )
                ],
                expected_results=["Login successful"],
                tags=["login"],
                estimated_duration=2
            )
        ]
        
        result = await reviewer_agent.review_test_cases(minimal_cases, SAMPLE_REQUIREMENTS)
        
        # Should identify gaps in coverage
        assert isinstance(result, ReviewResult)
        assert result.coverage_analysis.coverage_percentage < 100  # Should not be 100% coverage
        
        # Should have suggestions for improvement
        assert len(result.suggestions) > 0 or len(result.gaps) > 0
        
        # Should identify missing requirements
        assert len(result.coverage_analysis.uncovered_requirements) > 0 or result.coverage_analysis.coverage_percentage < 100
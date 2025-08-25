"""Integration tests for Test Case Generator Agent."""

import os
from pathlib import Path

import pytest

from src.agents.test_case_generator import TestCaseGeneratorAgent
from src.agents.requirements_analyst import RequirementsAnalystAgent
from src.core.models import TestCase, AnalysisResult


# Skip these tests if no OpenAI API key is available
pytestmark = pytest.mark.skipif(
    os.environ.get("OPENAI_API_KEY") is None,
    reason="OpenAI API key not available"
)


# Sample requirements for testing
SAMPLE_REQUIREMENTS = """
Login Feature Requirements:

1. Users shall be able to log in with email and password
2. The system shall validate user credentials
3. The system shall display an error message for invalid credentials
4. Users shall be able to reset their password via email
5. The system shall lock accounts after 5 failed login attempts
"""


class TestTestCaseGeneratorIntegration:
    """Integration tests for TestCaseGeneratorAgent."""
    
    @pytest.fixture
    async def agent(self):
        """Create a test agent instance."""
        agent = TestCaseGeneratorAgent()
        yield agent
    
    @pytest.fixture
    async def requirements_agent(self):
        """Create a requirements analyst agent instance."""
        agent = RequirementsAnalystAgent()
        yield agent
    
    @pytest.mark.asyncio
    async def test_generate_test_cases_integration(self, agent):
        """Test test case generation with real API call."""
        result = await agent.generate_test_cases(SAMPLE_REQUIREMENTS)
        
        assert isinstance(result, list)
        assert len(result) > 0
        
        # Check that we got TestCase objects
        for test_case in result:
            assert isinstance(test_case, TestCase)
            assert test_case.id
            assert test_case.title
            assert test_case.description
            assert test_case.test_type in ["positive", "negative", "boundary", "edge-case", "integration", "smoke"]
            assert test_case.priority in ["low", "medium", "high", "critical"]
            assert len(test_case.steps) > 0
            assert len(test_case.expected_results) > 0
    
    @pytest.mark.asyncio
    async def test_generate_test_cases_with_analysis_integration(self, agent, requirements_agent):
        """Test test case generation with analysis result context."""
        # First analyze the requirements
        analysis_result = await requirements_agent.analyze_requirements(SAMPLE_REQUIREMENTS)
        
        # Then generate test cases with context
        result = await agent.generate_test_cases(SAMPLE_REQUIREMENTS, analysis_result)
        
        assert isinstance(result, list)
        assert len(result) > 0
        
        # Should generate more comprehensive test cases with analysis context
        for test_case in result:
            assert isinstance(test_case, TestCase)
            assert test_case.id
            assert test_case.title
            assert test_case.description
    
    @pytest.mark.asyncio
    async def test_generate_positive_test_cases_integration(self, agent):
        """Test positive test case generation with real API call."""
        result = await agent.generate_positive_test_cases(SAMPLE_REQUIREMENTS)
        
        assert isinstance(result, list)
        assert len(result) > 0
        
        # All test cases should be positive
        for test_case in result:
            assert isinstance(test_case, TestCase)
            assert test_case.test_type == "positive"
    
    @pytest.mark.asyncio
    async def test_generate_negative_test_cases_integration(self, agent):
        """Test negative test case generation with real API call."""
        result = await agent.generate_negative_test_cases(SAMPLE_REQUIREMENTS)
        
        assert isinstance(result, list)
        assert len(result) > 0
        
        # All test cases should be negative
        for test_case in result:
            assert isinstance(test_case, TestCase)
            assert test_case.test_type == "negative"
    
    @pytest.mark.asyncio
    async def test_generate_edge_test_cases_integration(self, agent):
        """Test edge test case generation with real API call."""
        result = await agent.generate_edge_test_cases(SAMPLE_REQUIREMENTS)
        
        assert isinstance(result, list)
        assert len(result) > 0
        
        # All test cases should be edge cases
        for test_case in result:
            assert isinstance(test_case, TestCase)
            assert test_case.test_type == "edge-case"
    
    @pytest.mark.asyncio
    async def test_prioritize_test_cases_integration(self, agent):
        """Test test case prioritization with real API call."""
        # First generate some test cases
        test_cases = await agent.generate_test_cases(SAMPLE_REQUIREMENTS)
        
        # Then prioritize them
        result = await agent.prioritize_test_cases(test_cases)
        
        assert isinstance(result, list)
        assert len(result) == len(test_cases)
        
        # Should return the same test cases, potentially reordered
        result_ids = {tc.id for tc in result}
        original_ids = {tc.id for tc in test_cases}
        assert result_ids == original_ids
    
    @pytest.mark.asyncio
    async def test_enhance_test_cases_integration(self, agent):
        """Test test case enhancement with real API call."""
        # First generate some test cases
        test_cases = await agent.generate_test_cases(SAMPLE_REQUIREMENTS)
        
        # Take first 2 test cases for enhancement
        sample_cases = test_cases[:2]
        
        # Enhance them
        result = await agent.enhance_test_cases(sample_cases, SAMPLE_REQUIREMENTS)
        
        assert isinstance(result, list)
        assert len(result) == len(sample_cases)
        
        # Enhanced test cases should have the same IDs but potentially more detail
        for enhanced_tc, original_tc in zip(result, sample_cases):
            assert isinstance(enhanced_tc, TestCase)
            assert enhanced_tc.id == original_tc.id
    
    @pytest.mark.asyncio
    async def test_complete_workflow_integration(self, agent, requirements_agent):
        """Test complete workflow from requirements to enhanced test cases."""
        # Step 1: Analyze requirements
        analysis_result = await requirements_agent.analyze_requirements(SAMPLE_REQUIREMENTS)
        
        # Step 2: Generate comprehensive test cases
        test_cases = await agent.generate_test_cases(SAMPLE_REQUIREMENTS, analysis_result)
        
        # Step 3: Generate specific types
        positive_cases = await agent.generate_positive_test_cases(SAMPLE_REQUIREMENTS)
        negative_cases = await agent.generate_negative_test_cases(SAMPLE_REQUIREMENTS)
        edge_cases = await agent.generate_edge_test_cases(SAMPLE_REQUIREMENTS)
        
        # Step 4: Combine and prioritize
        all_cases = test_cases + positive_cases + negative_cases + edge_cases
        prioritized_cases = await agent.prioritize_test_cases(all_cases)
        
        # Step 5: Enhance top test cases
        top_cases = prioritized_cases[:3]
        enhanced_cases = await agent.enhance_test_cases(top_cases, SAMPLE_REQUIREMENTS)
        
        # Verify the complete workflow
        assert len(test_cases) > 0
        assert len(positive_cases) > 0
        assert len(negative_cases) > 0
        assert len(edge_cases) > 0
        assert len(prioritized_cases) == len(all_cases)
        assert len(enhanced_cases) == len(top_cases)
        
        # Verify test case quality
        for test_case in enhanced_cases:
            assert isinstance(test_case, TestCase)
            assert test_case.id
            assert test_case.title
            assert test_case.description
            assert len(test_case.steps) > 0
            assert len(test_case.expected_results) > 0
            assert test_case.estimated_duration > 0
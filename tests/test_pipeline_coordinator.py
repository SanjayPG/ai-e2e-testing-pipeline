"""Tests for Pipeline Coordinator with loop prevention."""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio

from src.services.pipeline_coordinator import PipelineCoordinator
from src.core.models import (
    PipelineConfig, PipelineState, ExecutionMode, ReviewDecision, PipelineStage,
    TestCase, TestStep, ReviewResult, AnalysisResult, CucumberFile
)
from src.agents.base import AgentError


class TestPipelineCoordinator:
    """Test cases for PipelineCoordinator."""
    
    @pytest_asyncio.fixture
    async def coordinator(self):
        """Create a test coordinator instance."""
        with patch('src.services.pipeline_coordinator.RequirementsAnalystAgent'), \
             patch('src.services.pipeline_coordinator.TestCaseGeneratorAgent'), \
             patch('src.services.pipeline_coordinator.TestCaseReviewerAgent'), \
             patch('src.services.pipeline_coordinator.CucumberSpecialistAgent'), \
             patch.dict('os.environ', {'OPENAI_API_KEY': 'sk-test-key-123456789', 'OPENAI_MODEL': 'gpt-4'}):
            
            config = PipelineConfig(
                max_review_iterations_auto=2,
                max_review_iterations_human=3,
                min_coverage_score=70,
                min_quality_score=75,
                min_completeness_score=80
            )
            coordinator = PipelineCoordinator(config=config, execution_mode=ExecutionMode.AUTOMATIC)
            yield coordinator
    
    @pytest_asyncio.fixture
    async def human_coordinator(self):
        """Create a test coordinator instance for human-in-loop mode."""
        with patch('src.services.pipeline_coordinator.RequirementsAnalystAgent'), \
             patch('src.services.pipeline_coordinator.TestCaseGeneratorAgent'), \
             patch('src.services.pipeline_coordinator.TestCaseReviewerAgent'), \
             patch('src.services.pipeline_coordinator.CucumberSpecialistAgent'), \
             patch('src.services.pipeline_coordinator.HumanProxyAgent'), \
             patch.dict('os.environ', {'OPENAI_API_KEY': 'sk-test-key-123456789', 'OPENAI_MODEL': 'gpt-4'}):
            
            config = PipelineConfig(max_review_iterations_human=2)
            coordinator = PipelineCoordinator(config=config, execution_mode=ExecutionMode.HUMAN_IN_LOOP)
            yield coordinator
    
    @pytest.fixture
    def sample_requirements(self):
        """Sample requirements for testing."""
        return "Users should be able to log in with email and password"
    
    @pytest.fixture
    def sample_analysis_result(self):
        """Sample analysis result."""
        return AnalysisResult(
            requirements_count=2,
            complexity_score=75.0,
            estimated_test_cases=5,
            key_features=["login", "authentication"],
            risk_areas=["security"],
            recommendations=["Add edge cases"]
        )
    
    @pytest.fixture
    def sample_test_cases(self):
        """Sample test cases."""
        return [
            TestCase(
                id="TC-001",
                title="Valid Login",
                description="Test login with valid credentials",
                test_type="positive",
                priority="high",
                preconditions=["User exists"],
                steps=[
                    TestStep(
                        step_number=1,
                        action="Enter credentials",
                        expected_outcome="Login successful",
                        data={}
                    )
                ],
                expected_results=["User logged in"],
                tags=["login"]
            )
        ]
    
    @pytest.fixture
    def sample_review_result_good(self):
        """Sample review result that meets approval thresholds."""
        return ReviewResult(
            overall_quality_score=80,
            coverage_score=75,
            clarity_score=85,
            completeness_score=85,
            strengths=["Good coverage"],
            weaknesses=[],
            gaps=[],
            redundancies=[],
            improvement_suggestions=[],
            test_case_feedback=[],
            priority_recommendations=[]
        )
    
    @pytest.fixture
    def sample_review_result_poor(self):
        """Sample review result that doesn't meet approval thresholds."""
        return ReviewResult(
            overall_quality_score=60,
            coverage_score=50,
            clarity_score=65,
            completeness_score=55,
            strengths=["Basic coverage"],
            weaknesses=["Missing edge cases"],
            gaps=["No negative tests"],
            redundancies=[],
            improvement_suggestions=["Add negative test cases"],
            test_case_feedback=[],
            priority_recommendations=[]
        )
    
    def test_initialization_automatic_mode(self, coordinator):
        """Test coordinator initialization in automatic mode."""
        assert coordinator.execution_mode == ExecutionMode.AUTOMATIC
        assert coordinator.config.max_review_iterations_auto == 2
        assert coordinator.human_proxy is None
        assert coordinator.requirements_agent is not None
        assert coordinator.generator_agent is not None
        assert coordinator.reviewer_agent is not None
        assert coordinator.cucumber_agent is not None
    
    def test_initialization_human_mode(self, human_coordinator):
        """Test coordinator initialization in human-in-loop mode."""
        assert human_coordinator.execution_mode == ExecutionMode.HUMAN_IN_LOOP
        assert human_coordinator.human_proxy is not None
    
    @pytest.mark.asyncio
    async def test_execute_requirements_analysis(self, coordinator, sample_requirements, sample_analysis_result):
        """Test requirements analysis execution."""
        # Mock the requirements agent
        coordinator.requirements_agent.analyze_requirements = AsyncMock(return_value=sample_analysis_result)
        
        # Execute requirements analysis
        result = await coordinator._execute_requirements_analysis(sample_requirements)
        
        # Verify the result
        assert result == sample_analysis_result
        coordinator.requirements_agent.analyze_requirements.assert_called_once_with(sample_requirements)
    
    @pytest.mark.asyncio
    async def test_automatic_review_loop_auto_approval(
        self, 
        coordinator, 
        sample_requirements, 
        sample_analysis_result,
        sample_test_cases,
        sample_review_result_good
    ):
        """Test automatic review loop with auto-approval."""
        # Mock the agents
        coordinator.generator_agent.generate_test_cases = AsyncMock(return_value=sample_test_cases)
        coordinator.reviewer_agent.review_test_cases = AsyncMock(return_value=sample_review_result_good)
        
        # Execute automatic review loop
        test_cases, review_result = await coordinator._automatic_review_loop(
            sample_requirements, sample_analysis_result
        )
        
        # Verify the result
        assert test_cases == sample_test_cases
        assert review_result == sample_review_result_good
        
        # Verify agents were called
        coordinator.generator_agent.generate_test_cases.assert_called_once()
        coordinator.reviewer_agent.review_test_cases.assert_called_once()
        
        # Should not call refine_test_cases since auto-approved
        assert not hasattr(coordinator.generator_agent, 'refine_test_cases') or \
               not coordinator.generator_agent.refine_test_cases.called
    
    @pytest.mark.asyncio
    async def test_automatic_review_loop_max_iterations(
        self, 
        coordinator, 
        sample_requirements, 
        sample_analysis_result,
        sample_test_cases,
        sample_review_result_poor
    ):
        """Test automatic review loop reaching max iterations."""
        # Mock the agents
        coordinator.generator_agent.generate_test_cases = AsyncMock(return_value=sample_test_cases)
        coordinator.reviewer_agent.review_test_cases = AsyncMock(return_value=sample_review_result_poor)
        coordinator.generator_agent.refine_test_cases = AsyncMock(return_value=sample_test_cases)
        
        # Execute automatic review loop
        test_cases, review_result = await coordinator._automatic_review_loop(
            sample_requirements, sample_analysis_result
        )
        
        # Verify the result
        assert test_cases == sample_test_cases
        assert review_result == sample_review_result_poor
        
        # Verify agents were called multiple times
        coordinator.generator_agent.generate_test_cases.assert_called_once()
        assert coordinator.reviewer_agent.review_test_cases.call_count == coordinator.config.max_review_iterations_auto
        assert coordinator.generator_agent.refine_test_cases.call_count == coordinator.config.max_review_iterations_auto - 1
    
    @pytest.mark.asyncio
    async def test_automatic_review_loop_refinement_failure(
        self, 
        coordinator, 
        sample_requirements, 
        sample_analysis_result,
        sample_test_cases,
        sample_review_result_poor
    ):
        """Test automatic review loop with refinement failure."""
        # Mock the agents
        coordinator.generator_agent.generate_test_cases = AsyncMock(return_value=sample_test_cases)
        coordinator.reviewer_agent.review_test_cases = AsyncMock(return_value=sample_review_result_poor)
        coordinator.generator_agent.refine_test_cases = AsyncMock(side_effect=AgentError("Refinement failed"))
        
        # Execute automatic review loop
        test_cases, review_result = await coordinator._automatic_review_loop(
            sample_requirements, sample_analysis_result
        )
        
        # Verify the result - should return original test cases
        assert test_cases == sample_test_cases
        assert review_result == sample_review_result_poor
        
        # Verify refinement was attempted
        coordinator.generator_agent.refine_test_cases.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_human_review_loop_approve(
        self, 
        human_coordinator, 
        sample_requirements, 
        sample_analysis_result,
        sample_test_cases,
        sample_review_result_good
    ):
        """Test human review loop with approval."""
        # Mock the agents
        human_coordinator.generator_agent.generate_test_cases = AsyncMock(return_value=sample_test_cases)
        human_coordinator.reviewer_agent.review_test_cases = AsyncMock(return_value=sample_review_result_good)
        human_coordinator.human_proxy.present_for_review = AsyncMock(return_value=ReviewDecision.APPROVE)
        
        # Execute human review loop
        test_cases, review_result = await human_coordinator._human_review_loop(
            sample_requirements, sample_analysis_result
        )
        
        # Verify the result
        assert test_cases == sample_test_cases
        assert review_result == sample_review_result_good
        
        # Verify human was consulted
        human_coordinator.human_proxy.present_for_review.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_human_review_loop_modify(
        self, 
        human_coordinator, 
        sample_requirements, 
        sample_analysis_result,
        sample_test_cases,
        sample_review_result_poor
    ):
        """Test human review loop with modification."""
        modified_test_cases = sample_test_cases.copy()
        modified_test_cases[0].title = "Modified Test Case"
        
        # Mock the agents
        human_coordinator.generator_agent.generate_test_cases = AsyncMock(return_value=sample_test_cases)
        human_coordinator.reviewer_agent.review_test_cases = AsyncMock(return_value=sample_review_result_poor)
        human_coordinator.human_proxy.present_for_review = AsyncMock(return_value=ReviewDecision.MODIFY)
        human_coordinator.human_proxy.get_modified_test_cases = AsyncMock(return_value=modified_test_cases)
        
        # Execute human review loop
        test_cases, review_result = await human_coordinator._human_review_loop(
            sample_requirements, sample_analysis_result
        )
        
        # Verify the result
        assert test_cases == modified_test_cases
        assert test_cases[0].title == "Modified Test Case"
        
        # Verify human interaction
        human_coordinator.human_proxy.present_for_review.assert_called_once()
        human_coordinator.human_proxy.get_modified_test_cases.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_human_review_loop_regenerate(
        self, 
        human_coordinator, 
        sample_requirements, 
        sample_analysis_result,
        sample_test_cases,
        sample_review_result_poor
    ):
        """Test human review loop with regeneration."""
        # Mock the agents
        human_coordinator.generator_agent.generate_test_cases = AsyncMock(return_value=sample_test_cases)
        human_coordinator.reviewer_agent.review_test_cases = AsyncMock(return_value=sample_review_result_poor)
        human_coordinator.generator_agent.refine_test_cases = AsyncMock(return_value=sample_test_cases)
        
        # Mock human decisions: first regenerate, then approve
        human_coordinator.human_proxy.present_for_review = AsyncMock(
            side_effect=[ReviewDecision.REGENERATE, ReviewDecision.APPROVE]
        )
        human_coordinator.human_proxy.get_regeneration_feedback = AsyncMock(
            return_value=["Add more test cases"]
        )
        
        # Execute human review loop
        test_cases, review_result = await human_coordinator._human_review_loop(
            sample_requirements, sample_analysis_result
        )
        
        # Verify the result
        assert test_cases == sample_test_cases
        
        # Verify human interaction
        assert human_coordinator.human_proxy.present_for_review.call_count == 2
        human_coordinator.human_proxy.get_regeneration_feedback.assert_called_once()
        human_coordinator.generator_agent.refine_test_cases.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_human_review_loop_max_iterations_force_decision(
        self, 
        human_coordinator, 
        sample_requirements, 
        sample_analysis_result,
        sample_test_cases,
        sample_review_result_poor
    ):
        """Test human review loop reaching max iterations and forcing decision."""
        # Mock the agents
        human_coordinator.generator_agent.generate_test_cases = AsyncMock(return_value=sample_test_cases)
        human_coordinator.reviewer_agent.review_test_cases = AsyncMock(return_value=sample_review_result_poor)
        human_coordinator.generator_agent.refine_test_cases = AsyncMock(return_value=sample_test_cases)
        
        # Mock human decisions: regenerate until max iterations, then force approve
        human_coordinator.human_proxy.present_for_review = AsyncMock(return_value=ReviewDecision.REGENERATE)
        human_coordinator.human_proxy.get_regeneration_feedback = AsyncMock(return_value=["Improve tests"])
        human_coordinator.human_proxy.force_final_decision = AsyncMock(return_value=ReviewDecision.APPROVE)
        
        # Execute human review loop
        test_cases, review_result = await human_coordinator._human_review_loop(
            sample_requirements, sample_analysis_result
        )
        
        # Verify the result
        assert test_cases == sample_test_cases
        
        # Verify max iterations reached and final decision forced
        assert human_coordinator.human_proxy.present_for_review.call_count == human_coordinator.config.max_review_iterations_human
        human_coordinator.human_proxy.force_final_decision.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_execute_cucumber_generation(self, coordinator, sample_test_cases):
        """Test Cucumber file generation."""
        sample_cucumber_file = CucumberFile(
            feature_name="Test Feature",
            feature_description="Test description",
            background="",
            scenarios=[{"name": "Test scenario", "steps": []}],
            tags=["test"],
            gherkin_content="Feature: Test Feature"
        )
        
        # Mock the cucumber agent
        coordinator.cucumber_agent.convert_to_gherkin = AsyncMock(return_value=sample_cucumber_file)
        
        # Execute cucumber generation
        result = await coordinator._execute_cucumber_generation(sample_test_cases)
        
        # Verify the result
        assert len(result) == 1
        assert result[0] == sample_cucumber_file
        
        # Verify agent was called
        coordinator.cucumber_agent.convert_to_gherkin.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_execute_pipeline_success(
        self, 
        coordinator, 
        sample_requirements,
        sample_analysis_result,
        sample_test_cases,
        sample_review_result_good
    ):
        """Test complete pipeline execution success."""
        sample_cucumber_file = CucumberFile(
            feature_name="Test Feature",
            feature_description="Test description",
            background="",
            scenarios=[{"name": "Test scenario", "steps": []}],
            tags=["test"],
            gherkin_content="Feature: Test Feature"
        )
        
        # Mock all agents
        coordinator.requirements_agent.analyze_requirements = AsyncMock(return_value=sample_analysis_result)
        coordinator.generator_agent.generate_test_cases = AsyncMock(return_value=sample_test_cases)
        coordinator.reviewer_agent.review_test_cases = AsyncMock(return_value=sample_review_result_good)
        coordinator.cucumber_agent.convert_to_gherkin = AsyncMock(return_value=sample_cucumber_file)
        
        # Execute pipeline
        result = await coordinator.execute_pipeline(sample_requirements)
        
        # Verify the result
        assert result["success"] is True
        assert result["execution_mode"] == ExecutionMode.AUTOMATIC
        assert len(result["stages"]) == 3  # Requirements, Test Cases, Cucumber
        assert "artifacts" in result
        assert "analysis" in result["artifacts"]
        assert "test_cases" in result["artifacts"]
        assert "cucumber_files" in result["artifacts"]
    
    @pytest.mark.asyncio
    async def test_execute_pipeline_failure(self, coordinator, sample_requirements):
        """Test pipeline execution with failure."""
        # Mock agent to raise error
        coordinator.requirements_agent.analyze_requirements = AsyncMock(
            side_effect=AgentError("Analysis failed")
        )
        
        # Execute pipeline
        result = await coordinator.execute_pipeline(sample_requirements)
        
        # Verify the result
        assert result["success"] is False
        assert "error" in result
        assert "Analysis failed" in result["error"]
    
    def test_pipeline_config_management(self, coordinator):
        """Test pipeline configuration management."""
        # Test getting config
        config = coordinator.get_pipeline_config()
        assert isinstance(config, PipelineConfig)
        
        # Test updating config
        coordinator.update_pipeline_config(max_review_iterations_auto=5)
        assert coordinator.config.max_review_iterations_auto == 5
        
        # Test updating invalid config
        coordinator.update_pipeline_config(invalid_param=10)
        # Should not raise error, just log warning
    
    @pytest.mark.asyncio
    async def test_validate_pipeline_state(self, coordinator):
        """Test pipeline state validation."""
        # Valid state
        valid_state = PipelineState(
            current_iteration=1,
            max_iterations=3,
            stage=PipelineStage.TEST_CASES,
            review_history=[{"iteration": 1, "score": 80}],
            quality_trend=[80.0]
        )
        
        is_valid = await coordinator.validate_pipeline_state(valid_state)
        assert is_valid is True
        
        # Invalid state - iteration out of bounds
        invalid_state = PipelineState(
            current_iteration=5,
            max_iterations=3,
            stage=PipelineStage.TEST_CASES
        )
        
        is_valid = await coordinator.validate_pipeline_state(invalid_state)
        assert is_valid is False
    
    def test_pipeline_state_methods(self):
        """Test PipelineState helper methods."""
        config = PipelineConfig(
            min_coverage_score=70,
            min_quality_score=75,
            min_completeness_score=80
        )
        
        state = PipelineState(
            current_iteration=1,
            max_iterations=3,
            stage=PipelineStage.TEST_CASES
        )
        
        # Test can_continue
        assert state.can_continue() is True
        
        state.current_iteration = 3
        assert state.can_continue() is False
        
        # Test force_continue
        state.force_continue = True
        assert state.can_continue() is True
        
        # Test should_auto_approve
        good_review = ReviewResult(
            overall_quality_score=80,
            coverage_score=75,
            clarity_score=85,
            completeness_score=85,
            strengths=[],
            weaknesses=[],
            gaps=[],
            redundancies=[],
            improvement_suggestions=[],
            test_case_feedback=[],
            priority_recommendations=[]
        )
        
        assert state.should_auto_approve(good_review, config) is True
        
        poor_review = ReviewResult(
            overall_quality_score=60,
            coverage_score=50,
            clarity_score=65,
            completeness_score=55,
            strengths=[],
            weaknesses=[],
            gaps=[],
            redundancies=[],
            improvement_suggestions=[],
            test_case_feedback=[],
            priority_recommendations=[]
        )
        
        assert state.should_auto_approve(poor_review, config) is False
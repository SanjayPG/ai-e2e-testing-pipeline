"""Simple tests for loop prevention logic."""

import pytest
from src.core.models import PipelineConfig, PipelineState, PipelineStage, ReviewResult


def test_pipeline_config_creation():
    """Test PipelineConfig creation with loop prevention settings."""
    config = PipelineConfig(
        max_review_iterations_auto=3,
        max_review_iterations_human=5,
        min_coverage_score=70,
        min_quality_score=75,
        min_completeness_score=80
    )
    
    assert config.max_review_iterations_auto == 3
    assert config.max_review_iterations_human == 5
    assert config.min_coverage_score == 70
    assert config.min_quality_score == 75
    assert config.min_completeness_score == 80


def test_pipeline_state_can_continue():
    """Test PipelineState can_continue logic."""
    state = PipelineState(
        current_iteration=1,
        max_iterations=3,
        stage=PipelineStage.TEST_CASES
    )
    
    # Should be able to continue
    assert state.can_continue() is True
    
    # Reach max iterations
    state.current_iteration = 3
    assert state.can_continue() is False
    
    # Force continue should override
    state.force_continue = True
    assert state.can_continue() is True


def test_pipeline_state_auto_approval():
    """Test PipelineState auto-approval logic."""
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
    
    # Good review result - should auto-approve
    good_review = ReviewResult(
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
    
    assert state.should_auto_approve(good_review, config) is True
    
    # Poor review result - should not auto-approve
    poor_review = ReviewResult(
        overall_quality_score=60,
        coverage_score=50,
        clarity_score=65,
        completeness_score=55,
        strengths=[],
        weaknesses=["Poor coverage"],
        gaps=["Missing tests"],
        redundancies=[],
        improvement_suggestions=["Add more tests"],
        test_case_feedback=[],
        priority_recommendations=[]
    )
    
    assert state.should_auto_approve(poor_review, config) is False


def test_pipeline_state_quality_tracking():
    """Test PipelineState quality tracking and improvement detection."""
    state = PipelineState(
        current_iteration=0,
        max_iterations=3,
        stage=PipelineStage.TEST_CASES
    )
    
    # Add first review result
    review1 = ReviewResult(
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
    
    state.add_review_result(review1)
    assert len(state.quality_trend) == 1
    assert state.quality_trend[0] == 60
    assert len(state.review_history) == 1
    
    # Add second review result with improvement
    state.current_iteration = 1
    review2 = ReviewResult(
        overall_quality_score=75,
        coverage_score=70,
        clarity_score=80,
        completeness_score=75,
        strengths=[],
        weaknesses=[],
        gaps=[],
        redundancies=[],
        improvement_suggestions=[],
        test_case_feedback=[],
        priority_recommendations=[]
    )
    
    state.add_review_result(review2)
    assert len(state.quality_trend) == 2
    assert state.quality_trend[1] == 75
    assert state.last_improvement == 15  # 75 - 60
    assert state.is_quality_improving(threshold=10.0) is True
    assert state.is_quality_improving(threshold=20.0) is False


def test_pipeline_state_best_iteration():
    """Test PipelineState best iteration tracking."""
    state = PipelineState(
        current_iteration=0,
        max_iterations=3,
        stage=PipelineStage.TEST_CASES
    )
    
    # No history yet
    assert state.get_best_iteration() is None
    
    # Add review results with varying quality
    reviews = [
        (60, 0),  # iteration 0, score 60
        (75, 1),  # iteration 1, score 75
        (70, 2),  # iteration 2, score 70 (degradation)
    ]
    
    for score, iteration in reviews:
        state.current_iteration = iteration
        review = ReviewResult(
            overall_quality_score=score,
            coverage_score=score,
            clarity_score=score,
            completeness_score=score,
            strengths=[],
            weaknesses=[],
            gaps=[],
            redundancies=[],
            improvement_suggestions=[],
            test_case_feedback=[],
            priority_recommendations=[]
        )
        state.add_review_result(review)
    
    # Best iteration should be iteration 1 with score 75
    assert state.get_best_iteration() == 1


def test_pipeline_config_validation():
    """Test PipelineConfig validation."""
    # Valid config
    config = PipelineConfig(
        max_review_iterations_auto=3,
        min_coverage_score=70
    )
    assert config.max_review_iterations_auto == 3
    assert config.min_coverage_score == 70
    
    # Test validation of positive iterations
    with pytest.raises(ValueError, match="Iteration counts must be positive"):
        PipelineConfig(max_review_iterations_auto=0)
    
    # Test validation of score thresholds
    with pytest.raises(ValueError, match="Score thresholds must be between 0 and 100"):
        PipelineConfig(min_coverage_score=150)


def test_loop_prevention_termination_scenarios():
    """Test various termination scenarios for loop prevention."""
    config = PipelineConfig(
        max_review_iterations_auto=2,
        min_coverage_score=70,
        min_quality_score=75,
        quality_improvement_threshold=5.0
    )
    
    # Scenario 1: Auto-approval on first iteration
    state1 = PipelineState(current_iteration=1, max_iterations=2, stage=PipelineStage.TEST_CASES)
    good_review = ReviewResult(
        overall_quality_score=80, coverage_score=75, clarity_score=85, completeness_score=85,
        strengths=[], weaknesses=[], gaps=[], redundancies=[], improvement_suggestions=[],
        test_case_feedback=[], priority_recommendations=[]
    )
    
    assert state1.should_auto_approve(good_review, config) is True
    # This would terminate the loop with "auto_approved_quality_threshold"
    
    # Scenario 2: Max iterations reached
    state2 = PipelineState(current_iteration=2, max_iterations=2, stage=PipelineStage.TEST_CASES)
    poor_review = ReviewResult(
        overall_quality_score=60, coverage_score=50, clarity_score=65, completeness_score=55,
        strengths=[], weaknesses=[], gaps=[], redundancies=[], improvement_suggestions=[],
        test_case_feedback=[], priority_recommendations=[]
    )
    
    assert not state2.can_continue()
    # This would terminate the loop with "max_iterations_reached"
    
    # Scenario 3: Quality degradation
    state3 = PipelineState(current_iteration=1, max_iterations=3, stage=PipelineStage.TEST_CASES)
    
    # Add declining quality scores
    state3.add_review_result(ReviewResult(
        overall_quality_score=70, coverage_score=65, clarity_score=75, completeness_score=70,
        strengths=[], weaknesses=[], gaps=[], redundancies=[], improvement_suggestions=[],
        test_case_feedback=[], priority_recommendations=[]
    ))
    
    state3.current_iteration = 2
    state3.add_review_result(ReviewResult(
        overall_quality_score=65, coverage_score=60, clarity_score=70, completeness_score=65,
        strengths=[], weaknesses=[], gaps=[], redundancies=[], improvement_suggestions=[],
        test_case_feedback=[], priority_recommendations=[]
    ))
    
    # Quality is degrading (65 < 70)
    assert not state3.is_quality_improving(config.quality_improvement_threshold)
    # This would terminate the loop with "quality_degradation"


if __name__ == "__main__":
    pytest.main([__file__])
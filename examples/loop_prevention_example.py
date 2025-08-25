"""Example demonstrating loop prevention in the pipeline."""

import asyncio
import sys
import os

# Add the parent directory to the path so we can import from src
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.core.models import (
    PipelineConfig, PipelineState, PipelineStage, ReviewResult,
    ExecutionMode, ReviewDecision
)


def demonstrate_loop_prevention():
    """Demonstrate various loop prevention scenarios."""
    
    print("🔄 LOOP PREVENTION DEMONSTRATION")
    print("=" * 50)
    
    # Configuration with loop prevention settings
    config = PipelineConfig(
        max_review_iterations_auto=3,
        max_review_iterations_human=5,
        min_coverage_score=70,
        min_quality_score=75,
        min_completeness_score=80,
        quality_improvement_threshold=5.0
    )
    
    print(f"📋 Pipeline Configuration:")
    print(f"   - Max Auto Iterations: {config.max_review_iterations_auto}")
    print(f"   - Max Human Iterations: {config.max_review_iterations_human}")
    print(f"   - Min Coverage Score: {config.min_coverage_score}")
    print(f"   - Min Quality Score: {config.min_quality_score}")
    print(f"   - Min Completeness Score: {config.min_completeness_score}")
    print()
    
    # Scenario 1: Auto-approval after quality threshold met
    print("🎯 SCENARIO 1: Auto-Approval (Quality Threshold Met)")
    print("-" * 50)
    
    state1 = PipelineState(
        current_iteration=1,
        max_iterations=config.max_review_iterations_auto,
        stage=PipelineStage.TEST_CASES
    )
    
    good_review = ReviewResult(
        overall_quality_score=80,
        coverage_score=75,
        clarity_score=85,
        completeness_score=85,
        strengths=["Comprehensive test coverage", "Clear test steps"],
        weaknesses=[],
        gaps=[],
        redundancies=[],
        improvement_suggestions=[],
        test_case_feedback=[],
        priority_recommendations=[]
    )
    
    if state1.should_auto_approve(good_review, config):
        print("✅ AUTO-APPROVED: Quality thresholds met!")
        print(f"   - Quality: {good_review.overall_quality_score}/100 (≥{config.min_quality_score})")
        print(f"   - Coverage: {good_review.coverage_score}/100 (≥{config.min_coverage_score})")
        print(f"   - Completeness: {good_review.completeness_score}/100 (≥{config.min_completeness_score})")
        print(f"   - Termination Reason: auto_approved_quality_threshold")
    print()
    
    # Scenario 2: Max iterations reached
    print("⏰ SCENARIO 2: Max Iterations Reached")
    print("-" * 50)
    
    state2 = PipelineState(
        current_iteration=0,
        max_iterations=config.max_review_iterations_auto,
        stage=PipelineStage.TEST_CASES
    )
    
    # Simulate multiple iterations with poor quality
    poor_reviews = [
        (60, "Initial generation - basic coverage"),
        (65, "First refinement - slight improvement"),
        (63, "Second refinement - quality degraded")
    ]
    
    for iteration, (score, description) in enumerate(poor_reviews):
        state2.current_iteration = iteration + 1
        review = ReviewResult(
            overall_quality_score=score,
            coverage_score=score - 10,
            clarity_score=score + 5,
            completeness_score=score - 5,
            strengths=["Basic functionality covered"],
            weaknesses=["Missing edge cases", "Unclear test steps"],
            gaps=["No negative test scenarios"],
            redundancies=[],
            improvement_suggestions=["Add edge cases", "Improve test clarity"],
            test_case_feedback=[],
            priority_recommendations=[]
        )
        
        state2.add_review_result(review)
        
        print(f"   Iteration {iteration + 1}: Quality={score}/100 - {description}")
        
        if not state2.can_continue():
            print(f"🛑 MAX ITERATIONS REACHED: Force approving with quality {score}/100")
            print(f"   - Termination Reason: max_iterations_reached")
            break
    print()
    
    # Scenario 3: Quality degradation detection
    print("📉 SCENARIO 3: Quality Degradation Detection")
    print("-" * 50)
    
    state3 = PipelineState(
        current_iteration=0,
        max_iterations=config.max_review_iterations_auto,
        stage=PipelineStage.TEST_CASES
    )
    
    # Simulate quality improvement then degradation
    quality_progression = [
        (65, "Initial generation"),
        (75, "First refinement - good improvement"),
        (70, "Second refinement - quality degraded")
    ]
    
    for iteration, (score, description) in enumerate(quality_progression):
        state3.current_iteration = iteration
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
        
        state3.add_review_result(review)
        
        print(f"   Iteration {iteration + 1}: Quality={score}/100 - {description}")
        
        if len(state3.quality_trend) > 1:
            improvement = state3.last_improvement
            print(f"      → Improvement: {improvement:+.1f} points")
            
            if not state3.is_quality_improving(config.quality_improvement_threshold):
                best_iteration = state3.get_best_iteration()
                print(f"⚠️  QUALITY DEGRADATION: Using best result from iteration {best_iteration + 1}")
                print(f"   - Termination Reason: quality_degradation")
                break
    print()
    
    # Scenario 4: Human-in-the-loop with forced decision
    print("👤 SCENARIO 4: Human-in-the-Loop with Forced Decision")
    print("-" * 50)
    
    state4 = PipelineState(
        current_iteration=0,
        max_iterations=config.max_review_iterations_human,
        stage=PipelineStage.TEST_CASES
    )
    
    # Simulate human decisions
    human_decisions = [
        (ReviewDecision.REGENERATE, "Human: 'Add more negative test cases'"),
        (ReviewDecision.REGENERATE, "Human: 'Include edge case scenarios'"),
        (ReviewDecision.REGENERATE, "Human: 'Improve test step clarity'"),
        (ReviewDecision.REGENERATE, "Human: 'Add boundary condition tests'"),
        (ReviewDecision.REGENERATE, "Human: 'One more refinement please'")
    ]
    
    for iteration, (decision, description) in enumerate(human_decisions):
        state4.current_iteration = iteration + 1
        
        print(f"   Iteration {iteration + 1}: {description}")
        
        if not state4.can_continue():
            print(f"🛑 MAX ITERATIONS REACHED: Forcing final decision")
            print(f"   Options: APPROVE or MODIFY only")
            print(f"   Human Decision: APPROVE (force approval)")
            print(f"   - Termination Reason: human_force_approved")
            break
        elif decision == ReviewDecision.REGENERATE:
            print(f"      → Regenerating with feedback...")
    print()
    
    # Summary
    print("📊 LOOP PREVENTION SUMMARY")
    print("-" * 50)
    print("✅ Termination Conditions:")
    print("   1. Auto-approval when quality thresholds are met")
    print("   2. Force approval when max iterations are reached")
    print("   3. Use best result when quality degrades")
    print("   4. Force final decision in human-in-loop mode")
    print()
    print("🛡️ Benefits:")
    print("   • Prevents infinite loops between generator and reviewer")
    print("   • Maintains quality standards within reasonable limits")
    print("   • Provides human control and override capabilities")
    print("   • Tracks quality trends and improvement")
    print("   • Has clear termination conditions")
    print("   • Allows graceful degradation")


if __name__ == "__main__":
    demonstrate_loop_prevention()
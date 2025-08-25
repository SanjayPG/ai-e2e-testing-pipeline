"""Utility functions for core models and operations."""

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Type, TypeVar

from pydantic import BaseModel

from .models import (
    ExecutionMode,
    FileArtifact,
    PipelineResult,
    PipelineStage,
    StageResult,
    TestCase,
    TestStep,
    TestType,
    Priority,
)

T = TypeVar('T', bound=BaseModel)


def generate_test_case_id(prefix: str = "TC") -> str:
    """Generate a unique test case ID."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    unique_id = str(uuid.uuid4())[:8]
    return f"{prefix}_{timestamp}_{unique_id}"


def generate_pipeline_id() -> str:
    """Generate a unique pipeline execution ID."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    unique_id = str(uuid.uuid4())[:8]
    return f"pipeline_{timestamp}_{unique_id}"


def create_test_step(step_number: int, action: str, expected_outcome: str, 
                    data: Optional[Dict[str, Any]] = None, 
                    notes: Optional[str] = None) -> TestStep:
    """Create a test step with validation."""
    return TestStep(
        step_number=step_number,
        action=action,
        expected_outcome=expected_outcome,
        data=data,
        notes=notes
    )


def create_basic_test_case(title: str, description: str, 
                          steps: List[TestStep],
                          test_type: TestType = TestType.POSITIVE,
                          priority: Priority = Priority.MEDIUM,
                          expected_results: Optional[List[str]] = None) -> TestCase:
    """Create a basic test case with generated ID."""
    if expected_results is None:
        expected_results = ["Test should pass successfully"]
    
    return TestCase(
        id=generate_test_case_id(),
        title=title,
        description=description,
        test_type=test_type,
        priority=priority,
        steps=steps,
        expected_results=expected_results
    )


def create_stage_result(stage: PipelineStage, success: bool, 
                       output: Any, duration: float,
                       errors: Optional[List[str]] = None) -> StageResult:
    """Create a stage result."""
    return StageResult(
        stage=stage,
        success=success,
        output=output,
        errors=errors or [],
        duration=duration
    )


def create_file_artifact(name: str, content: str, stage: PipelineStage,
                        file_type: Optional[str] = None,
                        path: Optional[str] = None) -> FileArtifact:
    """Create a file artifact."""
    if file_type is None:
        file_type = Path(name).suffix.lstrip('.') or 'txt'
    
    return FileArtifact(
        name=name,
        type=file_type,
        content=content,
        stage=stage,
        size=len(content.encode('utf-8')),
        path=path
    )


def save_model_to_json(model: BaseModel, file_path: Path) -> None:
    """Save a Pydantic model to JSON file."""
    file_path.parent.mkdir(parents=True, exist_ok=True)
    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(model.model_dump(), f, indent=2, default=str)


def load_model_from_json(model_class: Type[T], file_path: Path) -> T:
    """Load a Pydantic model from JSON file."""
    with open(file_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    return model_class.model_validate(data)


def validate_test_case_completeness(test_case: TestCase) -> List[str]:
    """Validate test case completeness and return issues."""
    issues = []
    
    if not test_case.title.strip():
        issues.append("Test case title is empty")
    
    if not test_case.description.strip():
        issues.append("Test case description is empty")
    
    if not test_case.steps:
        issues.append("Test case has no steps")
    
    if not test_case.expected_results:
        issues.append("Test case has no expected results")
    
    # Check step numbering
    expected_step_numbers = list(range(1, len(test_case.steps) + 1))
    actual_step_numbers = [step.step_number for step in test_case.steps]
    if actual_step_numbers != expected_step_numbers:
        issues.append("Test steps are not numbered sequentially")
    
    # Check for empty step actions
    for i, step in enumerate(test_case.steps, 1):
        if not step.action.strip():
            issues.append(f"Step {i} has empty action")
        if not step.expected_outcome.strip():
            issues.append(f"Step {i} has empty expected outcome")
    
    return issues


def calculate_pipeline_summary(pipeline_result: PipelineResult) -> Dict[str, Any]:
    """Calculate summary statistics for a pipeline result."""
    total_stages = len(pipeline_result.stages)
    successful_stages = sum(1 for stage in pipeline_result.stages if stage.success)
    failed_stages = total_stages - successful_stages
    
    total_duration = sum(stage.duration for stage in pipeline_result.stages)
    avg_stage_duration = total_duration / total_stages if total_stages > 0 else 0
    
    artifact_count_by_stage = {}
    for artifact in pipeline_result.artifacts:
        stage_name = artifact.stage.value
        artifact_count_by_stage[stage_name] = artifact_count_by_stage.get(stage_name, 0) + 1
    
    return {
        "pipeline_id": pipeline_result.pipeline_id,
        "overall_success": pipeline_result.success,
        "execution_mode": pipeline_result.execution_mode.value,
        "total_stages": total_stages,
        "successful_stages": successful_stages,
        "failed_stages": failed_stages,
        "success_rate": (successful_stages / total_stages * 100) if total_stages > 0 else 0,
        "total_execution_time": pipeline_result.execution_time,
        "average_stage_duration": avg_stage_duration,
        "total_artifacts": len(pipeline_result.artifacts),
        "artifacts_by_stage": artifact_count_by_stage,
        "started_at": pipeline_result.started_at,
        "completed_at": pipeline_result.completed_at,
    }


def filter_test_cases_by_priority(test_cases: List[TestCase], 
                                 priority: Priority) -> List[TestCase]:
    """Filter test cases by priority."""
    return [tc for tc in test_cases if tc.priority == priority]


def filter_test_cases_by_type(test_cases: List[TestCase], 
                             test_type: TestType) -> List[TestCase]:
    """Filter test cases by type."""
    return [tc for tc in test_cases if tc.test_type == test_type]


def sort_test_cases_by_priority(test_cases: List[TestCase]) -> List[TestCase]:
    """Sort test cases by priority (Critical -> High -> Medium -> Low)."""
    priority_order = {
        Priority.CRITICAL: 0,
        Priority.HIGH: 1,
        Priority.MEDIUM: 2,
        Priority.LOW: 3
    }
    
    return sorted(test_cases, key=lambda tc: priority_order.get(tc.priority, 999))


def get_test_case_statistics(test_cases: List[TestCase]) -> Dict[str, Any]:
    """Get statistics about a list of test cases."""
    if not test_cases:
        return {
            "total_count": 0,
            "by_priority": {},
            "by_type": {},
            "avg_steps": 0,
            "total_estimated_duration": 0
        }
    
    # Count by priority
    priority_counts = {}
    for priority in Priority:
        priority_counts[priority.value] = len(filter_test_cases_by_priority(test_cases, priority))
    
    # Count by type
    type_counts = {}
    for test_type in TestType:
        type_counts[test_type.value] = len(filter_test_cases_by_type(test_cases, test_type))
    
    # Calculate averages
    total_steps = sum(len(tc.steps) for tc in test_cases)
    avg_steps = total_steps / len(test_cases)
    
    total_estimated_duration = sum(
        tc.estimated_duration for tc in test_cases 
        if tc.estimated_duration is not None
    )
    
    return {
        "total_count": len(test_cases),
        "by_priority": priority_counts,
        "by_type": type_counts,
        "avg_steps": round(avg_steps, 2),
        "total_steps": total_steps,
        "total_estimated_duration": total_estimated_duration,
        "with_duration_estimate": len([tc for tc in test_cases if tc.estimated_duration is not None])
    }


def merge_pipeline_results(results: List[PipelineResult]) -> Dict[str, Any]:
    """Merge multiple pipeline results for analysis."""
    if not results:
        return {"error": "No pipeline results provided"}
    
    total_pipelines = len(results)
    successful_pipelines = sum(1 for r in results if r.success)
    
    # Aggregate execution times
    total_execution_time = sum(r.execution_time for r in results)
    avg_execution_time = total_execution_time / total_pipelines
    
    # Aggregate by execution mode
    mode_counts = {}
    for mode in ExecutionMode:
        mode_counts[mode.value] = len([r for r in results if r.execution_mode == mode])
    
    # Aggregate artifacts
    total_artifacts = sum(len(r.artifacts) for r in results)
    
    return {
        "total_pipelines": total_pipelines,
        "successful_pipelines": successful_pipelines,
        "failed_pipelines": total_pipelines - successful_pipelines,
        "success_rate": (successful_pipelines / total_pipelines * 100),
        "total_execution_time": total_execution_time,
        "average_execution_time": avg_execution_time,
        "execution_modes": mode_counts,
        "total_artifacts": total_artifacts,
        "average_artifacts_per_pipeline": total_artifacts / total_pipelines if total_pipelines > 0 else 0
    }
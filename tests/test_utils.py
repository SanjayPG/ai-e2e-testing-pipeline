"""Tests for core utility functions."""

import json
import tempfile
from pathlib import Path

import pytest

from src.core.models import (
    ExecutionMode,
    FileArtifact,
    PipelineResult,
    PipelineStage,
    Priority,
    StageResult,
    TestCase,
    TestStep,
    TestType,
)
from src.core.utils import (
    calculate_pipeline_summary,
    create_basic_test_case,
    create_file_artifact,
    create_stage_result,
    create_test_step,
    filter_test_cases_by_priority,
    filter_test_cases_by_type,
    generate_pipeline_id,
    generate_test_case_id,
    get_test_case_statistics,
    load_model_from_json,
    merge_pipeline_results,
    save_model_to_json,
    sort_test_cases_by_priority,
    validate_test_case_completeness,
)


class TestIdGeneration:
    """Test ID generation functions."""
    
    def test_generate_test_case_id(self):
        """Test test case ID generation."""
        id1 = generate_test_case_id()
        id2 = generate_test_case_id()
        
        assert id1.startswith("TC_")
        assert id2.startswith("TC_")
        assert id1 != id2  # Should be unique
        assert len(id1.split("_")) == 4  # TC_date_time_uuid
    
    def test_generate_test_case_id_custom_prefix(self):
        """Test test case ID generation with custom prefix."""
        custom_id = generate_test_case_id("TEST")
        assert custom_id.startswith("TEST_")
    
    def test_generate_pipeline_id(self):
        """Test pipeline ID generation."""
        id1 = generate_pipeline_id()
        id2 = generate_pipeline_id()
        
        assert id1.startswith("pipeline_")
        assert id2.startswith("pipeline_")
        assert id1 != id2  # Should be unique


class TestModelCreation:
    """Test model creation helper functions."""
    
    def test_create_test_step(self):
        """Test test step creation."""
        step = create_test_step(
            step_number=1,
            action="Click button",
            expected_outcome="Button is clicked",
            data={"button_id": "submit"},
            notes="Use CSS selector"
        )
        
        assert step.step_number == 1
        assert step.action == "Click button"
        assert step.expected_outcome == "Button is clicked"
        assert step.data == {"button_id": "submit"}
        assert step.notes == "Use CSS selector"
    
    def test_create_basic_test_case(self):
        """Test basic test case creation."""
        steps = [
            create_test_step(1, "Open app", "App opens"),
            create_test_step(2, "Click login", "Login form appears")
        ]
        
        test_case = create_basic_test_case(
            title="Login Test",
            description="Test login functionality",
            steps=steps,
            test_type=TestType.POSITIVE,
            priority=Priority.HIGH
        )
        
        assert test_case.title == "Login Test"
        assert test_case.description == "Test login functionality"
        assert test_case.test_type == TestType.POSITIVE
        assert test_case.priority == Priority.HIGH
        assert len(test_case.steps) == 2
        assert test_case.id.startswith("TC_")
        assert test_case.expected_results == ["Test should pass successfully"]
    
    def test_create_stage_result(self):
        """Test stage result creation."""
        stage_result = create_stage_result(
            stage=PipelineStage.TEST_CASES,
            success=True,
            output={"test_count": 5},
            duration=30.5,
            errors=["Minor warning"]
        )
        
        assert stage_result.stage == PipelineStage.TEST_CASES
        assert stage_result.success is True
        assert stage_result.output == {"test_count": 5}
        assert stage_result.duration == 30.5
        assert stage_result.errors == ["Minor warning"]
    
    def test_create_file_artifact(self):
        """Test file artifact creation."""
        artifact = create_file_artifact(
            name="test.txt",
            content="Test content",
            stage=PipelineStage.TEST_CASES,
            path="/tmp/test.txt"
        )
        
        assert artifact.name == "test.txt"
        assert artifact.type == "txt"
        assert artifact.content == "Test content"
        assert artifact.stage == PipelineStage.TEST_CASES
        assert artifact.size == len("Test content".encode('utf-8'))
        assert artifact.path == "/tmp/test.txt"
    
    def test_create_file_artifact_auto_type(self):
        """Test file artifact creation with auto-detected type."""
        artifact = create_file_artifact(
            name="test.feature",
            content="Feature content",
            stage=PipelineStage.CUCUMBER_FILES
        )
        
        assert artifact.type == "feature"


class TestModelPersistence:
    """Test model save/load functions."""
    
    def test_save_and_load_model(self):
        """Test saving and loading a model to/from JSON."""
        steps = [create_test_step(1, "Test action", "Expected result")]
        test_case = create_basic_test_case(
            title="Test Case",
            description="Test description",
            steps=steps
        )
        
        with tempfile.TemporaryDirectory() as temp_dir:
            file_path = Path(temp_dir) / "test_case.json"
            
            # Save model
            save_model_to_json(test_case, file_path)
            assert file_path.exists()
            
            # Load model
            loaded_case = load_model_from_json(TestCase, file_path)
            
            assert loaded_case.id == test_case.id
            assert loaded_case.title == test_case.title
            assert loaded_case.description == test_case.description
            assert len(loaded_case.steps) == len(test_case.steps)
    
    def test_save_creates_directory(self):
        """Test that save_model_to_json creates directories."""
        steps = [create_test_step(1, "Test", "Result")]
        test_case = create_basic_test_case("Test", "Description", steps)
        
        with tempfile.TemporaryDirectory() as temp_dir:
            nested_path = Path(temp_dir) / "nested" / "dir" / "test.json"
            
            save_model_to_json(test_case, nested_path)
            assert nested_path.exists()
            assert nested_path.parent.exists()


class TestValidation:
    """Test validation functions."""
    
    def test_validate_complete_test_case(self):
        """Test validation of a complete test case."""
        steps = [
            create_test_step(1, "First step", "First result"),
            create_test_step(2, "Second step", "Second result")
        ]
        
        test_case = create_basic_test_case(
            title="Complete Test",
            description="A complete test case",
            steps=steps
        )
        
        issues = validate_test_case_completeness(test_case)
        assert issues == []  # No issues
    
    def test_validate_incomplete_test_case(self):
        """Test validation of an incomplete test case."""
        # Create test case with minimal valid structure but empty content
        dummy_step = TestStep(step_number=1, action=" ", expected_outcome=" ")  # Whitespace only
        
        test_case = TestCase(
            id="TC001",
            title="",  # Empty title
            description="",  # Empty description
            test_type=TestType.POSITIVE,
            priority=Priority.MEDIUM,
            steps=[dummy_step],  # Has step but will be caught by validation
            expected_results=[]  # No expected results
        )
        
        issues = validate_test_case_completeness(test_case)
        
        assert "Test case title is empty" in issues
        assert "Test case description is empty" in issues
        assert "Test case has no expected results" in issues
    
    def test_validate_step_numbering(self):
        """Test validation of step numbering."""
        steps = [
            TestStep(step_number=1, action="Step 1", expected_outcome="Result 1"),
            TestStep(step_number=3, action="Step 3", expected_outcome="Result 3"),  # Skip 2
            TestStep(step_number=4, action="Step 4", expected_outcome="Result 4")
        ]
        
        test_case = TestCase(
            id="TC001",
            title="Test",
            description="Test",
            test_type=TestType.POSITIVE,
            priority=Priority.MEDIUM,
            steps=steps,
            expected_results=["Result"]
        )
        
        issues = validate_test_case_completeness(test_case)
        assert "Test steps are not numbered sequentially" in issues
    
    def test_validate_empty_step_content(self):
        """Test validation of empty step content."""
        steps = [
            TestStep(step_number=1, action="", expected_outcome="Result"),  # Empty action
            TestStep(step_number=2, action="Action", expected_outcome="")   # Empty outcome
        ]
        
        test_case = TestCase(
            id="TC001",
            title="Test",
            description="Test",
            test_type=TestType.POSITIVE,
            priority=Priority.MEDIUM,
            steps=steps,
            expected_results=["Result"]
        )
        
        issues = validate_test_case_completeness(test_case)
        assert "Step 1 has empty action" in issues
        assert "Step 2 has empty expected outcome" in issues


class TestFiltering:
    """Test filtering and sorting functions."""
    
    def setup_method(self):
        """Set up test data."""
        self.test_cases = [
            create_basic_test_case("High Priority Test", "Description", 
                                 [create_test_step(1, "Action", "Result")],
                                 priority=Priority.HIGH),
            create_basic_test_case("Low Priority Test", "Description",
                                 [create_test_step(1, "Action", "Result")],
                                 priority=Priority.LOW),
            create_basic_test_case("Critical Test", "Description",
                                 [create_test_step(1, "Action", "Result")],
                                 priority=Priority.CRITICAL),
            create_basic_test_case("Negative Test", "Description",
                                 [create_test_step(1, "Action", "Result")],
                                 test_type=TestType.NEGATIVE),
            create_basic_test_case("Boundary Test", "Description",
                                 [create_test_step(1, "Action", "Result")],
                                 test_type=TestType.BOUNDARY)
        ]
    
    def test_filter_by_priority(self):
        """Test filtering test cases by priority."""
        high_priority = filter_test_cases_by_priority(self.test_cases, Priority.HIGH)
        assert len(high_priority) == 1
        assert high_priority[0].priority == Priority.HIGH
        
        critical_priority = filter_test_cases_by_priority(self.test_cases, Priority.CRITICAL)
        assert len(critical_priority) == 1
        assert critical_priority[0].priority == Priority.CRITICAL
    
    def test_filter_by_type(self):
        """Test filtering test cases by type."""
        negative_tests = filter_test_cases_by_type(self.test_cases, TestType.NEGATIVE)
        assert len(negative_tests) == 1
        assert negative_tests[0].test_type == TestType.NEGATIVE
        
        boundary_tests = filter_test_cases_by_type(self.test_cases, TestType.BOUNDARY)
        assert len(boundary_tests) == 1
        assert boundary_tests[0].test_type == TestType.BOUNDARY
    
    def test_sort_by_priority(self):
        """Test sorting test cases by priority."""
        sorted_cases = sort_test_cases_by_priority(self.test_cases)
        
        # Should be sorted: Critical, High, Medium, Low
        priorities = [tc.priority for tc in sorted_cases]
        expected_order = [Priority.CRITICAL, Priority.HIGH, Priority.MEDIUM, Priority.MEDIUM, Priority.LOW]
        assert priorities == expected_order


class TestStatistics:
    """Test statistics functions."""
    
    def test_get_test_case_statistics(self):
        """Test test case statistics calculation."""
        test_cases = [
            create_basic_test_case("Test 1", "Desc", 
                                 [create_test_step(1, "A", "R"), create_test_step(2, "B", "S")],
                                 priority=Priority.HIGH, test_type=TestType.POSITIVE),
            create_basic_test_case("Test 2", "Desc",
                                 [create_test_step(1, "A", "R")],
                                 priority=Priority.LOW, test_type=TestType.NEGATIVE)
        ]
        
        # Add estimated duration to first test case
        test_cases[0].estimated_duration = 30
        
        stats = get_test_case_statistics(test_cases)
        
        assert stats["total_count"] == 2
        assert stats["by_priority"]["high"] == 1
        assert stats["by_priority"]["low"] == 1
        assert stats["by_type"]["positive"] == 1
        assert stats["by_type"]["negative"] == 1
        assert stats["avg_steps"] == 1.5  # (2 + 1) / 2
        assert stats["total_steps"] == 3
        assert stats["total_estimated_duration"] == 30
        assert stats["with_duration_estimate"] == 1
    
    def test_empty_test_case_statistics(self):
        """Test statistics with empty test case list."""
        stats = get_test_case_statistics([])
        
        assert stats["total_count"] == 0
        assert stats["avg_steps"] == 0
        assert stats["total_estimated_duration"] == 0
    
    def test_calculate_pipeline_summary(self):
        """Test pipeline summary calculation."""
        stages = [
            create_stage_result(PipelineStage.TEST_CASES, True, "output1", 10.0),
            create_stage_result(PipelineStage.CUCUMBER_FILES, False, "output2", 15.0, ["Error"])
        ]
        
        artifacts = [
            create_file_artifact("test1.txt", "content1", PipelineStage.TEST_CASES),
            create_file_artifact("test2.feature", "content2", PipelineStage.CUCUMBER_FILES)
        ]
        
        pipeline = PipelineResult(
            success=False,
            execution_mode=ExecutionMode.AUTOMATIC,
            stages=stages,
            execution_time=25.0,
            artifacts=artifacts,
            pipeline_id="test_pipeline"
        )
        
        summary = calculate_pipeline_summary(pipeline)
        
        assert summary["pipeline_id"] == "test_pipeline"
        assert summary["overall_success"] is False
        assert summary["execution_mode"] == "automatic"
        assert summary["total_stages"] == 2
        assert summary["successful_stages"] == 1
        assert summary["failed_stages"] == 1
        assert summary["success_rate"] == 50.0
        assert summary["total_execution_time"] == 25.0
        assert summary["average_stage_duration"] == 12.5
        assert summary["total_artifacts"] == 2
        assert summary["artifacts_by_stage"]["test-cases"] == 1
        assert summary["artifacts_by_stage"]["cucumber-files"] == 1
    
    def test_merge_pipeline_results(self):
        """Test merging multiple pipeline results."""
        pipeline1 = PipelineResult(
            success=True,
            execution_mode=ExecutionMode.AUTOMATIC,
            stages=[],
            execution_time=100.0,
            artifacts=[],
            pipeline_id="p1"
        )
        
        pipeline2 = PipelineResult(
            success=False,
            execution_mode=ExecutionMode.HUMAN_IN_LOOP,
            stages=[],
            execution_time=150.0,
            artifacts=[create_file_artifact("test.txt", "content", PipelineStage.TEST_CASES)],
            pipeline_id="p2"
        )
        
        merged = merge_pipeline_results([pipeline1, pipeline2])
        
        assert merged["total_pipelines"] == 2
        assert merged["successful_pipelines"] == 1
        assert merged["failed_pipelines"] == 1
        assert merged["success_rate"] == 50.0
        assert merged["total_execution_time"] == 250.0
        assert merged["average_execution_time"] == 125.0
        assert merged["execution_modes"]["automatic"] == 1
        assert merged["execution_modes"]["human-in-loop"] == 1
        assert merged["total_artifacts"] == 1
        assert merged["average_artifacts_per_pipeline"] == 0.5
    
    def test_merge_empty_pipeline_results(self):
        """Test merging empty pipeline results."""
        merged = merge_pipeline_results([])
        assert "error" in merged
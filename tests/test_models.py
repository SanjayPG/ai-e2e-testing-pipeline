"""Tests for core data models."""

import json
from datetime import datetime
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.core.models import (
    AnalysisResult,
    ConversationMessage,
    CoverageAnalysis,
    CucumberFile,
    CucumberScenario,
    ExecutionMode,
    ExecutionResult,
    FileArtifact,
    JavaScriptFile,
    LLMConfig,
    PipelineResult,
    PipelineStage,
    Priority,
    RequirementGap,
    ReviewDecision,
    ReviewResult,
    SeverityLevel,
    StageResult,
    TestCase,
    TestStep,
    TestType,
    ValidationResult,
)


class TestEnums:
    """Test enum values."""
    
    def test_execution_mode_values(self):
        """Test ExecutionMode enum values."""
        assert ExecutionMode.AUTOMATIC == "automatic"
        assert ExecutionMode.HUMAN_IN_LOOP == "human-in-loop"
    
    def test_pipeline_stage_values(self):
        """Test PipelineStage enum values."""
        assert PipelineStage.REQUIREMENTS_ANALYSIS == "requirements-analysis"
        assert PipelineStage.TEST_CASES == "test-cases"
        assert PipelineStage.CUCUMBER_FILES == "cucumber-files"
        assert PipelineStage.JAVASCRIPT_FILES == "javascript-files"
        assert PipelineStage.EXECUTION == "execution"
    
    def test_review_decision_values(self):
        """Test ReviewDecision enum values."""
        assert ReviewDecision.APPROVE == "approve"
        assert ReviewDecision.MODIFY == "modify"
        assert ReviewDecision.REGENERATE == "regenerate"
        assert ReviewDecision.DOWNLOAD == "download"


class TestTestStep:
    """Test TestStep model."""
    
    def test_valid_test_step(self):
        """Test creating a valid test step."""
        step = TestStep(
            step_number=1,
            action="Click login button",
            expected_outcome="Login form appears"
        )
        
        assert step.step_number == 1
        assert step.action == "Click login button"
        assert step.expected_outcome == "Login form appears"
        assert step.data is None
        assert step.notes is None
    
    def test_test_step_with_data(self):
        """Test test step with data."""
        step = TestStep(
            step_number=2,
            action="Enter credentials",
            data={"username": "test@example.com", "password": "password123"},
            expected_outcome="Credentials accepted",
            notes="Use valid test credentials"
        )
        
        assert step.data == {"username": "test@example.com", "password": "password123"}
        assert step.notes == "Use valid test credentials"
    
    def test_invalid_step_number(self):
        """Test invalid step number validation."""
        with pytest.raises(ValidationError):
            TestStep(
                step_number=0,
                action="Invalid step",
                expected_outcome="Should fail"
            )
        
        with pytest.raises(ValidationError):
            TestStep(
                step_number=-1,
                action="Invalid step",
                expected_outcome="Should fail"
            )


class TestTestCase:
    """Test TestCase model."""
    
    def test_valid_test_case(self):
        """Test creating a valid test case."""
        steps = [
            TestStep(step_number=1, action="Open app", expected_outcome="App opens"),
            TestStep(step_number=2, action="Click login", expected_outcome="Login form appears")
        ]
        
        test_case = TestCase(
            id="TC001",
            title="User Login Test",
            description="Test user login functionality",
            test_type=TestType.POSITIVE,
            priority=Priority.HIGH,
            steps=steps,
            expected_results=["User successfully logs in"]
        )
        
        assert test_case.id == "TC001"
        assert test_case.title == "User Login Test"
        assert test_case.test_type == TestType.POSITIVE
        assert test_case.priority == Priority.HIGH
        assert len(test_case.steps) == 2
        assert len(test_case.expected_results) == 1
        assert isinstance(test_case.created_at, datetime)
    
    def test_test_case_with_optional_fields(self):
        """Test test case with optional fields."""
        steps = [TestStep(step_number=1, action="Test", expected_outcome="Result")]
        
        test_case = TestCase(
            id="TC002",
            title="Test with extras",
            description="Test with optional fields",
            test_type=TestType.NEGATIVE,
            priority=Priority.MEDIUM,
            steps=steps,
            expected_results=["Expected result"],
            preconditions=["User is logged out"],
            tags=["login", "negative"],
            estimated_duration=15,
            automation_notes="Use headless browser"
        )
        
        assert test_case.preconditions == ["User is logged out"]
        assert test_case.tags == ["login", "negative"]
        assert test_case.estimated_duration == 15
        assert test_case.automation_notes == "Use headless browser"
    
    def test_empty_id_validation(self):
        """Test empty ID validation."""
        steps = [TestStep(step_number=1, action="Test", expected_outcome="Result")]
        
        with pytest.raises(ValidationError):
            TestCase(
                id="",
                title="Test",
                description="Test",
                test_type=TestType.POSITIVE,
                priority=Priority.LOW,
                steps=steps,
                expected_results=["Result"]
            )
    
    def test_empty_steps_validation(self):
        """Test empty steps validation."""
        with pytest.raises(ValidationError):
            TestCase(
                id="TC003",
                title="Test",
                description="Test",
                test_type=TestType.POSITIVE,
                priority=Priority.LOW,
                steps=[],
                expected_results=["Result"]
            )


class TestCucumberModels:
    """Test Cucumber-related models."""
    
    def test_cucumber_scenario(self):
        """Test CucumberScenario model."""
        scenario = CucumberScenario(
            name="User login",
            given=["I am on the login page"],
            when=["I enter valid credentials", "I click login"],
            then=["I should be logged in", "I should see the dashboard"]
        )
        
        assert scenario.name == "User login"
        assert len(scenario.given) == 1
        assert len(scenario.when) == 2
        assert len(scenario.then) == 2
        assert scenario.tags == []
    
    def test_cucumber_scenario_with_tags(self):
        """Test scenario with tags and examples."""
        scenario = CucumberScenario(
            name="Login with different users",
            given=["I am on the login page"],
            when=["I enter <username> and <password>"],
            then=["I should see <result>"],
            tags=["@login", "@parameterized"],
            examples={
                "username": ["user1", "user2"],
                "password": ["pass1", "pass2"],
                "result": ["dashboard", "error"]
            }
        )
        
        assert scenario.tags == ["@login", "@parameterized"]
        assert scenario.examples is not None
        assert len(scenario.examples["username"]) == 2
    
    def test_cucumber_file(self):
        """Test CucumberFile model."""
        scenarios = [
            CucumberScenario(
                name="Test scenario",
                given=["Given step"],
                when=["When step"],
                then=["Then step"]
            )
        ]
        
        cucumber_file = CucumberFile(
            filename="login.feature",
            feature="User login functionality",
            scenarios=scenarios
        )
        
        assert cucumber_file.filename == "login.feature"
        assert cucumber_file.feature == "User login functionality"
        assert len(cucumber_file.scenarios) == 1
        assert isinstance(cucumber_file.created_at, datetime)
    
    def test_cucumber_file_auto_extension(self):
        """Test automatic .feature extension."""
        scenarios = [
            CucumberScenario(
                name="Test",
                given=["Given"],
                when=["When"],
                then=["Then"]
            )
        ]
        
        cucumber_file = CucumberFile(
            filename="test",  # No extension
            feature="Test feature",
            scenarios=scenarios
        )
        
        assert cucumber_file.filename == "test.feature"
    
    def test_empty_scenarios_validation(self):
        """Test empty scenarios validation."""
        with pytest.raises(ValidationError):
            CucumberFile(
                filename="empty.feature",
                feature="Empty feature",
                scenarios=[]
            )


class TestJavaScriptFile:
    """Test JavaScriptFile model."""
    
    def test_valid_javascript_file(self):
        """Test creating a valid JavaScript file."""
        js_file = JavaScriptFile(
            filename="login.spec.js",
            content="test('login test', async () => { /* test code */ });",
            dependencies=["@playwright/test"],
            test_framework="playwright"
        )
        
        assert js_file.filename == "login.spec.js"
        assert "test('login test'" in js_file.content
        assert js_file.dependencies == ["@playwright/test"]
        assert js_file.test_framework == "playwright"
        assert isinstance(js_file.created_at, datetime)
    
    def test_auto_extension(self):
        """Test automatic .spec.js extension."""
        js_file = JavaScriptFile(
            filename="test",  # No extension
            content="test code"
        )
        
        assert js_file.filename == "test.spec.js"
    
    def test_empty_content_validation(self):
        """Test empty content validation."""
        with pytest.raises(ValidationError):
            JavaScriptFile(
                filename="empty.js",
                content=""
            )


class TestAnalysisModels:
    """Test analysis and review models."""
    
    def test_requirement_gap(self):
        """Test RequirementGap model."""
        gap = RequirementGap(
            requirement_id="REQ001",
            description="Missing error handling test",
            severity=SeverityLevel.HIGH,
            suggested_test_cases=["TC_ERROR_001", "TC_ERROR_002"],
            impact="Could miss critical error scenarios"
        )
        
        assert gap.requirement_id == "REQ001"
        assert gap.description == "Missing error handling test"
        assert gap.severity == SeverityLevel.HIGH
        assert len(gap.suggested_test_cases) == 2
        assert gap.impact == "Could miss critical error scenarios"
    
    def test_coverage_analysis(self):
        """Test CoverageAnalysis model."""
        gaps = [
            RequirementGap(
                requirement_id="REQ001",
                description="Gap 1",
                severity=SeverityLevel.MEDIUM
            )
        ]
        
        coverage = CoverageAnalysis(
            total_requirements=10,
            covered_requirements=8,
            coverage_percentage=80.0,
            uncovered_requirements=["REQ009", "REQ010"],
            quality_score=85.5,
            gaps=gaps
        )
        
        assert coverage.total_requirements == 10
        assert coverage.covered_requirements == 8
        assert coverage.coverage_percentage == 80.0
        assert len(coverage.uncovered_requirements) == 2
        assert coverage.quality_score == 85.5
        assert len(coverage.gaps) == 1
    
    def test_coverage_percentage_validation(self):
        """Test coverage percentage validation."""
        with pytest.raises(ValidationError):
            CoverageAnalysis(
                total_requirements=10,
                covered_requirements=5,
                coverage_percentage=150.0,  # Invalid
                quality_score=50.0
            )
    
    def test_covered_exceeds_total_validation(self):
        """Test covered requirements validation."""
        with pytest.raises(ValidationError):
            CoverageAnalysis(
                total_requirements=5,
                covered_requirements=10,  # Exceeds total
                coverage_percentage=100.0,
                quality_score=50.0
            )
    
    def test_review_result(self):
        """Test ReviewResult model."""
        coverage = CoverageAnalysis(
            total_requirements=5,
            covered_requirements=4,
            coverage_percentage=80.0,
            quality_score=75.0
        )
        
        review = ReviewResult(
            approved=True,
            score=85.0,
            suggestions=["Add more edge cases", "Improve test data"],
            coverage_analysis=coverage,
            reviewer_notes="Good overall coverage"
        )
        
        assert review.approved is True
        assert review.score == 85.0
        assert len(review.suggestions) == 2
        assert review.coverage_analysis.coverage_percentage == 80.0
        assert review.reviewer_notes == "Good overall coverage"
        assert isinstance(review.reviewed_at, datetime)


class TestExecutionModels:
    """Test execution-related models."""
    
    def test_execution_result(self):
        """Test ExecutionResult model."""
        result = ExecutionResult(
            success=True,
            total_tests=10,
            passed_tests=8,
            failed_tests=2,
            execution_time=45.5,
            test_results=[
                {"name": "test1", "status": "passed"},
                {"name": "test2", "status": "failed"}
            ],
            error_details=["Test2 failed due to timeout"],
            report_path="/path/to/report.html"
        )
        
        assert result.success is True
        assert result.total_tests == 10
        assert result.passed_tests == 8
        assert result.failed_tests == 2
        assert result.execution_time == 45.5
        assert len(result.test_results) == 2
        assert len(result.error_details) == 1
        assert result.report_path == "/path/to/report.html"
        assert isinstance(result.executed_at, datetime)
    
    def test_negative_test_counts_validation(self):
        """Test negative test counts validation."""
        with pytest.raises(ValidationError):
            ExecutionResult(
                success=False,
                total_tests=5,
                passed_tests=-1,  # Invalid
                failed_tests=2,
                execution_time=10.0
            )
    
    def test_stage_result(self):
        """Test StageResult model."""
        stage = StageResult(
            stage=PipelineStage.TEST_CASES,
            success=True,
            output={"test_cases": ["TC001", "TC002"]},
            duration=30.5
        )
        
        assert stage.stage == PipelineStage.TEST_CASES
        assert stage.success is True
        assert stage.output["test_cases"] == ["TC001", "TC002"]
        assert stage.duration == 30.5
        assert isinstance(stage.started_at, datetime)
    
    def test_file_artifact(self):
        """Test FileArtifact model."""
        artifact = FileArtifact(
            name="test_cases.txt",
            type="txt",
            content="Test case content",
            stage=PipelineStage.TEST_CASES,
            size=100,
            path="/tmp/test_cases.txt"
        )
        
        assert artifact.name == "test_cases.txt"
        assert artifact.type == "txt"
        assert artifact.content == "Test case content"
        assert artifact.stage == PipelineStage.TEST_CASES
        assert artifact.size == 100
        assert artifact.path == "/tmp/test_cases.txt"
        assert isinstance(artifact.timestamp, datetime)
    
    def test_pipeline_result(self):
        """Test PipelineResult model."""
        stages = [
            StageResult(
                stage=PipelineStage.TEST_CASES,
                success=True,
                output="Test cases generated",
                duration=20.0
            )
        ]
        
        artifacts = [
            FileArtifact(
                name="output.txt",
                type="txt",
                content="content",
                stage=PipelineStage.TEST_CASES,
                size=50
            )
        ]
        
        pipeline = PipelineResult(
            success=True,
            execution_mode=ExecutionMode.AUTOMATIC,
            stages=stages,
            execution_time=120.5,
            artifacts=artifacts,
            pipeline_id="pipeline_123"
        )
        
        assert pipeline.success is True
        assert pipeline.execution_mode == ExecutionMode.AUTOMATIC
        assert len(pipeline.stages) == 1
        assert pipeline.execution_time == 120.5
        assert len(pipeline.artifacts) == 1
        assert pipeline.pipeline_id == "pipeline_123"
        assert isinstance(pipeline.started_at, datetime)


class TestConfigurationModels:
    """Test configuration models."""
    
    def test_llm_config(self):
        """Test LLMConfig model."""
        config = LLMConfig(
            model="gpt-4o-mini",
            api_key="sk-test123",
            temperature=0.7,
            max_tokens=2000,
            timeout=60
        )
        
        assert config.model == "gpt-4o-mini"
        assert config.api_key == "sk-test123"
        assert config.temperature == 0.7
        assert config.max_tokens == 2000
        assert config.timeout == 60
    
    def test_llm_config_validation(self):
        """Test LLM config validation."""
        # Invalid temperature
        with pytest.raises(ValidationError):
            LLMConfig(
                model="gpt-4",
                temperature=3.0  # Too high
            )
        
        # Invalid max_tokens
        with pytest.raises(ValidationError):
            LLMConfig(
                model="gpt-4",
                max_tokens=0  # Too low
            )
    
    def test_conversation_message(self):
        """Test ConversationMessage model."""
        message = ConversationMessage(
            role="user",
            content="Hello, how are you?",
            name="TestUser",
            metadata={"source": "test"}
        )
        
        assert message.role == "user"
        assert message.content == "Hello, how are you?"
        assert message.name == "TestUser"
        assert message.metadata == {"source": "test"}
        assert isinstance(message.timestamp, datetime)
    
    def test_conversation_message_validation(self):
        """Test conversation message validation."""
        # Invalid role
        with pytest.raises(ValidationError):
            ConversationMessage(
                role="invalid",
                content="Test message"
            )
        
        # Empty content
        with pytest.raises(ValidationError):
            ConversationMessage(
                role="user",
                content=""
            )


class TestModelSerialization:
    """Test model serialization and deserialization."""
    
    def test_test_case_serialization(self):
        """Test TestCase JSON serialization."""
        steps = [
            TestStep(step_number=1, action="Test action", expected_outcome="Expected result")
        ]
        
        test_case = TestCase(
            id="TC001",
            title="Test Case",
            description="Test description",
            test_type=TestType.POSITIVE,
            priority=Priority.HIGH,
            steps=steps,
            expected_results=["Result"]
        )
        
        # Serialize to JSON
        json_data = test_case.model_dump()
        assert json_data["id"] == "TC001"
        assert json_data["test_type"] == "positive"
        assert json_data["priority"] == "high"
        
        # Deserialize from JSON
        restored = TestCase.model_validate(json_data)
        assert restored.id == test_case.id
        assert restored.test_type == test_case.test_type
        assert restored.priority == test_case.priority
    
    def test_pipeline_result_serialization(self):
        """Test PipelineResult serialization with complex nested data."""
        stage = StageResult(
            stage=PipelineStage.EXECUTION,
            success=True,
            output={"status": "completed"},
            duration=45.0
        )
        
        pipeline = PipelineResult(
            success=True,
            execution_mode=ExecutionMode.AUTOMATIC,
            stages=[stage],
            execution_time=100.0,
            pipeline_id="test_pipeline"
        )
        
        # Serialize and deserialize
        json_data = pipeline.model_dump()
        restored = PipelineResult.model_validate(json_data)
        
        assert restored.success == pipeline.success
        assert restored.execution_mode == pipeline.execution_mode
        assert len(restored.stages) == 1
        assert restored.stages[0].stage == PipelineStage.EXECUTION
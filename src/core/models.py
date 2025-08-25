"""Core data models for the E2E Testing Flow application."""

from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from pydantic import BaseModel, Field, field_validator


# Enums
class ExecutionMode(str, Enum):
    """Execution mode for the pipeline."""
    AUTOMATIC = "automatic"
    HUMAN_IN_LOOP = "human-in-loop"
    DIRECT = "direct"
    MCP = "mcp"


class PipelineStage(str, Enum):
    """Pipeline stages."""
    REQUIREMENTS_ANALYSIS = "requirements-analysis"
    TEST_CASES = "test-cases"
    CUCUMBER_FILES = "cucumber-files"
    JAVASCRIPT_FILES = "javascript-files"
    EXECUTION = "execution"


class ReviewDecision(str, Enum):
    """Review decision options."""
    APPROVE = "approve"
    REJECT = "reject"
    MODIFY = "modify"
    REGENERATE = "regenerate"
    DOWNLOAD = "download"


class Priority(str, Enum):
    """Test case priority levels."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class TestType(str, Enum):
    """Test case types."""
    POSITIVE = "positive"
    NEGATIVE = "negative"
    BOUNDARY = "boundary"
    EDGE_CASE = "edge-case"
    INTEGRATION = "integration"
    SMOKE = "smoke"


class SeverityLevel(str, Enum):
    """Severity levels for requirement gaps."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


# Core Data Models
class TestStep(BaseModel):
    """Individual test step within a test case."""
    
    step_number: int = Field(description="Step number in sequence")
    action: str = Field(description="Action to perform")
    data: Optional[Dict[str, Any]] = Field(default=None, description="Test data for this step")
    expected_outcome: str = Field(description="Expected outcome of this step")
    notes: Optional[str] = Field(default=None, description="Additional notes for this step")
    
    @field_validator("step_number")
    @classmethod
    def validate_step_number(cls, v):
        """Validate step number is positive."""
        if v <= 0:
            raise ValueError("Step number must be positive")
        return v


class TestCase(BaseModel):
    """Test case model."""
    
    id: str = Field(description="Unique test case identifier")
    title: str = Field(description="Test case title")
    description: str = Field(description="Detailed test case description")
    test_type: TestType = Field(description="Type of test case")
    priority: Priority = Field(description="Test case priority")
    preconditions: List[str] = Field(default_factory=list, description="Prerequisites for the test")
    steps: List[TestStep] = Field(description="Test steps to execute")
    expected_results: List[str] = Field(description="Expected results")
    tags: List[str] = Field(default_factory=list, description="Test case tags")
    estimated_duration: Optional[int] = Field(default=None, description="Estimated duration in minutes")
    automation_notes: Optional[str] = Field(default=None, description="Notes for automation")
    created_at: datetime = Field(default_factory=datetime.now, description="Creation timestamp")
    updated_at: Optional[datetime] = Field(default=None, description="Last update timestamp")
    
    @field_validator("id")
    @classmethod
    def validate_id(cls, v):
        """Validate test case ID format."""
        if not v or not v.strip():
            raise ValueError("Test case ID cannot be empty")
        return v.strip()
    
    @field_validator("steps")
    @classmethod
    def validate_steps(cls, v):
        """Validate test steps are not empty."""
        if not v:
            raise ValueError("Test case must have at least one step")
        return v


class CucumberScenario(BaseModel):
    """Cucumber scenario model."""
    
    name: str = Field(description="Scenario name")
    given: List[str] = Field(description="Given statements")
    when: List[str] = Field(description="When statements")
    then: List[str] = Field(description="Then statements")
    tags: List[str] = Field(default_factory=list, description="Scenario tags")
    background: Optional[str] = Field(default=None, description="Background steps")
    examples: Optional[Dict[str, List[str]]] = Field(default=None, description="Scenario outline examples")
    
    @field_validator("name")
    @classmethod
    def validate_name(cls, v):
        """Validate scenario name is not empty."""
        if not v or not v.strip():
            raise ValueError("Scenario name cannot be empty")
        return v.strip()


class CucumberFile(BaseModel):
    """Cucumber feature file model."""
    
    feature_name: str = Field(description="Feature name")
    feature_description: str = Field(description="Feature description")
    background: str = Field(default="", description="Background steps")
    scenarios: List[Dict[str, Any]] = Field(description="Feature scenarios")
    tags: List[str] = Field(default_factory=list, description="Feature tags")
    gherkin_content: str = Field(description="Complete Gherkin content")
    created_at: datetime = Field(default_factory=datetime.now, description="Creation timestamp")
    
    @field_validator("feature_name")
    @classmethod
    def validate_feature_name(cls, v):
        """Validate feature name is not empty."""
        if not v or not v.strip():
            raise ValueError("Feature name cannot be empty")
        return v.strip()
    
    @field_validator("scenarios")
    @classmethod
    def validate_scenarios(cls, v):
        """Validate feature has at least one scenario."""
        if not v:
            raise ValueError("Feature must have at least one scenario")
        return v


class TestSuite(BaseModel):
    """Test suite model for organizing test cases."""
    
    name: str = Field(description="Test suite name")
    description: str = Field(description="Test suite description")
    test_groups: List[Dict[str, Any]] = Field(description="Test groups within the suite")
    execution_strategy: str = Field(description="Execution strategy")
    estimated_execution_time: int = Field(description="Estimated execution time in minutes")
    dependencies: List[str] = Field(default_factory=list, description="External dependencies")
    setup_requirements: List[str] = Field(default_factory=list, description="Setup requirements")
    created_at: datetime = Field(default_factory=datetime.now, description="Creation timestamp")
    
    @field_validator("name")
    @classmethod
    def validate_name(cls, v):
        """Validate test suite name is not empty."""
        if not v or not v.strip():
            raise ValueError("Test suite name cannot be empty")
        return v.strip()
    
    @field_validator("estimated_execution_time")
    @classmethod
    def validate_execution_time(cls, v):
        """Validate execution time is non-negative."""
        if v < 0:
            raise ValueError("Execution time must be non-negative")
        return v


class JavaScriptFile(BaseModel):
    """JavaScript test file model."""
    
    filename: str = Field(description="JavaScript file name")
    code: str = Field(description="JavaScript test code content")
    page_objects: List[Dict[str, str]] = Field(default_factory=list, description="Page object files")
    helpers: Dict[str, str] = Field(default_factory=dict, description="Helper functions file")
    package_json: Dict[str, Any] = Field(default_factory=dict, description="Package.json dependencies")
    explanation: str = Field(default="", description="Explanation of the implementation")
    optimization_details: List[Dict[str, str]] = Field(default_factory=list, description="Optimization details")
    fixes_applied: List[Dict[str, str]] = Field(default_factory=list, description="Fixes applied to the code")
    created_at: datetime = Field(default_factory=datetime.now, description="Creation timestamp")
    
    @field_validator("filename")
    @classmethod
    def validate_filename(cls, v):
        """Validate filename has .js or .spec.js extension."""
        if not (v.endswith('.js') or v.endswith('.spec.js')):
            v = f"{v}.spec.js"
        return v
    
    @field_validator("code")
    @classmethod
    def validate_code(cls, v):
        """Validate code is not empty."""
        if not v or not v.strip():
            raise ValueError("JavaScript code cannot be empty")
        return v


class RequirementGap(BaseModel):
    """Requirement gap identified during review."""
    
    requirement_id: str = Field(description="Related requirement identifier")
    description: str = Field(description="Gap description")
    severity: SeverityLevel = Field(description="Gap severity level")
    suggested_test_cases: List[str] = Field(default_factory=list, description="Suggested test cases to fill gap")
    impact: Optional[str] = Field(default=None, description="Impact of this gap")
    
    @field_validator("description")
    @classmethod
    def validate_description(cls, v):
        """Validate description is not empty."""
        if not v or not v.strip():
            raise ValueError("Gap description cannot be empty")
        return v.strip()


class CoverageAnalysis(BaseModel):
    """Test coverage analysis results."""
    
    overall_coverage_percentage: int = Field(description="Overall coverage percentage (0-100)")
    functional_coverage_percentage: int = Field(description="Functional coverage percentage (0-100)")
    negative_scenario_coverage_percentage: int = Field(description="Negative scenario coverage percentage (0-100)")
    edge_case_coverage_percentage: int = Field(description="Edge case coverage percentage (0-100)")
    covered_requirements: List[str] = Field(default_factory=list, description="Covered requirements")
    uncovered_requirements: List[str] = Field(default_factory=list, description="Uncovered requirements")
    partially_covered_requirements: List[str] = Field(default_factory=list, description="Partially covered requirements")
    coverage_by_requirement: List[Dict[str, Any]] = Field(default_factory=list, description="Coverage by requirement")
    coverage_gaps: List[str] = Field(default_factory=list, description="Coverage gaps")
    recommended_additional_test_cases: List[Dict[str, Any]] = Field(default_factory=list, description="Recommended additional test cases")
    analyzed_at: datetime = Field(default_factory=datetime.now, description="Analysis timestamp")
    
    @field_validator("overall_coverage_percentage", "functional_coverage_percentage", "negative_scenario_coverage_percentage", "edge_case_coverage_percentage")
    @classmethod
    def validate_percentage(cls, v):
        """Validate percentage is between 0 and 100."""
        if not 0 <= v <= 100:
            raise ValueError("Percentage must be between 0 and 100")
        return v


class ReviewResult(BaseModel):
    """Review result from test case reviewer."""
    
    overall_quality_score: int = Field(description="Overall quality score (0-100)")
    coverage_score: int = Field(description="Coverage score (0-100)")
    clarity_score: int = Field(description="Clarity score (0-100)")
    completeness_score: int = Field(description="Completeness score (0-100)")
    strengths: List[str] = Field(default_factory=list, description="Identified strengths")
    weaknesses: List[str] = Field(default_factory=list, description="Identified weaknesses")
    gaps: List[str] = Field(default_factory=list, description="Identified gaps")
    redundancies: List[str] = Field(default_factory=list, description="Identified redundancies")
    improvement_suggestions: List[str] = Field(default_factory=list, description="Improvement suggestions")
    test_case_feedback: List[Dict[str, Any]] = Field(default_factory=list, description="Individual test case feedback")
    priority_recommendations: List[str] = Field(default_factory=list, description="Priority recommendations")
    reviewed_at: datetime = Field(default_factory=datetime.now, description="Review timestamp")
    
    @field_validator("overall_quality_score", "coverage_score", "clarity_score", "completeness_score")
    @classmethod
    def validate_scores(cls, v):
        """Validate scores are between 0 and 100."""
        if not 0 <= v <= 100:
            raise ValueError("Score must be between 0 and 100")
        return v


class ExecutionResult(BaseModel):
    """Test execution result."""
    
    success: bool = Field(description="Whether execution was successful")
    total_tests: int = Field(description="Total number of tests")
    passed_tests: int = Field(description="Number of passed tests")
    failed_tests: int = Field(description="Number of failed tests")
    skipped_tests: int = Field(default=0, description="Number of skipped tests")
    execution_time: float = Field(description="Total execution time in seconds")
    test_results: List[Dict[str, Any]] = Field(default_factory=list, description="Individual test results")
    error_details: List[str] = Field(default_factory=list, description="Error details if any")
    screenshots: List[str] = Field(default_factory=list, description="Screenshot file paths")
    logs: List[str] = Field(default_factory=list, description="Execution logs")
    report_path: Optional[str] = Field(default=None, description="Path to generated report")
    executed_at: datetime = Field(default_factory=datetime.now, description="Execution timestamp")
    
    @field_validator("passed_tests", "failed_tests", "skipped_tests")
    @classmethod
    def validate_test_counts(cls, v):
        """Validate test counts are non-negative."""
        if v < 0:
            raise ValueError("Test counts must be non-negative")
        return v
    
    @field_validator("execution_time")
    @classmethod
    def validate_execution_time(cls, v):
        """Validate execution time is non-negative."""
        if v < 0:
            raise ValueError("Execution time must be non-negative")
        return v


class TestExecutionResult(BaseModel):
    """Detailed test execution result from Test Executor Agent."""
    
    success: bool = Field(description="Whether execution was successful")
    total_tests: int = Field(description="Total number of tests")
    passed_tests: int = Field(description="Number of passed tests")
    failed_tests: int = Field(description="Number of failed tests")
    skipped_tests: int = Field(default=0, description="Number of skipped tests")
    execution_time: float = Field(description="Total execution time in seconds")
    test_results: List[Dict[str, Any]] = Field(default_factory=list, description="Individual test results")
    failed_test_details: List[Dict[str, Any]] = Field(default_factory=list, description="Details of failed tests")
    error_message: Optional[str] = Field(default=None, description="Error message if execution failed")
    stdout: Optional[str] = Field(default=None, description="Standard output from test execution")
    stderr: Optional[str] = Field(default=None, description="Standard error from test execution")
    return_code: int = Field(default=0, description="Process return code")
    config_used: Dict[str, Any] = Field(default_factory=dict, description="Configuration used for execution")
    execution_mode: ExecutionMode = Field(default=ExecutionMode.DIRECT, description="Execution mode used")
    executed_at: datetime = Field(default_factory=datetime.now, description="Execution timestamp")
    
    @field_validator("passed_tests", "failed_tests", "skipped_tests", "total_tests")
    @classmethod
    def validate_test_counts(cls, v):
        """Validate test counts are non-negative."""
        if v < 0:
            raise ValueError("Test counts must be non-negative")
        return v
    
    @field_validator("execution_time")
    @classmethod
    def validate_execution_time(cls, v):
        """Validate execution time is non-negative."""
        if v < 0:
            raise ValueError("Execution time must be non-negative")
        return v


class StageResult(BaseModel):
    """Result from a pipeline stage."""
    
    stage: PipelineStage = Field(description="Pipeline stage")
    success: bool = Field(description="Whether stage was successful")
    output: Any = Field(description="Stage output")
    errors: List[str] = Field(default_factory=list, description="Stage errors")
    duration: float = Field(description="Stage duration in seconds")
    started_at: datetime = Field(default_factory=datetime.now, description="Stage start time")
    completed_at: Optional[datetime] = Field(default=None, description="Stage completion time")
    
    @field_validator("duration")
    @classmethod
    def validate_duration(cls, v):
        """Validate duration is non-negative."""
        if v < 0:
            raise ValueError("Duration must be non-negative")
        return v


class FileArtifact(BaseModel):
    """File artifact generated during pipeline execution."""
    
    name: str = Field(description="File name")
    type: str = Field(description="File type/extension")
    content: Union[str, bytes] = Field(description="File content")
    stage: PipelineStage = Field(description="Stage that generated this file")
    timestamp: datetime = Field(default_factory=datetime.now, description="Creation timestamp")
    size: int = Field(description="File size in bytes")
    path: Optional[str] = Field(default=None, description="File system path")
    
    @field_validator("name")
    @classmethod
    def validate_name(cls, v):
        """Validate file name is not empty."""
        if not v or not v.strip():
            raise ValueError("File name cannot be empty")
        return v.strip()
    
    @field_validator("size")
    @classmethod
    def validate_size(cls, v):
        """Validate file size is non-negative."""
        if v < 0:
            raise ValueError("File size must be non-negative")
        return v


class PipelineResult(BaseModel):
    """Complete pipeline execution result."""
    
    success: bool = Field(description="Whether pipeline was successful")
    execution_mode: ExecutionMode = Field(description="Execution mode used")
    stages: List[StageResult] = Field(description="Results from each stage")
    execution_time: float = Field(description="Total pipeline execution time")
    artifacts: List[FileArtifact] = Field(default_factory=list, description="Generated artifacts")
    final_result: Optional[ExecutionResult] = Field(default=None, description="Final test execution result")
    pipeline_id: str = Field(description="Unique pipeline execution ID")
    started_at: datetime = Field(default_factory=datetime.now, description="Pipeline start time")
    completed_at: Optional[datetime] = Field(default=None, description="Pipeline completion time")
    
    @field_validator("execution_time")
    @classmethod
    def validate_execution_time(cls, v):
        """Validate execution time is non-negative."""
        if v < 0:
            raise ValueError("Execution time must be non-negative")
        return v
    
    @field_validator("pipeline_id")
    @classmethod
    def validate_pipeline_id(cls, v):
        """Validate pipeline ID is not empty."""
        if not v or not v.strip():
            raise ValueError("Pipeline ID cannot be empty")
        return v.strip()


# Analysis and Validation Models
class AnalysisResult(BaseModel):
    """Requirements analysis result."""
    
    requirements_count: int = Field(description="Number of requirements identified")
    complexity_score: float = Field(description="Complexity score (0-100)")
    estimated_test_cases: int = Field(description="Estimated number of test cases needed")
    key_features: List[str] = Field(default_factory=list, description="Key features identified")
    risk_areas: List[str] = Field(default_factory=list, description="High-risk areas identified")
    recommendations: List[str] = Field(default_factory=list, description="Analysis recommendations")
    analyzed_at: datetime = Field(default_factory=datetime.now, description="Analysis timestamp")
    
    @field_validator("complexity_score")
    @classmethod
    def validate_complexity_score(cls, v):
        """Validate complexity score is between 0 and 100."""
        if not 0 <= v <= 100:
            raise ValueError("Complexity score must be between 0 and 100")
        return v
    
    @field_validator("requirements_count", "estimated_test_cases")
    @classmethod
    def validate_counts(cls, v):
        """Validate counts are non-negative."""
        if v < 0:
            raise ValueError("Counts must be non-negative")
        return v


class ValidationResult(BaseModel):
    """Validation result for various inputs."""
    
    valid: bool = Field(description="Whether validation passed")
    errors: List[str] = Field(default_factory=list, description="Validation errors")
    warnings: List[str] = Field(default_factory=list, description="Validation warnings")
    suggestions: List[str] = Field(default_factory=list, description="Improvement suggestions")
    validated_at: datetime = Field(default_factory=datetime.now, description="Validation timestamp")


# Pipeline Configuration Models
class PipelineConfig(BaseModel):
    """Pipeline configuration with loop prevention settings."""
    
    max_review_iterations_auto: int = Field(default=3, description="Maximum review iterations in automatic mode")
    max_review_iterations_human: int = Field(default=5, description="Maximum review iterations in human-in-loop mode")
    max_conversation_rounds: int = Field(default=15, description="Maximum AutoGen conversation rounds")
    min_coverage_score: int = Field(default=70, description="Minimum coverage score for auto-approval")
    min_quality_score: int = Field(default=75, description="Minimum quality score for auto-approval")
    min_completeness_score: int = Field(default=80, description="Minimum completeness score for auto-approval")
    quality_improvement_threshold: float = Field(default=5.0, description="Minimum improvement to continue iterations")
    
    @field_validator("max_review_iterations_auto", "max_review_iterations_human", "max_conversation_rounds")
    @classmethod
    def validate_positive_iterations(cls, v):
        """Validate iteration counts are positive."""
        if v <= 0:
            raise ValueError("Iteration counts must be positive")
        return v
    
    @field_validator("min_coverage_score", "min_quality_score", "min_completeness_score")
    @classmethod
    def validate_score_thresholds(cls, v):
        """Validate score thresholds are between 0 and 100."""
        if not 0 <= v <= 100:
            raise ValueError("Score thresholds must be between 0 and 100")
        return v


class PipelineState(BaseModel):
    """Pipeline execution state with iteration tracking."""
    
    current_iteration: int = Field(default=0, description="Current iteration number")
    max_iterations: int = Field(description="Maximum allowed iterations")
    stage: PipelineStage = Field(description="Current pipeline stage")
    review_history: List[Dict[str, Any]] = Field(default_factory=list, description="History of review results")
    quality_trend: List[float] = Field(default_factory=list, description="Quality score trend")
    termination_reason: Optional[str] = Field(default=None, description="Reason for termination")
    force_continue: bool = Field(default=False, description="Force continue flag")
    last_improvement: float = Field(default=0.0, description="Last quality improvement")
    
    @field_validator("current_iteration", "max_iterations")
    @classmethod
    def validate_iterations(cls, v):
        """Validate iteration counts are non-negative."""
        if v < 0:
            raise ValueError("Iteration counts must be non-negative")
        return v
    
    def can_continue(self) -> bool:
        """Check if pipeline can continue iterating."""
        if self.force_continue:
            return True
        if self.current_iteration >= self.max_iterations:
            return False
        return True
    
    def should_auto_approve(self, review_result: 'ReviewResult', config: PipelineConfig) -> bool:
        """Check if review result meets auto-approval criteria."""
        return (
            review_result.coverage_score >= config.min_coverage_score and
            review_result.overall_quality_score >= config.min_quality_score and
            review_result.completeness_score >= config.min_completeness_score
        )
    
    def add_review_result(self, review_result: 'ReviewResult') -> None:
        """Add review result to history and update trends."""
        self.review_history.append({
            "iteration": self.current_iteration,
            "overall_quality_score": review_result.overall_quality_score,
            "coverage_score": review_result.coverage_score,
            "completeness_score": review_result.completeness_score,
            "timestamp": datetime.now()
        })
        
        self.quality_trend.append(review_result.overall_quality_score)
        
        # Calculate improvement
        if len(self.quality_trend) > 1:
            self.last_improvement = self.quality_trend[-1] - self.quality_trend[-2]
    
    def is_quality_improving(self, threshold: float = 5.0) -> bool:
        """Check if quality is improving significantly."""
        return self.last_improvement >= threshold
    
    def get_best_iteration(self) -> Optional[int]:
        """Get the iteration with the best quality score."""
        if not self.review_history:
            return None
        
        best_iteration = max(
            self.review_history,
            key=lambda x: x["overall_quality_score"]
        )
        return best_iteration["iteration"]


class ConversationState(BaseModel):
    """AutoGen conversation state management."""
    
    round_count: int = Field(default=0, description="Current conversation round")
    max_rounds: int = Field(description="Maximum conversation rounds")
    messages: List['ConversationMessage'] = Field(default_factory=list, description="Conversation messages")
    termination_conditions: List[str] = Field(default_factory=list, description="Termination condition checks")
    force_terminate: bool = Field(default=False, description="Force termination flag")
    
    def can_continue(self) -> bool:
        """Check if conversation can continue."""
        if self.force_terminate:
            return False
        if self.round_count >= self.max_rounds:
            return False
        return True
    
    def add_termination_condition(self, condition: str) -> None:
        """Add a termination condition check."""
        self.termination_conditions.append(condition)
    
    def should_terminate(self) -> bool:
        """Check if any termination conditions are met."""
        if self.force_terminate:
            return True
        if self.round_count >= self.max_rounds:
            return True
        
        # Check message-based termination conditions
        if self.messages:
            last_message = self.messages[-1].content.lower()
            termination_keywords = [
                "pipeline_complete",
                "max_iterations_reached",
                "force_approval",
                "human_override"
            ]
            return any(keyword in last_message for keyword in termination_keywords)
        
        return False


# Configuration Models
class LLMConfig(BaseModel):
    """LLM configuration for agents."""
    
    model: str = Field(description="Model name")
    api_key: Optional[str] = Field(default=None, description="API key")
    base_url: str = Field(default="https://api.openai.com/v1", description="API base URL")
    temperature: float = Field(default=0.7, description="Temperature setting")
    max_tokens: int = Field(default=2000, description="Maximum tokens")
    timeout: int = Field(default=60, description="Request timeout in seconds")
    
    @field_validator("temperature")
    @classmethod
    def validate_temperature(cls, v):
        """Validate temperature is between 0 and 2."""
        if not 0 <= v <= 2:
            raise ValueError("Temperature must be between 0 and 2")
        return v
    
    @field_validator("max_tokens", "timeout")
    @classmethod
    def validate_positive_integers(cls, v):
        """Validate positive integers."""
        if v <= 0:
            raise ValueError("Value must be positive")
        return v


class ConversationMessage(BaseModel):
    """Message in agent conversation."""
    
    role: str = Field(description="Message role (user, assistant, system)")
    content: str = Field(description="Message content")
    name: Optional[str] = Field(default=None, description="Agent name")
    timestamp: datetime = Field(default_factory=datetime.now, description="Message timestamp")
    metadata: Optional[Dict[str, Any]] = Field(default=None, description="Additional metadata")
    
    @field_validator("role")
    @classmethod
    def validate_role(cls, v):
        """Validate message role."""
        valid_roles = ["user", "assistant", "system"]
        if v not in valid_roles:
            raise ValueError(f"Role must be one of: {valid_roles}")
        return v
    
    @field_validator("content")
    @classmethod
    def validate_content(cls, v):
        """Validate content is not empty."""
        if not v or not v.strip():
            raise ValueError("Message content cannot be empty")
        return v.strip()


# Export all models
__all__ = [
    # Enums
    "ExecutionMode",
    "PipelineStage", 
    "ReviewDecision",
    "Priority",
    "TestType",
    "SeverityLevel",
    
    # Core Models
    "TestStep",
    "TestCase",
    "CucumberScenario",
    "CucumberFile",
    "TestSuite",
    "JavaScriptFile",
    "RequirementGap",
    "CoverageAnalysis",
    "ReviewResult",
    "ExecutionResult",
    "TestExecutionResult",
    "StageResult",
    "FileArtifact",
    "PipelineResult",
    
    # Analysis Models
    "AnalysisResult",
    "ValidationResult",
    
    # Configuration Models
    "PipelineConfig",
    "PipelineState",
    "ConversationState",
    "LLMConfig",
    "ConversationMessage",
]
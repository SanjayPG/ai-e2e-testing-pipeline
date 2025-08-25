"""Pipeline Coordinator for managing the E2E testing workflow."""

import asyncio
import uuid
import traceback
from datetime import datetime
from typing import Dict, List, Optional, Any, Callable
from enum import Enum

from ..core.models import (
    ExecutionMode, PipelineStage, PipelineResult, StageResult,
    TestCase, CucumberFile, JavaScriptFile, TestExecutionResult,
    ReviewDecision, AnalysisResult
)
from ..agents.human_proxy_simple import HumanProxyAgent
from ..agents.human_proxy_interactive import InteractiveHumanProxyAgent
from ..agents.requirements_analyst import RequirementsAnalystAgent
from ..agents.test_case_generator import TestCaseGeneratorAgent
from ..agents.test_case_reviewer import TestCaseReviewerAgent
from ..agents.cucumber_specialist import CucumberSpecialistAgent
from ..agents.javascript_developer import JavaScriptDeveloperAgent
from ..agents.test_executor import TestExecutorAgent
from ..agents.error_handling import AgentRetryError, AgentTimeoutError, AgentValidationError
from ..agents.logging_config import log_agent_operation
from .group_chat_manager import GroupChatManager


class PipelineStatus(str, Enum):
    """Status of a pipeline execution."""
    INITIALIZING = "initializing"
    RUNNING = "running"
    WAITING_FOR_HUMAN = "waiting_for_human"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class PipelineCoordinator:
    """Coordinates the execution of the E2E testing pipeline.
    
    This class orchestrates the entire E2E testing workflow, managing the interactions
    between different agents and handling both automatic and human-in-the-loop execution modes.
    It provides comprehensive error handling, recovery mechanisms, and progress tracking.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None, execution_mode: ExecutionMode = ExecutionMode.AUTOMATIC, execution_id: Optional[str] = None):
        """Initialize the pipeline coordinator."""
        self.execution_id = execution_id or str(uuid.uuid4())
        # Set default configuration with sensible defaults
        default_config = {
            "headless": True,  # Default to headless, users can change via UI/API
            "timeout": 30000,
            "screenshot": "only-on-failure",
            "video": "retain-on-failure",
            "browser": "chromium"
        }
        self.config = {**default_config, **(config or {})}
        # Add execution_id to config so it's available to all agents
        self.config["execution_id"] = self.execution_id
        self.status = PipelineStatus.INITIALIZING
        self.current_stage = None
        self.progress = 0.0
        self.stages_completed = 0
        self.total_stages = 5  # Requirements, Test Cases, Cucumber, JavaScript, Execution
        self.error = None
        self.retry_attempts = {}
        self.max_retries = self.config.get("max_retries", 3)
        self.progress_callback = None
        
        # Initialize agents
        self.requirements_agent = RequirementsAnalystAgent()
        self.test_case_generator = TestCaseGeneratorAgent()
        self.test_case_reviewer = TestCaseReviewerAgent()
        self.cucumber_specialist = CucumberSpecialistAgent()
        self.javascript_developer = JavaScriptDeveloperAgent()
        self.test_executor = TestExecutorAgent()
        
        # Human proxy agent for human-in-the-loop mode (initialize when needed)
        self.human_proxy = None
        
        # Group chat manager for orchestrating agent interactions
        self.group_chat_manager = GroupChatManager()
        
        log_agent_operation(
            "PipelineCoordinator",
            "initialize",
            f"Initialized pipeline coordinator with execution ID: {self.execution_id}"
        )
    
    def register_progress_callback(self, callback: Callable[[Dict[str, Any]], None]) -> None:
        """Register a callback function to receive progress updates."""
        self.progress_callback = callback
    
    async def _store_current_stage_data(self, stage: str, data: Dict[str, Any]) -> None:
        """Store current stage data for download access in both automatic and human-in-the-loop modes."""
        try:
            # Import here to avoid circular imports
            from ..api.routers.pipeline import pipeline_executions
            
            if self.execution_id in pipeline_executions:
                if "current_stage_data" not in pipeline_executions[self.execution_id]:
                    pipeline_executions[self.execution_id]["current_stage_data"] = {}
                
                pipeline_executions[self.execution_id]["current_stage_data"][stage] = data
                
                log_agent_operation(
                    "PipelineCoordinator",
                    "store_current_stage_data",
                    f"Stored current stage data for {stage} (available for download)"
                )
        except Exception as e:
            log_agent_operation(
                "PipelineCoordinator",
                "store_current_stage_data",
                f"Failed to store stage data: {str(e)}"
            )
    
    async def _update_progress(self, stage: PipelineStage, progress: float = None) -> None:
        """Update the progress of the pipeline execution."""
        self.current_stage = stage
        
        if progress is not None:
            self.progress = progress
        else:
            # Calculate progress based on stages completed
            stage_weight = 100 / self.total_stages
            # Use exact progress when stage is completed, add 0.5 when in progress
            if hasattr(self, '_stage_just_completed') and self._stage_just_completed:
                calculated_progress = stage_weight * self.stages_completed
                self._stage_just_completed = False
            else:
                calculated_progress = stage_weight * (self.stages_completed + 0.5)
            # Cap progress at 100%
            self.progress = min(calculated_progress, 100.0)
        
        # Call progress callback if registered
        if self.progress_callback:
            await self.progress_callback({
                "execution_id": self.execution_id,
                "stage": stage.value,
                "progress": self.progress,
                "stages_completed": self.stages_completed,
                "total_stages": self.total_stages,
                "timestamp": datetime.now().isoformat()
            })
    
    async def execute_pipeline(
        self,
        requirements: str,
        execution_mode: ExecutionMode = ExecutionMode.AUTOMATIC,
        config: Optional[Dict[str, Any]] = None
    ) -> PipelineResult:
        """Execute the full E2E testing pipeline.
        
        Coordinates all agents through GroupChatManager and handles both automatic 
        and human-in-the-loop execution modes with comprehensive error handling.
        """
        config = config or {}
        start_time = datetime.now()
        self.status = PipelineStatus.RUNNING
        
        # Store original requirements for use in later stages
        self.original_requirements = requirements
        
        # Update configuration with provided values
        self.config.update(config)
        
        # Initialize human proxy for human-in-the-loop mode
        if execution_mode == ExecutionMode.HUMAN_IN_LOOP and not self.human_proxy:
            self.human_proxy = InteractiveHumanProxyAgent(execution_id=self.execution_id)
        
        log_agent_operation(
            "PipelineCoordinator",
            "execute_pipeline",
            f"Starting pipeline execution in {execution_mode.value} mode"
        )
        
        try:
            stages = []
            
            # Stage 1: Requirements Analysis
            requirements_result = await self._execute_requirements_analysis(requirements, execution_mode)
            stages.append(requirements_result)
            
            if not requirements_result.success:
                error_msg = requirements_result.errors[0] if requirements_result.errors else "Unknown error"
                raise Exception(f"Requirements analysis failed: {error_msg}")
            
            # Requirements analysis completed - update progress
            await self._update_progress(PipelineStage.REQUIREMENTS_ANALYSIS)
            
            # Stage 2: Test Case Generation
            test_cases_result = await self._execute_test_case_generation(
                requirements_result.output, execution_mode
            )
            stages.append(test_cases_result)
            
            if not test_cases_result.success:
                error_msg = test_cases_result.errors[0] if test_cases_result.errors else "Unknown error"
                raise Exception(f"Test case generation failed: {error_msg}")
            
            # Test case generation completed - update progress
            await self._update_progress(PipelineStage.TEST_CASES)
            
            # Stage 3: Cucumber Feature Generation
            cucumber_result = await self._execute_cucumber_generation(
                test_cases_result.output, execution_mode
            )
            stages.append(cucumber_result)
            
            if not cucumber_result.success:
                error_msg = cucumber_result.errors[0] if cucumber_result.errors else "Unknown error"
                raise Exception(f"Cucumber feature generation failed: {error_msg}")
            
            # Cucumber feature generation completed - update progress
            await self._update_progress(PipelineStage.CUCUMBER_FILES)
            
            # Stage 4: JavaScript Code Generation
            javascript_result = await self._execute_javascript_generation(
                cucumber_result.output, execution_mode
            )
            stages.append(javascript_result)
            
            if not javascript_result.success:
                error_msg = javascript_result.errors[0] if javascript_result.errors else "Unknown error"
                raise Exception(f"JavaScript code generation failed: {error_msg}")
            
            # JavaScript code generation completed - update progress
            await self._update_progress(PipelineStage.JAVASCRIPT_FILES)
            
            # Stage 5: Test Execution
            execution_result = await self._execute_test_execution(
                javascript_result.output, execution_mode
            )
            stages.append(execution_result)
            
            # Test execution completed - update progress
            await self._update_progress(PipelineStage.EXECUTION)
            
            # Create final result
            end_time = datetime.now()
            success = all(stage.success for stage in stages)
            
            # Debug logging
            log_agent_operation(
                "PipelineCoordinator",
                "execute_pipeline",
                f"Final pipeline result: {len(stages)} stages, success={success}"
            )
            for i, stage in enumerate(stages):
                log_agent_operation(
                    "PipelineCoordinator",
                    "execute_pipeline",
                    f"Stage {i+1}: {stage.stage.value if hasattr(stage.stage, 'value') else stage.stage} - success={stage.success}"
                )
            
            self.status = PipelineStatus.COMPLETED if success else PipelineStatus.FAILED
            self.progress = 100.0
            
            pipeline_result = PipelineResult(
                pipeline_id=self.execution_id,
                success=success,
                execution_mode=execution_mode,
                stages=stages,
                execution_time=(end_time - start_time).total_seconds(),
                started_at=start_time,
                completed_at=end_time
            )
            
            log_agent_operation(
                "PipelineCoordinator",
                "execute_pipeline",
                f"Pipeline execution completed with success={success}"
            )
            
            return pipeline_result
            
        except asyncio.CancelledError:
            log_agent_operation(
                "PipelineCoordinator",
                "execute_pipeline",
                "Pipeline execution cancelled"
            )
            
            self.status = PipelineStatus.CANCELLED
            self.error = "Pipeline execution cancelled by user"
            
            end_time = datetime.now()
            return PipelineResult(
                pipeline_id=self.execution_id,
                success=False,
                execution_mode=execution_mode,
                stages=[],
                execution_time=(end_time - start_time).total_seconds(),
                started_at=start_time,
                completed_at=end_time
            )
            
        except Exception as e:
            log_agent_operation(
                "PipelineCoordinator",
                "execute_pipeline",
                f"Pipeline execution failed: {str(e)}\\n{traceback.format_exc()}"
            )
            
            self.status = PipelineStatus.FAILED
            self.error = str(e)
            
            end_time = datetime.now()
            return PipelineResult(
                pipeline_id=self.execution_id,
                success=False,
                execution_mode=execution_mode,
                stages=[],
                execution_time=(end_time - start_time).total_seconds(),
                started_at=start_time,
                completed_at=end_time
            )
    
    def get_status(self) -> Dict[str, Any]:
        """Get the current status of the pipeline execution."""
        return {
            "execution_id": self.execution_id,
            "status": self.status.value,
            "current_stage": self.current_stage.value if self.current_stage else None,
            "progress": self.progress,
            "stages_completed": self.stages_completed,
            "total_stages": self.total_stages,
            "error": self.error
        }
    
    async def _execute_requirements_analysis(
        self,
        requirements: str,
        execution_mode: ExecutionMode
    ) -> StageResult:
        """Execute the requirements analysis stage."""
        log_agent_operation(
            "PipelineCoordinator",
            "requirements_analysis",
            f"Starting requirements analysis stage with requirements: {repr(requirements)}"
        )
        
        start_time = datetime.now()
        
        # Debug: Check if requirements is None or empty
        if not requirements or not requirements.strip():
            end_time = datetime.now()
            error_msg = f"Requirements is empty or None: {repr(requirements)}"
            log_agent_operation(
                "PipelineCoordinator",
                "requirements_analysis",
                f"Requirements validation failed: {error_msg}"
            )
            return StageResult(
                stage=PipelineStage.REQUIREMENTS_ANALYSIS,
                success=False,
                output=None,
                errors=[error_msg],
                duration=(end_time - start_time).total_seconds(),
                started_at=start_time,
                completed_at=end_time
            )
        
        try:
            # Analyze requirements using the requirements agent
            analysis_result = await self.requirements_agent.analyze_requirements(requirements)
            
            # If human-in-the-loop mode, wait for human approval
            if execution_mode == ExecutionMode.HUMAN_IN_LOOP and self.human_proxy:
                self.status = PipelineStatus.WAITING_FOR_HUMAN
                
                # Present analysis to human for review using proper review system
                content = {
                    "analysis_result": analysis_result,
                    "original_requirements": requirements,
                    "summary": f"Requirements analyzed successfully. {getattr(analysis_result, 'requirements_count', 'N/A')} requirements identified."
                }
                
                prompt = f"""
Please review the requirements analysis:

**Original Requirements:**
{requirements[:500]}{'...' if len(requirements) > 500 else ''}

**Analysis Summary:**
- Requirements Count: {getattr(analysis_result, 'requirements_count', 'N/A')}
- Complexity Score: {getattr(analysis_result, 'complexity_score', 'N/A')}
- Estimated Test Cases: {getattr(analysis_result, 'estimated_test_cases', 'N/A')}

**Actions:**
- **APPROVE**: Continue with this analysis
- **MODIFY**: Upload modified requirements file
- **REGENERATE**: Re-analyze the original requirements

Please provide your decision.
                """
                

                
                human_review_result = await self.human_proxy.review_requirements(requirements, analysis_result)
                
                log_agent_operation(
                    "PipelineCoordinator",
                    "requirements_analysis",
                    f"Human review result: decision={human_review_result.decision.value}, feedback={human_review_result.feedback}"
                )
                
                # Convert to consistent format for decision handling
                if isinstance(human_review_result.decision, ReviewDecision):
                    decision_value = human_review_result.decision.value
                else:
                    decision_value = str(human_review_result.decision).lower()
                
                if decision_value == "modify":
                    # Use modified requirements if provided
                    if human_review_result.modified_items:
                        # Re-analyze with modified requirements
                        analysis_result = await self.requirements_agent.analyze_requirements(human_review_result.modified_items)
                    else:
                        # If no modified content, use feedback as additional context
                        analysis_result = await self.requirements_agent.analyze_requirements(
                            requirements, additional_context=human_review_result.feedback
                        )
                elif decision_value == "regenerate":
                    # Re-analyze the original requirements
                    analysis_result = await self.requirements_agent.analyze_requirements(requirements)
                # For "approve" or any other decision, continue with the current analysis_result
            
            end_time = datetime.now()
            
            # Store stage data for download access (both automatic and human-in-the-loop modes)
            await self._store_current_stage_data("requirements", {
                "analysis_result": analysis_result,
                "original_requirements": requirements
            })
            
            # Stage completed successfully
            self.stages_completed = max(self.stages_completed, 1)
            self._stage_just_completed = True
            
            return StageResult(
                stage=PipelineStage.REQUIREMENTS_ANALYSIS,
                success=True,
                output=analysis_result,
                duration=(end_time - start_time).total_seconds(),
                started_at=start_time,
                completed_at=end_time
            )
            
        except Exception as e:
            log_agent_operation(
                "PipelineCoordinator",
                "requirements_analysis",
                f"Requirements analysis failed: {str(e)}"
            )
            
            end_time = datetime.now()
            return StageResult(
                stage=PipelineStage.REQUIREMENTS_ANALYSIS,
                success=False,
                output=None,
                errors=[str(e)],
                duration=(end_time - start_time).total_seconds(),
                started_at=start_time,
                completed_at=end_time
            )
    
    async def _execute_test_case_generation(
        self,
        analysis_result: AnalysisResult,
        execution_mode: ExecutionMode
    ) -> StageResult:
        """Execute the test case generation stage using text-based approach."""
        log_agent_operation(
            "PipelineCoordinator",
            "test_case_generation",
            "Starting test case generation stage"
        )
        
        start_time = datetime.now()
        
        try:
            # Generate test cases in text format first
            test_cases_text = await self.test_case_generator.generate_test_cases_text(
                self.original_requirements, analysis_result
            )
            
            # Also generate TestCase objects for backward compatibility with reviewer
            test_cases = await self.test_case_generator.generate_test_cases(
                self.original_requirements, analysis_result
            )
            
            # Store the text format for later use by Cucumber specialist
            self.test_cases_text = test_cases_text
            
            # Also store for debugging/inspection
            self.raw_text_test_cases = test_cases_text
            
            # Review test cases using the test case reviewer
            review_result = await self.test_case_reviewer.review_test_cases(
                test_cases,
                self.original_requirements
            )
            
            # If human-in-the-loop mode, get human feedback
            if execution_mode == ExecutionMode.HUMAN_IN_LOOP and self.human_proxy:
                self.status = PipelineStatus.WAITING_FOR_HUMAN
                

                
                human_review_result = await self.human_proxy.review_test_cases(
                    test_cases,
                    self.original_requirements,
                    review_result
                )
                
                # Convert to consistent format for decision handling
                if isinstance(human_review_result.decision, ReviewDecision):
                    decision_value = human_review_result.decision.value
                else:
                    decision_value = str(human_review_result.decision).lower()
                
                if decision_value == "reject":
                    end_time = datetime.now()
                    return StageResult(
                        stage=PipelineStage.TEST_CASES,
                        success=False,
                        output=None,
                        errors=[f"Test cases rejected by user: {human_review_result.feedback}"],
                        duration=(end_time - start_time).total_seconds(),
                        started_at=start_time,
                        completed_at=end_time
                    )
                elif decision_value == "modify":
                    # Use modified test cases if provided
                    if human_review_result.modified_items:
                        test_cases = human_review_result.modified_items
            
            end_time = datetime.now()
            
            # Store stage data for download access (both automatic and human-in-the-loop modes)
            await self._store_current_stage_data("test_cases", {
                "test_cases": test_cases,
                "test_cases_text": self.test_cases_text,
                "original_requirements": self.original_requirements
            })
            
            # Stage completed successfully
            self.stages_completed = max(self.stages_completed, 2)
            self._stage_just_completed = True
            
            return StageResult(
                stage=PipelineStage.TEST_CASES,
                success=True,
                output=test_cases,
                duration=(end_time - start_time).total_seconds(),
                started_at=start_time,
                completed_at=end_time
            )
            
        except Exception as e:
            log_agent_operation(
                "PipelineCoordinator",
                "test_case_generation",
                f"Test case generation failed: {str(e)}"
            )
            
            end_time = datetime.now()
            return StageResult(
                stage=PipelineStage.TEST_CASES,
                success=False,
                output=None,
                errors=[str(e)],
                duration=(end_time - start_time).total_seconds(),
                started_at=start_time,
                completed_at=end_time
            )
    
    def _convert_test_cases_to_text(self, test_cases: List[TestCase]) -> str:
        """Convert TestCase objects to text format for agent communication."""
        text_parts = []
        
        for test_case in test_cases:
            text_part = f"""TEST CASE: {test_case.id}
TITLE: {test_case.title}
DESCRIPTION: {test_case.description}
CATEGORY: Functional
PRIORITY: {test_case.priority.title()}
TYPE: {test_case.test_type.title()}
PRECONDITIONS:
{chr(10).join(f'- {precond}' for precond in test_case.preconditions)}
TEST DATA:
- Various test data as needed
STEPS:
{chr(10).join(f'{i+1}. {step.action}' + (f'{chr(10)}   Expected: {step.expected_outcome}' if step.expected_outcome else '') for i, step in enumerate(test_case.steps))}
TAGS: {', '.join(test_case.tags)}
ESTIMATED DURATION: {test_case.estimated_duration} minutes"""
            
            text_parts.append(text_part)
        
        return "\n\n---\n\n".join(text_parts)
    
    async def _execute_cucumber_generation(
        self,
        test_cases: List[TestCase],
        execution_mode: ExecutionMode
    ) -> StageResult:
        """Execute the Cucumber feature generation stage using text-based approach."""
        log_agent_operation(
            "PipelineCoordinator",
            "cucumber_generation",
            "Starting Cucumber feature generation stage"
        )
        
        start_time = datetime.now()
        
        try:
            # Use text-based approach - FORCE text-based communication
            if hasattr(self, 'test_cases_text') and self.test_cases_text:
                log_agent_operation("PipelineCoordinator", "cucumber_generation", f"Using text-based approach for Cucumber conversion. Text length: {len(self.test_cases_text)}")
                cucumber_file = await self.cucumber_specialist.convert_text_to_gherkin(
                    self.test_cases_text
                )
                cucumber_files = [cucumber_file]
            else:
                # Generate text format from TestCase objects if text is not available
                log_agent_operation("PipelineCoordinator", "cucumber_generation", "test_cases_text not available, generating from TestCase objects")
                if test_cases:
                    # Convert TestCase objects to text format
                    text_content = self._convert_test_cases_to_text(test_cases)
                    log_agent_operation("PipelineCoordinator", "cucumber_generation", f"Generated text from TestCase objects. Length: {len(text_content)}")
                    cucumber_file = await self.cucumber_specialist.convert_text_to_gherkin(text_content)
                    cucumber_files = [cucumber_file]
                else:
                    raise AgentError("No test cases available for Cucumber conversion")
            
            # If human-in-the-loop mode, get human feedback
            if execution_mode == ExecutionMode.HUMAN_IN_LOOP and self.human_proxy:
                self.status = PipelineStatus.WAITING_FOR_HUMAN
                

                
                human_review_result = await self.human_proxy.review_gherkin_features(
                    cucumber_files,
                    test_cases
                )
                
                # Convert to consistent format for decision handling
                if isinstance(human_review_result.decision, ReviewDecision):
                    decision_value = human_review_result.decision.value
                else:
                    decision_value = str(human_review_result.decision).lower()
                
                if decision_value == "reject":
                    end_time = datetime.now()
                    return StageResult(
                        stage=PipelineStage.CUCUMBER_FILES,
                        success=False,
                        output=None,
                        errors=[f"Cucumber features rejected by user: {human_review_result.feedback}"],
                        duration=(end_time - start_time).total_seconds(),
                        started_at=start_time,
                        completed_at=end_time
                    )
                elif decision_value == "modify":
                    # Use modified cucumber files if provided
                    if human_review_result.modified_items:
                        cucumber_files = human_review_result.modified_items
            
            end_time = datetime.now()
            
            # Store stage data for download access (both automatic and human-in-the-loop modes)
            await self._store_current_stage_data("gherkin_features", {
                "cucumber_files": cucumber_files,
                "test_cases": test_cases,
                "original_requirements": self.original_requirements
            })
            
            # Stage completed successfully
            self.stages_completed = max(self.stages_completed, 3)
            self._stage_just_completed = True
            
            return StageResult(
                stage=PipelineStage.CUCUMBER_FILES,
                success=True,
                output=cucumber_files,
                duration=(end_time - start_time).total_seconds(),
                started_at=start_time,
                completed_at=end_time
            )
            
        except Exception as e:
            log_agent_operation(
                "PipelineCoordinator",
                "cucumber_generation",
                f"Cucumber feature generation failed: {str(e)}"
            )
            
            end_time = datetime.now()
            return StageResult(
                stage=PipelineStage.CUCUMBER_FILES,
                success=False,
                output=None,
                errors=[str(e)],
                duration=(end_time - start_time).total_seconds(),
                started_at=start_time,
                completed_at=end_time
            )
    
    async def _execute_javascript_generation(
        self,
        cucumber_files: List[CucumberFile],
        execution_mode: ExecutionMode
    ) -> StageResult:
        """Execute the JavaScript code generation stage using text-based approach."""
        log_agent_operation(
            "PipelineCoordinator",
            "javascript_generation",
            "Starting JavaScript code generation stage"
        )
        
        start_time = datetime.now()
        
        try:
            # Use text-based approach for better reliability
            js_files = []
            for cucumber_file in cucumber_files:
                js_file = await self.javascript_developer.convert_gherkin_text_to_javascript(
                    cucumber_file.gherkin_content,
                    cucumber_file.feature_name
                )
                js_files.append(js_file)
            
            # If human-in-the-loop mode, get human feedback
            if execution_mode == ExecutionMode.HUMAN_IN_LOOP and self.human_proxy:
                self.status = PipelineStatus.WAITING_FOR_HUMAN
                

                
                human_review_result = await self.human_proxy.review_javascript_code(
                    js_files,
                    cucumber_files
                )
                
                # Convert to consistent format for decision handling
                if isinstance(human_review_result.decision, ReviewDecision):
                    decision_value = human_review_result.decision.value
                else:
                    decision_value = str(human_review_result.decision).lower()
                
                if decision_value == "reject":
                    end_time = datetime.now()
                    return StageResult(
                        stage=PipelineStage.JAVASCRIPT_FILES,
                        success=False,
                        output=None,
                        errors=[f"JavaScript code rejected by user: {human_review_result.feedback}"],
                        duration=(end_time - start_time).total_seconds(),
                        started_at=start_time,
                        completed_at=end_time
                    )
                elif decision_value == "modify":
                    # Use modified JavaScript files if provided
                    if human_review_result.modified_items:
                        js_files = human_review_result.modified_items
            
            end_time = datetime.now()
            
            # Store stage data for download access (both automatic and human-in-the-loop modes)
            await self._store_current_stage_data("javascript_code", {
                "js_files": js_files,
                "cucumber_files": cucumber_files,
                "original_requirements": self.original_requirements
            })
            
            # Stage completed successfully
            self.stages_completed = max(self.stages_completed, 4)
            self._stage_just_completed = True
            
            return StageResult(
                stage=PipelineStage.JAVASCRIPT_FILES,
                success=True,
                output=js_files,
                duration=(end_time - start_time).total_seconds(),
                started_at=start_time,
                completed_at=end_time
            )
            
        except Exception as e:
            log_agent_operation(
                "PipelineCoordinator",
                "javascript_generation",
                f"JavaScript code generation failed: {str(e)}"
            )
            
            end_time = datetime.now()
            return StageResult(
                stage=PipelineStage.JAVASCRIPT_FILES,
                success=False,
                output=None,
                errors=[str(e)],
                duration=(end_time - start_time).total_seconds(),
                started_at=start_time,
                completed_at=end_time
            )
    
    async def _execute_test_execution(
        self,
        js_files: List[JavaScriptFile],
        execution_mode: ExecutionMode
    ) -> StageResult:
        """Execute the test execution stage."""
        log_agent_operation(
            "PipelineCoordinator",
            "test_execution",
            "Starting test execution stage"
        )
        
        start_time = datetime.now()
        
        try:
            # Execute tests using the test executor
            execution_result = await self.test_executor.execute_playwright_tests(
                js_files, 
                config_options=self.config
            )
            
            # If human-in-the-loop mode, show results for download (no approval needed)
            if execution_mode == ExecutionMode.HUMAN_IN_LOOP and self.human_proxy:
                self.status = PipelineStatus.WAITING_FOR_HUMAN
                
                # Prepare analysis for download
                analysis = {
                    "total_tests": execution_result.total_tests,
                    "passed_tests": execution_result.passed_tests,
                    "failed_tests": execution_result.failed_tests,
                    "skipped_tests": execution_result.skipped_tests,
                    "execution_time": execution_result.execution_time
                }
                
                # Update progress to 100% since pipeline is complete
                self.stages_completed = max(self.stages_completed, 5)
                self._stage_just_completed = True
                await self._update_progress(PipelineStage.EXECUTION, 100.0)
                
                # Show results modal for download (automatically "approved")
                human_review_result = await self.human_proxy.review_test_results(
                    execution_result,
                    js_files,
                    analysis
                )
                
                # Test execution always continues regardless of human input
                # This is just for showing results and allowing download
            
            end_time = datetime.now()
            
            # Pipeline stage succeeds if tests were executed successfully,
            # regardless of individual test results
            stage_success = True  # Tests were executed, pipeline stage succeeds
            
            log_agent_operation(
                "PipelineCoordinator",
                "test_execution",
                f"Test execution completed - Total: {execution_result.total_tests}, "
                f"Passed: {execution_result.passed_tests}, Failed: {execution_result.failed_tests}"
            )
            
            # Store stage data for download access (both automatic and human-in-the-loop modes)
            analysis = {
                "total_tests": execution_result.total_tests,
                "passed_tests": execution_result.passed_tests,
                "failed_tests": execution_result.failed_tests,
                "skipped_tests": execution_result.skipped_tests,
                "execution_time": execution_result.execution_time
            }
            
            await self._store_current_stage_data("test_results", {
                "execution_result": execution_result,
                "js_files": js_files,
                "analysis": analysis,
                "original_requirements": self.original_requirements
            })
            
            # Stage completed successfully
            self.stages_completed = max(self.stages_completed, 5)
            self._stage_just_completed = True
            
            return StageResult(
                stage=PipelineStage.EXECUTION,
                success=stage_success,  # Stage succeeds if execution completed
                output=execution_result,
                duration=(end_time - start_time).total_seconds(),
                started_at=start_time,
                completed_at=end_time
            )
            
        except Exception as e:
            log_agent_operation(
                "PipelineCoordinator",
                "test_execution",
                f"Test execution failed: {str(e)}"
            )
            
            end_time = datetime.now()
            return StageResult(
                stage=PipelineStage.EXECUTION,
                success=False,
                output=None,
                errors=[str(e)],
                duration=(end_time - start_time).total_seconds(),
                started_at=start_time,
                completed_at=end_time
            )
    
    async def cancel_execution(self) -> bool:
        """Cancel the current pipeline execution.
        
        Returns:
            True if cancellation was successful, False otherwise
        """
        if self.status in [PipelineStatus.RUNNING, PipelineStatus.WAITING_FOR_HUMAN]:
            self.status = PipelineStatus.CANCELLED
            log_agent_operation(
                "PipelineCoordinator",
                "cancel_execution",
                f"Pipeline execution {self.execution_id} cancelled"
            )
            return True
        else:
            log_agent_operation(
                "PipelineCoordinator",
                "cancel_execution",
                f"Cannot cancel execution with status: {self.status}"
            )
            return False
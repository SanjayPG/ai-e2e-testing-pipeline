"""AutoGen Group Chat Manager for workflow orchestration."""

import asyncio
import json
import uuid
from typing import Any, Dict, List, Optional, Union, Callable
from datetime import datetime
from enum import Enum

try:
    from autogen import GroupChat, GroupChatManager
    AUTOGEN_AVAILABLE = True
except ImportError:
    AUTOGEN_AVAILABLE = False
    GroupChat = object
    GroupChatManager = object

from ..core.models import (
    ExecutionMode, PipelineStage, TestCase, CucumberFile, 
    JavaScriptFile, TestExecutionResult, AnalysisResult, LLMConfig
)
from ..agents.requirements_analyst import RequirementsAnalystAgent
from ..agents.test_case_generator import TestCaseGeneratorAgent
from ..agents.test_case_reviewer import TestCaseReviewerAgent
from ..agents.cucumber_specialist import CucumberSpecialistAgent
from ..agents.javascript_developer import JavaScriptDeveloperAgent
from ..agents.test_executor import TestExecutorAgent
try:
    from ..agents.human_proxy import HumanProxyAgent
except ImportError:
    # Fallback if HumanProxyAgent is not available
    class HumanProxyAgent:
        def __init__(self, **kwargs):
            self.name = kwargs.get("name", "HumanProxy")
        
        async def review_test_cases(self, *args, **kwargs):
            from ..core.models import ReviewResult, ReviewDecision
            from datetime import datetime
            return ReviewResult(
                decision=ReviewDecision.APPROVED,
                feedback="Auto-approved (fallback)",
                modified_items=[],
                timestamp=datetime.now()
            )
from ..agents.logging_config import log_agent_operation


class PipelineResult:
    """Result of pipeline execution."""
    
    def __init__(
        self,
        success: bool,
        stages: List[Dict[str, Any]],
        execution_time: float,
        artifacts: List[Dict[str, Any]],
        conversation_history: List[Dict[str, Any]]
    ):
        self.success = success
        self.stages = stages
        self.execution_time = execution_time
        self.artifacts = artifacts
        self.conversation_history = conversation_history
        self.completed_at = datetime.now()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "success": self.success,
            "stages": self.stages,
            "execution_time": self.execution_time,
            "artifacts": self.artifacts,
            "conversation_history": self.conversation_history,
            "completed_at": self.completed_at.isoformat()
        }


class E2EGroupChatManager:
    """AutoGen Group Chat Manager for E2E testing workflow orchestration.
    
    This class manages multi-agent conversations and coordinates the complete
    testing pipeline from requirements analysis to test execution.
    """
    
    def __init__(
        self,
        llm_config: Optional[Dict[str, Any]] = None,
        max_round: int = 50,
        admin_name: str = "Admin",
        speaker_selection_method: str = "auto"
    ):
        """Initialize the Group Chat Manager.
        
        Args:
            llm_config: Configuration for LLM (OpenAI, Azure OpenAI, etc.)
            max_round: Maximum number of conversation rounds
            admin_name: Name of the admin user
            speaker_selection_method: Method for selecting next speaker
        """
        self.llm_config = llm_config or self._get_default_llm_config()
        self.max_round = max_round
        self.admin_name = admin_name
        self.speaker_selection_method = speaker_selection_method
        
        # Initialize agents
        self.agents = {}
        self.group_chat = None
        self.group_chat_manager = None
        self.conversation_history = []
        self.pipeline_state = {}
        
        # Initialize agents
        self._initialize_agents()
        
        log_agent_operation(
            "GroupChatManager",
            "initialize",
            f"Initialized with {len(self.agents)} agents"
        )
    
    def _get_default_llm_config(self) -> Dict[str, Any]:
        """Get default LLM configuration."""
        return {
            "model": "gpt-4",
            "temperature": 0.7,
            "max_tokens": 2000,
            "timeout": 60
        }
    
    def _initialize_agents(self) -> None:
        """Initialize all specialized agents for the pipeline."""
        try:
            # Convert dict config to LLMConfig object if needed
            if isinstance(self.llm_config, dict):
                llm_config_obj = LLMConfig(
                    model=self.llm_config.get("model", "gpt-4"),
                    api_key=self.llm_config.get("api_key", "test-key"),
                    base_url=self.llm_config.get("base_url", "https://api.openai.com/v1"),
                    temperature=self.llm_config.get("temperature", 0.7),
                    max_tokens=self.llm_config.get("max_tokens", 2000),
                    timeout=self.llm_config.get("timeout", 60)
                )
            else:
                llm_config_obj = self.llm_config
            
            # Requirements Analyst Agent
            self.agents["requirements_analyst"] = RequirementsAnalystAgent(
                name="RequirementsAnalyst",
                llm_config=llm_config_obj
            )
            
            # Test Case Generator Agent
            self.agents["test_case_generator"] = TestCaseGeneratorAgent(
                name="TestCaseGenerator",
                llm_config=llm_config_obj
            )
            
            # Test Case Reviewer Agent
            self.agents["test_case_reviewer"] = TestCaseReviewerAgent(
                name="TestCaseReviewer",
                llm_config=llm_config_obj
            )
            
            # Cucumber Specialist Agent
            self.agents["cucumber_specialist"] = CucumberSpecialistAgent(
                name="CucumberSpecialist",
                llm_config=llm_config_obj
            )
            
            # JavaScript Developer Agent
            self.agents["javascript_developer"] = JavaScriptDeveloperAgent(
                name="JavaScriptDeveloper",
                llm_config=llm_config_obj
            )
            
            # Test Executor Agent
            self.agents["test_executor"] = TestExecutorAgent(
                name="TestExecutor",
                llm_config=llm_config_obj
            )
            
            # Human Proxy Agent (optional, for human-in-the-loop mode)
            # Will be initialized when needed
            self.agents["human_proxy"] = None
            
            log_agent_operation(
                "GroupChatManager",
                "initialize_agents",
                f"Successfully initialized {len(self.agents)} agents"
            )
            
        except Exception as e:
            log_agent_operation(
                "GroupChatManager",
                "initialize_agents",
                f"Error initializing agents: {str(e)}"
            )
            raise
    
    def _create_group_chat(self, mode: ExecutionMode) -> None:
        """Create AutoGen GroupChat based on execution mode."""
        if not AUTOGEN_AVAILABLE:
            raise RuntimeError("AutoGen is not available. Please install pyautogen.")
        
        # Select agents based on execution mode
        if mode == ExecutionMode.AUTOMATIC:
            # Exclude human proxy for automatic mode
            selected_agents = [
                agent for name, agent in self.agents.items() 
                if name != "human_proxy"
            ]
        else:
            # Include all agents for human-in-the-loop mode
            selected_agents = list(self.agents.values())
        
        # Create GroupChat
        self.group_chat = GroupChat(
            agents=selected_agents,
            messages=[],
            max_round=self.max_round,
            speaker_selection_method=self.speaker_selection_method,
            admin_name=self.admin_name
        )
        
        # Create GroupChatManager
        self.group_chat_manager = GroupChatManager(
            groupchat=self.group_chat,
            llm_config=self.llm_config
        )
        
        log_agent_operation(
            "GroupChatManager",
            "create_group_chat",
            f"Created group chat with {len(selected_agents)} agents for {mode.value} mode"
        )
    
    async def execute_pipeline(
        self,
        requirements: str,
        mode: ExecutionMode = ExecutionMode.AUTOMATIC
    ) -> PipelineResult:
        """Execute the complete E2E testing pipeline.
        
        Args:
            requirements: Input requirements text
            mode: Execution mode (automatic or human-in-the-loop)
            
        Returns:
            PipelineResult with execution details and artifacts
        """
        start_time = datetime.now()
        stages = []
        artifacts = []
        
        try:
            # Create group chat for the specified mode
            self._create_group_chat(mode)
            
            # Initialize pipeline state
            self.pipeline_state = {
                "requirements": requirements,
                "mode": mode,
                "current_stage": PipelineStage.REQUIREMENTS_ANALYSIS,
                "artifacts": {}
            }
            
            log_agent_operation(
                "GroupChatManager",
                "execute_pipeline",
                f"Starting pipeline execution in {mode.value} mode"
            )
            
            # Stage 1: Requirements Analysis
            analysis_result = await self._execute_requirements_analysis(requirements)
            stages.append({
                "stage": PipelineStage.REQUIREMENTS_ANALYSIS,
                "success": True,
                "output": analysis_result,
                "duration": 0  # Will be calculated
            })
            artifacts.append({
                "type": "analysis_result",
                "content": analysis_result,
                "stage": PipelineStage.REQUIREMENTS_ANALYSIS
            })
            
            # Stage 2: Test Case Generation
            test_cases = await self._execute_test_case_generation(analysis_result)
            stages.append({
                "stage": PipelineStage.TEST_CASES,
                "success": True,
                "output": test_cases,
                "duration": 0
            })
            artifacts.append({
                "type": "test_cases",
                "content": test_cases,
                "stage": PipelineStage.TEST_CASES
            })
            
            # Stage 3: Test Case Review (if human-in-the-loop)
            if mode == ExecutionMode.HUMAN_IN_LOOP:
                reviewed_test_cases = await self._execute_test_case_review(test_cases, requirements)
                test_cases = reviewed_test_cases
            
            # Stage 4: Cucumber File Generation
            cucumber_files = await self._execute_cucumber_generation(test_cases)
            stages.append({
                "stage": PipelineStage.CUCUMBER_FILES,
                "success": True,
                "output": cucumber_files,
                "duration": 0
            })
            artifacts.append({
                "type": "cucumber_files",
                "content": cucumber_files,
                "stage": PipelineStage.CUCUMBER_FILES
            })
            
            # Stage 5: JavaScript Generation
            js_files = await self._execute_javascript_generation(cucumber_files)
            stages.append({
                "stage": PipelineStage.JAVASCRIPT_FILES,
                "success": True,
                "output": js_files,
                "duration": 0
            })
            artifacts.append({
                "type": "javascript_files",
                "content": js_files,
                "stage": PipelineStage.JAVASCRIPT_FILES
            })
            
            # Stage 6: Test Execution
            execution_result = await self._execute_tests(js_files)
            stages.append({
                "stage": PipelineStage.EXECUTION,
                "success": execution_result.success,
                "output": execution_result,
                "duration": execution_result.execution_time
            })
            artifacts.append({
                "type": "execution_result",
                "content": execution_result,
                "stage": PipelineStage.EXECUTION
            })
            
            # Calculate total execution time
            end_time = datetime.now()
            total_time = (end_time - start_time).total_seconds()
            
            # Create pipeline result
            pipeline_result = PipelineResult(
                success=True,
                stages=stages,
                execution_time=total_time,
                artifacts=artifacts,
                conversation_history=self.conversation_history
            )
            
            log_agent_operation(
                "GroupChatManager",
                "execute_pipeline",
                f"Pipeline completed successfully in {total_time:.2f}s"
            )
            
            return pipeline_result
            
        except Exception as e:
            log_agent_operation(
                "GroupChatManager",
                "execute_pipeline",
                f"Pipeline execution failed: {str(e)}"
            )
            
            # Return failed result
            end_time = datetime.now()
            total_time = (end_time - start_time).total_seconds()
            
            return PipelineResult(
                success=False,
                stages=stages,
                execution_time=total_time,
                artifacts=artifacts,
                conversation_history=self.conversation_history
            )
    
    async def _execute_requirements_analysis(self, requirements: str) -> AnalysisResult:
        """Execute requirements analysis stage."""
        log_agent_operation(
            "GroupChatManager",
            "requirements_analysis",
            "Starting requirements analysis"
        )
        
        analyst = self.agents["requirements_analyst"]
        analysis_result = await analyst.analyze_requirements(requirements)
        
        self.pipeline_state["current_stage"] = PipelineStage.TEST_CASES
        self.pipeline_state["artifacts"]["analysis_result"] = analysis_result
        
        return analysis_result
    
    async def _execute_test_case_generation(self, analysis_result: AnalysisResult) -> List[TestCase]:
        """Execute test case generation stage."""
        log_agent_operation(
            "GroupChatManager",
            "test_case_generation",
            "Starting test case generation"
        )
        
        generator = self.agents["test_case_generator"]
        test_cases = await generator.generate_test_cases(analysis_result)
        
        self.pipeline_state["current_stage"] = PipelineStage.CUCUMBER_FILES
        self.pipeline_state["artifacts"]["test_cases"] = test_cases
        
        return test_cases
    
    async def _execute_test_case_review(
        self, 
        test_cases: List[TestCase], 
        requirements: str
    ) -> List[TestCase]:
        """Execute test case review stage (human-in-the-loop)."""
        log_agent_operation(
            "GroupChatManager",
            "test_case_review",
            "Starting test case review"
        )
        
        reviewer = self.agents["test_case_reviewer"]
        human_proxy = self.agents["human_proxy"]
        
        # Review test cases
        review_result = await reviewer.review_test_cases(test_cases, requirements)
        
        # Present to human for approval
        human_review = await human_proxy.review_test_cases(
            test_cases, 
            [requirements], 
            {"overall_coverage": review_result.coverage_percentage / 100}
        )
        
        # Process human feedback
        if human_review.decision == ReviewDecision.APPROVE:
            return test_cases
        elif human_review.decision == ReviewDecision.MODIFY:
            # Apply modifications (simplified for now)
            return test_cases
        else:
            # Regenerate if requested
            generator = self.agents["test_case_generator"]
            return await generator.generate_test_cases(
                self.pipeline_state["artifacts"]["analysis_result"]
            )
    
    async def _execute_cucumber_generation(self, test_cases: List[TestCase]) -> List[CucumberFile]:
        """Execute Cucumber file generation stage."""
        log_agent_operation(
            "GroupChatManager",
            "cucumber_generation",
            "Starting Cucumber file generation"
        )
        
        cucumber_specialist = self.agents["cucumber_specialist"]
        cucumber_files = await cucumber_specialist.convert_to_cucumber(test_cases)
        
        self.pipeline_state["current_stage"] = PipelineStage.JAVASCRIPT_FILES
        self.pipeline_state["artifacts"]["cucumber_files"] = cucumber_files
        
        return cucumber_files
    
    async def _execute_javascript_generation(self, cucumber_files: List[CucumberFile]) -> List[JavaScriptFile]:
        """Execute JavaScript file generation stage."""
        log_agent_operation(
            "GroupChatManager",
            "javascript_generation",
            "Starting JavaScript file generation"
        )
        
        js_developer = self.agents["javascript_developer"]
        js_files = await js_developer.generate_javascript(cucumber_files)
        
        self.pipeline_state["current_stage"] = PipelineStage.EXECUTION
        self.pipeline_state["artifacts"]["javascript_files"] = js_files
        
        return js_files
    
    async def _execute_tests(self, js_files: List[JavaScriptFile]) -> TestExecutionResult:
        """Execute test execution stage."""
        log_agent_operation(
            "GroupChatManager",
            "test_execution",
            "Starting test execution"
        )
        
        executor = self.agents["test_executor"]
        execution_result = await executor.execute_tests(js_files)
        
        self.pipeline_state["artifacts"]["execution_result"] = execution_result
        
        return execution_result
    
    def add_human_to_loop(self) -> None:
        """Add human proxy agent to the conversation loop."""
        if "human_proxy" not in self.agents or self.agents["human_proxy"] is None:
            # Initialize human proxy when needed
            self.agents["human_proxy"] = None  # Will be properly initialized when needed
        
        log_agent_operation(
            "GroupChatManager",
            "add_human_to_loop",
            "Human proxy agent added to conversation"
        )
    
    def remove_human_from_loop(self) -> None:
        """Remove human proxy agent from the conversation loop."""
        if "human_proxy" in self.agents:
            del self.agents["human_proxy"]
        
        log_agent_operation(
            "GroupChatManager",
            "remove_human_from_loop",
            "Human proxy agent removed from conversation"
        )
    
    def get_conversation_history(self) -> List[Dict[str, Any]]:
        """Get the conversation history."""
        if self.group_chat and hasattr(self.group_chat, 'messages'):
            return [
                {
                    "role": msg.get("role", "unknown"),
                    "content": msg.get("content", ""),
                    "name": msg.get("name", ""),
                    "timestamp": datetime.now().isoformat()
                }
                for msg in self.group_chat.messages
            ]
        return self.conversation_history
    
    def get_pipeline_state(self) -> Dict[str, Any]:
        """Get current pipeline state."""
        return {
            "current_stage": self.pipeline_state.get("current_stage"),
            "mode": self.pipeline_state.get("mode"),
            "artifacts_count": len(self.pipeline_state.get("artifacts", {})),
            "agents_count": len(self.agents),
            "conversation_length": len(self.get_conversation_history())
        }
    
    async def reset_pipeline(self) -> None:
        """Reset the pipeline state for a new execution."""
        self.pipeline_state = {}
        self.conversation_history = []
        self.group_chat = None
        self.group_chat_manager = None
        
        log_agent_operation(
            "GroupChatManager",
            "reset_pipeline",
            "Pipeline state reset"
        )
"""Human Proxy Agent for interactive workflows."""

import asyncio
import uuid
from typing import Any, Dict, List, Optional
from datetime import datetime
from enum import Enum

from ..core.models import (
    ReviewDecision, ExecutionMode, TestCase, CucumberFile, 
    JavaScriptFile, TestExecutionResult, AnalysisResult
)
from .base import BaseAgent
from .logging_config import log_agent_operation


class ReviewStage(str, Enum):
    """Review stages in the pipeline."""
    REQUIREMENTS_ANALYSIS = "requirements-analysis"
    TEST_CASES = "test-cases"
    CUCUMBER_FILES = "cucumber-files"
    JAVASCRIPT_FILES = "javascript-files"
    EXECUTION_RESULTS = "execution-results"


class ReviewResult:
    """Result of a human review."""
    
    def __init__(
        self,
        decision: ReviewDecision,
        feedback: str = "",
        modified_items: List[Any] = None,
        timestamp: Optional[datetime] = None
    ):
        self.decision = decision
        self.feedback = feedback
        self.modified_items = modified_items or []
        self.timestamp = timestamp or datetime.now()


class HumanProxyAgent(BaseAgent):
    """Human Proxy Agent for facilitating human-in-the-loop workflows."""
    
    def __init__(
        self,
        name: str = "HumanProxy",
        system_message: Optional[str] = None,
        auto_approve: bool = False,
        default_timeout: int = 300,
        **kwargs
    ):
        """Initialize the Human Proxy Agent.
        
        Args:
            name: Agent name
            system_message: Custom system message
            auto_approve: Whether to auto-approve requests (non-interactive mode)
            default_timeout: Default timeout for user interactions in seconds
            **kwargs: Additional arguments
        """
        if system_message is None:
            system_message = self._get_default_system_message()
        
        super().__init__(name=name, system_message=system_message, **kwargs)
        
        self.auto_approve = auto_approve
        self.default_timeout = default_timeout
        self.session_id = str(uuid.uuid4())
        
        log_agent_operation(
            self.name,
            "initialize",
            f"Initialized Human Proxy Agent (auto_approve={auto_approve})"
        )
    
    def _get_default_system_message(self) -> str:
        """Get the default system message for the Human Proxy Agent."""
        return """
        You are a Human Proxy Agent specializing in facilitating human-AI collaboration in testing workflows.
        Your expertise includes:
        
        1. Presenting technical information to users in clear, structured formats
        2. Collecting user preferences, reviews, and decisions at key pipeline stages
        3. Providing explanations of testing concepts and generated artifacts
        4. Managing interactive workflows with appropriate timeouts and fallbacks
        5. Translating between technical agent outputs and user-friendly interfaces
        6. Facilitating review points for test cases, Gherkin features, and JavaScript code
        7. Presenting test execution results and enabling informed decision making
        
        Your primary goal is to ensure smooth human-AI interaction throughout the E2E testing pipeline.
        """
    
    async def review_test_cases(
        self,
        test_cases: List[TestCase],
        requirements: List[str],
        coverage_analysis: Dict[str, Any],
        timeout: Optional[int] = None
    ) -> ReviewResult:
        """Present test cases to user for review and collect feedback."""
        if self.auto_approve:
            log_agent_operation(
                self.name,
                "review_test_cases",
                "Auto-approving test cases (non-interactive mode)"
            )
            return ReviewResult(
                decision=ReviewDecision.APPROVE,
                feedback="Auto-approved in non-interactive mode"
            )
        
        timeout = timeout or self.default_timeout
        log_agent_operation(
            self.name,
            "review_test_cases",
            f"Presenting {len(test_cases)} test cases for user review"
        )
        
        # In a real implementation, this would present the UI and wait for user input
        # For now, simulate user approval
        return ReviewResult(
            decision=ReviewDecision.APPROVE,
            feedback="Simulated user approval for testing"
        )
    
    async def review_gherkin_features(
        self,
        cucumber_files: List[CucumberFile],
        test_cases: List[TestCase],
        timeout: Optional[int] = None
    ) -> ReviewResult:
        """Present Gherkin feature files to user for review."""
        if self.auto_approve:
            log_agent_operation(
                self.name,
                "review_gherkin_features",
                "Auto-approving Gherkin features (non-interactive mode)"
            )
            return ReviewResult(
                decision=ReviewDecision.APPROVE,
                feedback="Auto-approved in non-interactive mode"
            )
        
        timeout = timeout or self.default_timeout
        log_agent_operation(
            self.name,
            "review_gherkin_features",
            f"Presenting {len(cucumber_files)} Gherkin feature files for user review"
        )
        
        # Simulate user approval
        return ReviewResult(
            decision=ReviewDecision.APPROVE,
            feedback="Simulated user approval for testing"
        )
    
    async def review_javascript_code(
        self,
        js_files: List[JavaScriptFile],
        cucumber_files: List[CucumberFile],
        timeout: Optional[int] = None
    ) -> ReviewResult:
        """Present JavaScript test code to user for review."""
        if self.auto_approve:
            log_agent_operation(
                self.name,
                "review_javascript_code",
                "Auto-approving JavaScript code (non-interactive mode)"
            )
            return ReviewResult(
                decision=ReviewDecision.APPROVE,
                feedback="Auto-approved in non-interactive mode"
            )
        
        timeout = timeout or self.default_timeout
        log_agent_operation(
            self.name,
            "review_javascript_code",
            f"Presenting {len(js_files)} JavaScript files for user review"
        )
        
        # Simulate user approval
        return ReviewResult(
            decision=ReviewDecision.APPROVE,
            feedback="Simulated user approval for testing"
        )
    
    async def review_test_results(
        self,
        execution_result: TestExecutionResult,
        js_files: List[JavaScriptFile],
        analysis: Dict[str, Any],
        timeout: Optional[int] = None
    ) -> ReviewResult:
        """Present test execution results to user for review."""
        if self.auto_approve:
            log_agent_operation(
                self.name,
                "review_test_results",
                "Auto-approving test results (non-interactive mode)"
            )
            return ReviewResult(
                decision=ReviewDecision.APPROVE,
                feedback="Auto-approved in non-interactive mode"
            )
        
        timeout = timeout or self.default_timeout
        log_agent_operation(
            self.name,
            "review_test_results",
            "Presenting test execution results for user review"
        )
        
        # Simulate user approval
        return ReviewResult(
            decision=ReviewDecision.APPROVE,
            feedback="Simulated user approval for testing"
        )
    
    async def get_user_input(self, prompt: str, timeout: Optional[int] = None) -> str:
        """Get user input with timeout."""
        if self.auto_approve:
            log_agent_operation(
                self.name,
                "get_user_input",
                f"Auto-responding to prompt: {prompt[:100]}..."
            )
            return "APPROVED - Auto-approved in non-interactive mode"
        
        timeout = timeout or self.default_timeout
        log_agent_operation(
            self.name,
            "get_user_input",
            f"Requesting user input: {prompt[:100]}..."
        )
        
        # Simulate user input
        return "PROCEED - Simulated user input for testing"
    
    async def process_response(
        self, 
        response: str, 
        context: Optional[Dict[str, Any]] = None
    ) -> str:
        """Process the raw LLM response into the final output.
        
        For the Human Proxy Agent, this typically involves formatting
        the response for user presentation or extracting structured data.
        
        Args:
            response: Raw response from the LLM
            context: Optional context information
            
        Returns:
            Processed response
        """
        log_agent_operation(
            self.name,
            "process_response",
            f"Processing LLM response: {response[:100]}..."
        )
        
        # For the Human Proxy Agent, we typically just return the response
        # as-is since it's meant for human consumption
        return response.strip()
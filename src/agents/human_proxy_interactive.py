"""Interactive Human Proxy Agent for real human-in-the-loop workflows."""

import asyncio
import json
from typing import Any, Dict, List, Optional
from datetime import datetime

from ..core.models import ReviewDecision
from .base import BaseAgent
from .logging_config import log_agent_operation


class InteractiveReviewResult:
    """Interactive review result for human-in-the-loop."""
    def __init__(self, decision: ReviewDecision, feedback: str = "", modified_items=None):
        self.decision = decision
        self.feedback = feedback
        self.modified_items = modified_items or []


class InteractiveHumanProxyAgent(BaseAgent):
    """Interactive Human Proxy Agent for real human-in-the-loop workflows."""
    
    def __init__(self, name: str = "InteractiveHumanProxy", **kwargs):
        system_message = kwargs.get('system_message', "You are an Interactive Human Proxy Agent for human-in-the-loop testing workflows.")
        
        # Extract parameters that BaseAgent doesn't accept
        self.execution_id = kwargs.pop('execution_id', None)
        self.timeout = kwargs.pop('timeout', 300)  # 5 minutes default
        
        # Pass remaining kwargs to BaseAgent
        super().__init__(name=name, system_message=system_message, **kwargs)
    
    def _convert_decision(self, decision) -> ReviewDecision:
        """Convert decision to ReviewDecision enum with robust handling."""
        if isinstance(decision, ReviewDecision):
            return decision
        elif isinstance(decision, str):
            try:
                return ReviewDecision(decision.lower())
            except ValueError:
                log_agent_operation(
                    self.name,
                    "_convert_decision",
                    f"Invalid decision value '{decision}', defaulting to APPROVE"
                )
                return ReviewDecision.APPROVE
        elif hasattr(decision, 'value'):
            # It's already an enum, use it directly
            return decision
        else:
            # Fallback to approve if we can't determine the decision
            log_agent_operation(
                self.name,
                "_convert_decision",
                f"Unknown decision type '{type(decision)}', defaulting to APPROVE"
            )
            return ReviewDecision.APPROVE
    
    async def process_response(self, response: str, context=None) -> str:
        """Process the raw LLM response into the final output."""
        return response.strip()
    
    async def request_human_review(self, stage: str, content: Dict[str, Any], prompt: str) -> Dict[str, Any]:
        """Request human review through the API."""
        try:
            # Import here to avoid circular imports
            from ..api.routers.human_review import request_human_review, wait_for_review_response
            from ..api.routers.human_review import ReviewRequest
            
            # Create review request
            review_request = ReviewRequest(
                execution_id=self.execution_id,
                stage=stage,
                content=content,
                prompt=prompt,
                timeout=self.timeout
            )
            
            # Submit the review request
            response = await request_human_review(review_request)
            
            if not response["success"]:
                raise Exception(f"Failed to create review request: {response.get('error', 'Unknown error')}")
            
            review_id = response["data"]["review_id"]
            
            log_agent_operation(
                self.name,
                "request_human_review",
                f"Created review request {review_id} for stage {stage}"
            )
            
            # Wait for human response
            try:
                review_response = await wait_for_review_response(review_id, self.timeout)
                
                log_agent_operation(
                    self.name,
                    "request_human_review",
                    f"Received human response for {review_id}: {review_response['decision']}"
                )
                
                return review_response
                
            except TimeoutError as e:
                log_agent_operation(
                    self.name,
                    "request_human_review",
                    f"Review request {review_id} timed out: {str(e)}"
                )
                # Return default approval on timeout
                return {
                    "decision": "approve",
                    "feedback": f"Auto-approved due to timeout ({self.timeout}s)",
                    "modified_content": None
                }
                
        except Exception as e:
            log_agent_operation(
                self.name,
                "request_human_review",
                f"Error in review request: {str(e)}"
            )
            # Return default approval on error
            return {
                "decision": "approve",
                "feedback": f"Auto-approved due to error: {str(e)}",
                "modified_content": None
            }
    
    async def review_requirements(self, requirements: str, analysis_result: Any) -> InteractiveReviewResult:
        """Present requirements analysis to user for review."""
        log_agent_operation(
            self.name,
            "review_requirements",
            f"Requesting human review for requirements analysis"
        )
        
        # Prepare content for review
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
        
        # Request human review
        response = await self.request_human_review("user_input", content, prompt)
        
        modified_content = response.get("modified_content") or {}
        
        # Handle decision with robust conversion
        decision = self._convert_decision(response["decision"])
        
        return InteractiveReviewResult(
            decision=decision,
            feedback=response["feedback"],
            modified_items=modified_content.get("requirements", "") if isinstance(modified_content, dict) else ""
        )

    async def review_test_cases(self, test_cases: List[Any], requirements: List[str], coverage_analysis) -> InteractiveReviewResult:
        """Present test cases to user for review."""
        log_agent_operation(
            self.name,
            "review_test_cases",
            f"Requesting human review for {len(test_cases)} test cases"
        )
        
        # Prepare content for review
        content = {
            "test_cases": [
                {
                    "id": getattr(tc, 'id', f"tc_{i}"),
                    "title": getattr(tc, 'title', f"Test Case {i+1}"),
                    "description": getattr(tc, 'description', ''),
                    "steps": getattr(tc, 'steps', []),
                    "priority": getattr(tc, 'priority', 'medium'),
                    "test_type": getattr(tc, 'test_type', 'positive')
                } for i, tc in enumerate(test_cases)
            ],
            "requirements": requirements,
            "coverage_analysis": coverage_analysis
        }
        
        prompt = f"""
Please review the generated test cases:

**Requirements Coverage:**
- Total test cases: {len(test_cases)}
- Coverage analysis: {getattr(coverage_analysis, 'coverage_score', 'N/A')}%

**Actions:**
- **APPROVE**: Continue with these test cases
- **MODIFY**: Make changes to specific test cases
- **REGENERATE**: Generate completely new test cases

Please provide your decision and any feedback.
        """
        
        # Request human review
        response = await self.request_human_review("test_cases", content, prompt)
        
        modified_content = response.get("modified_content") or {}
        return InteractiveReviewResult(
            decision=self._convert_decision(response["decision"]),
            feedback=response["feedback"],
            modified_items=modified_content.get("test_cases", []) if isinstance(modified_content, dict) else []
        )
    
    async def review_gherkin_features(self, cucumber_files: List[Any], test_cases: List[Any]) -> InteractiveReviewResult:
        """Present Gherkin feature files to user for review."""
        log_agent_operation(
            self.name,
            "review_gherkin_features",
            f"Requesting human review for {len(cucumber_files)} Gherkin feature files"
        )
        
        # Prepare content for review
        content = {
            "cucumber_files": [
                {
                    "feature_name": getattr(cf, 'feature_name', f"Feature {i+1}"),
                    "description": getattr(cf, 'feature_description', ''),
                    "scenarios": getattr(cf, 'scenarios', []),
                    "gherkin_content": getattr(cf, 'gherkin_content', '')
                } for i, cf in enumerate(cucumber_files)
            ],
            "source_test_cases": len(test_cases)
        }
        
        prompt = f"""
Please review the generated Gherkin feature files:

**Generated Features:**
- Total feature files: {len(cucumber_files)}
- Based on {len(test_cases)} test cases

**Actions:**
- **APPROVE**: Continue with these Gherkin features
- **MODIFY**: Make changes to specific features
- **REGENERATE**: Generate completely new Gherkin features

Please provide your decision and any feedback.
        """
        
        # Request human review
        response = await self.request_human_review("gherkin_features", content, prompt)
        
        modified_content = response.get("modified_content") or {}
        return InteractiveReviewResult(
            decision=self._convert_decision(response["decision"]),
            feedback=response["feedback"],
            modified_items=modified_content.get("cucumber_files", []) if isinstance(modified_content, dict) else []
        )
    
    async def review_javascript_code(self, js_files: List[Any], cucumber_files: List[Any]) -> InteractiveReviewResult:
        """Present JavaScript test code to user for review."""
        log_agent_operation(
            self.name,
            "review_javascript_code",
            f"Requesting human review for {len(js_files)} JavaScript files"
        )
        
        # Prepare content for review
        content = {
            "javascript_files": [
                {
                    "filename": getattr(jsf, 'filename', f"test_{i+1}.spec.js"),
                    "code": getattr(jsf, 'code', ''),
                    "explanation": getattr(jsf, 'explanation', ''),
                    "page_objects": getattr(jsf, 'page_objects', [])
                } for i, jsf in enumerate(js_files)
            ],
            "source_features": len(cucumber_files)
        }
        
        prompt = f"""
Please review the generated JavaScript test code:

**Generated Code:**
- Total JavaScript files: {len(js_files)}
- Based on {len(cucumber_files)} Gherkin feature files

**Actions:**
- **APPROVE**: Continue with this JavaScript code
- **MODIFY**: Make changes to specific files
- **REGENERATE**: Generate completely new JavaScript code

Please provide your decision and any feedback.
        """
        
        # Request human review
        response = await self.request_human_review("javascript_code", content, prompt)
        
        modified_content = response.get("modified_content") or {}
        return InteractiveReviewResult(
            decision=self._convert_decision(response["decision"]),
            feedback=response["feedback"],
            modified_items=modified_content.get("javascript_files", []) if isinstance(modified_content, dict) else []
        )
    
    async def review_test_results(self, execution_result: Any, js_files: List[Any], analysis: Dict[str, Any]) -> InteractiveReviewResult:
        """Present test execution results to user for review."""
        log_agent_operation(
            self.name,
            "review_test_results",
            "Requesting human review for test execution results"
        )
        
        # Prepare content for review
        content = {
            "execution_result": {
                "success": getattr(execution_result, 'success', False),
                "total_tests": getattr(execution_result, 'total_tests', 0),
                "passed_tests": getattr(execution_result, 'passed_tests', 0),
                "failed_tests": getattr(execution_result, 'failed_tests', 0),
                "execution_time": getattr(execution_result, 'execution_time', 0),
                "test_results": getattr(execution_result, 'test_results', []),
                "error_details": getattr(execution_result, 'error_details', [])
            },
            "analysis": analysis,
            "source_files": len(js_files)
        }
        
        prompt = f"""
Please review the test execution results:

**Execution Summary:**
- Success: {getattr(execution_result, 'success', False)}
- Total tests: {getattr(execution_result, 'total_tests', 0)}
- Passed: {getattr(execution_result, 'passed_tests', 0)}
- Failed: {getattr(execution_result, 'failed_tests', 0)}
- Execution time: {getattr(execution_result, 'execution_time', 0)}s

**Actions:**
- **APPROVE**: Accept these results and complete the pipeline
- **MODIFY**: Make changes and re-run tests
- **REGENERATE**: Generate new tests and re-run

Please provide your decision and any feedback.
        """
        
        # Request human review
        response = await self.request_human_review("test_results", content, prompt)
        
        modified_content = response.get("modified_content") or {}
        return InteractiveReviewResult(
            decision=self._convert_decision(response["decision"]),
            feedback=response["feedback"],
            modified_items=modified_content if isinstance(modified_content, dict) else {}
        )
    
    async def get_user_input(self, prompt: str, timeout=None) -> str:
        """Get user input through the review system."""
        timeout = timeout or self.timeout
        
        log_agent_operation(
            self.name,
            "get_user_input",
            f"Requesting user input: {prompt[:100]}..."
        )
        
        # Use the review system for general user input
        content = {"prompt": prompt}
        
        response = await self.request_human_review("user_input", content, prompt)
        
        return response.get("feedback", "APPROVED")
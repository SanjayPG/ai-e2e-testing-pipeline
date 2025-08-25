"""Simple Human Proxy Agent for testing."""

from .base import BaseAgent
from ..core.models import ReviewDecision


class SimpleReviewResult:
    """Simple review result for testing."""
    def __init__(self, decision: ReviewDecision, feedback: str = "", modified_items=None):
        self.decision = decision
        self.feedback = feedback
        self.modified_items = modified_items or []


class HumanProxyAgent(BaseAgent):
    """Simple Human Proxy Agent for testing."""
    
    def __init__(self, name: str = "HumanProxy", **kwargs):
        system_message = kwargs.get('system_message', "You are a Human Proxy Agent for testing workflows.")
        super().__init__(name=name, system_message=system_message, **kwargs)
        self.auto_approve = kwargs.get('auto_approve', True)
    
    async def review_test_cases(self, *args, **kwargs):
        """Mock review method."""
        return SimpleReviewResult(ReviewDecision.APPROVE, "Auto-approved test cases")
    
    async def review_gherkin_features(self, *args, **kwargs):
        """Mock review method."""
        return SimpleReviewResult(ReviewDecision.APPROVE, "Auto-approved Gherkin features")
    
    async def review_javascript_code(self, *args, **kwargs):
        """Mock review method."""
        return SimpleReviewResult(ReviewDecision.APPROVE, "Auto-approved JavaScript code")
    
    async def review_test_results(self, *args, **kwargs):
        """Mock review method."""
        return SimpleReviewResult(ReviewDecision.APPROVE, "Auto-approved test results")
    
    async def process_response(self, response: str, context=None) -> str:
        """Process the raw LLM response into the final output."""
        return response.strip()
    
    async def get_user_input(self, prompt: str, timeout=None) -> str:
        """Get user input with timeout (mock implementation for testing)."""
        return "APPROVED - Auto-approved in testing mode"
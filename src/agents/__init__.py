"""Agent implementations for the E2E testing pipeline."""

from .base import BaseAgent, AgentConfig, AgentFactory, get_agent_factory
from .requirements_analyst import RequirementsAnalystAgent
from .test_case_generator import TestCaseGeneratorAgent
from .test_case_reviewer import TestCaseReviewerAgent
from .report_generator import ReportGeneratorAgent

# Register agents with the factory
agent_factory = get_agent_factory()
agent_factory.register_agent_type("requirements_analyst", RequirementsAnalystAgent)
agent_factory.register_agent_type("test_case_generator", TestCaseGeneratorAgent)
agent_factory.register_agent_type("test_case_reviewer", TestCaseReviewerAgent)

__all__ = [
    "BaseAgent",
    "AgentConfig",
    "AgentFactory",
    "get_agent_factory",
    "RequirementsAnalystAgent",
    "TestCaseGeneratorAgent",
    "TestCaseReviewerAgent",
    "ReportGeneratorAgent",
]
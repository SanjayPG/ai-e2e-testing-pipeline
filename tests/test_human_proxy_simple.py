"""Simple test for Human Proxy Agent to check if it loads correctly."""

import pytest
import asyncio
from datetime import datetime

# Try to import the classes
try:
    from src.agents.human_proxy import HumanProxyAgent, ExecutionStrategyChoice, ReviewStage
    print("Import successful")
except ImportError as e:
    print(f"Import failed: {e}")
    raise

def test_human_proxy_agent_creation():
    """Test that we can create a HumanProxyAgent instance."""
    agent = HumanProxyAgent()
    assert agent.name == "HumanProxy"
    assert agent.auto_approve is False
    assert agent.default_timeout == 300

def test_execution_strategy_choice_creation():
    """Test that we can create an ExecutionStrategyChoice instance."""
    strategy = ExecutionStrategyChoice(
        method="test",
        name="Test Strategy",
        description="A test strategy",
        pros=["Pro 1"],
        cons=["Con 1"]
    )
    assert strategy.method == "test"
    assert strategy.name == "Test Strategy"

if __name__ == "__main__":
    test_human_proxy_agent_creation()
    test_execution_strategy_choice_creation()
    print("All tests passed!")
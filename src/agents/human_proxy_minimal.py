"""Minimal Human Proxy Agent for interactive

import asyncio
import json
import uuid
from typing import Any, Dict,Callable
from datetime import ime
mport Enum

try:
    from autogen import UserProxyAgent
    AUTOGEN_AVAILABLE = True
except ImportError:
    AUTOGEN_AVAILABLE = False
    UserProxyAgent = object


 
    JavaScriptFile, TestExecutsult
)
fromtError
from .error_handlure
from .loggingation


class ReviewStage(str, Enum):
    """Review stages in "
    REQUIREMENTS_ANALYSIlysis"
    TEST_CASES = "test-cases"
    CUCUMBER_FILES = "cucumber-es"
    JAVASCRIPT_FILES = "javascr
    EX"


class ExecutionStrategyChoice:
    """Represents an exe"
    
    def __init__(
        self,
        method: str,
    
        description: str,
        pros: List[str],
        cons: Li
        recommended: bool = False,
        available: bool = True
        confidence: float = 0.5
    ):
        self.method = method
        self.name = name
        self.description = description
        self.pros = pros
        s
ed
le
        self.confidencce
    
    
        """Conver
        return {
            "method": self.method,
            "name": self.name,
            "description": self.descri
            "pros": self.pros,
            "cons": self.cons,
            "reced,
      vail      "a
        """Initialize the Human Proxy Agent."""
        self.name = name
        self.system_message = system_message or "Default system message"
        self.websocket_manager = websocket_manager
        self.default_timeout = default_timeout
        self.auto_approve = auto_approve
        self.session_id = str(uuid.uuid4())
    
    def create_execution_strategies(
        self,
        has_gherkin: bool = False,
        mcp_available: bool = True,
        complexity_score: float = 0.0,
        auto_recommendation: Optional[Dict[str, Any]] = None
    ) -> List[ExecutionStrategyChoice]:
        """Create list of available execution strategies for user choice."""
        strategies = []
        
        # Strategy 1: Direct Gherkin MCP (Most Robust)
        if has_gherkin and mcp_available:
            strategies.append(ExecutionStrategyChoice(
                method="gherkin_mcp",
                name="🎯 Direct Gherkin Execution",
                description="Execute Gherkin directly via MCP server without JavaScript generation",
                pros=[
                    "Most robust - no code generation errors",
                    "Real-time intelligent execution",
                    "Self-healing capabilities"
                ],
                cons=[
                    "Requires MCP server",
                    "Newer technology (less battle-tested)"
                ],
                recommended=auto_recommendation and auto_recommendation.get("method") == "gherkin_mcp",
                available=True,
                confidence=0.9
            ))
        
        # Strategy 2: Direct Playwright Execution
        strategies.append(ExecutionStrategyChoice(
            method="direct",
            name="⚡ Direct Playwright",
            description="Execute JavaScript tests directly using Playwright subprocess",
            pros=[
                "Maximum compatibility",
                "No external dependencies",
                "Battle-tested approach"
            ],
            cons=[
                "No self-healing capabilities",
                "Basic error handling"
            ],
            recommended=auto_recommendation and auto_recommendation.get("method") == "direct",
            available=True,
            confidence=0.6
        ))
        
        return strategies
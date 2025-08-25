"""Debug version of Human Proxy Agent to find import issues."""

print("Starting imports...")

try:
    import asyncio
    print("✓ asyncio imported")
except Exception as e:
    print(f"✗ asyncio failed: {e}")

try:
    import uuid
    print("✓ uuid imported")
except Exception as e:
    print(f"✗ uuid failed: {e}")

try:
    from typing import Any, Dict, List, Optional
    print("✓ typing imported")
except Exception as e:
    print(f"✗ typing failed: {e}")

try:
    from datetime import datetime
    print("✓ datetime imported")
except Exception as e:
    print(f"✗ datetime failed: {e}")

try:
    from enum import Enum
    print("✓ enum imported")
except Exception as e:
    print(f"✗ enum failed: {e}")

try:
    from ..core.models import ReviewDecision
    print("✓ ReviewDecision imported")
except Exception as e:
    print(f"✗ ReviewDecision failed: {e}")

try:
    from ..core.models import TestCase
    print("✓ TestCase imported")
except Exception as e:
    print(f"✗ TestCase failed: {e}")

try:
    from ..core.models import CucumberFile
    print("✓ CucumberFile imported")
except Exception as e:
    print(f"✗ CucumberFile failed: {e}")

try:
    from ..core.models import JavaScriptFile
    print("✓ JavaScriptFile imported")
except Exception as e:
    print(f"✗ JavaScriptFile failed: {e}")

try:
    from ..core.models import ReviewResult
    print("✓ ReviewResult imported")
except Exception as e:
    print(f"✗ ReviewResult failed: {e}")

try:
    from ..core.models import TestExecutionResult
    print("✓ TestExecutionResult imported")
except Exception as e:
    print(f"✗ TestExecutionResult failed: {e}")

try:
    from .base import BaseAgent
    print("✓ BaseAgent imported")
except Exception as e:
    print(f"✗ BaseAgent failed: {e}")

try:
    from .error_handling import retry_on_failure
    print("✓ retry_on_failure imported")
except Exception as e:
    print(f"✗ retry_on_failure failed: {e}")

try:
    from .logging_config import log_agent_operation
    print("✓ log_agent_operation imported")
except Exception as e:
    print(f"✗ log_agent_operation failed: {e}")

print("All imports tested")

class HumanProxyAgent:
    """Simple test version."""
    
    def __init__(self, name: str = "HumanProxy"):
        self.name = name

print("HumanProxyAgent class defined")
#!/usr/bin/env python3
"""
Example demonstrating automatic execution strategy selection and human choice UI.

This example shows:
1. How automatic strategy selection works
2. How to enable human choice via UI
3. Different configuration options
4. Real-world usage scenarios
"""

import asyncio
from datetime import datetime
from typing import Dict, Any, List

from src.agents.test_executor import TestExecutorAgent
from src.agents.human_proxy import HumanProxyAgent, ExecutionStrategyChoice
from src.core.models import JavaScriptFile, CucumberFile, ExecutionMode


def create_sample_test_files() -> List[JavaScriptFile]:
    """Create sample JavaScript test files for demonstration."""
    return [
        JavaScriptFile(
            filename="login.spec.js",
            code="""const { test, expect } = require('@playwright/test');
const { LoginPage } = require('./LoginPage');

test.describe('User Login', () => {
  let loginPage;

  test.beforeEach(async ({ page }) => {
    loginPage = new LoginPage(page);
    await loginPage.navigate();
  });

  test('successful login', async ({ page }) => {
    await loginPage.login('user@example.com', 'password123');
    await expect(page).toHaveURL(/dashboard/);
  });

  test('failed login', async ({ page }) => {
    await loginPage.login('user@example.com', 'wrongpassword');
    await expect(loginPage.errorMessage).toBeVisible();
  });
});""",
            page_objects=[
                {
                    "filename": "LoginPage.js",
                    "code": """class LoginPage {
  constructor(page) {
    this.page = page;
    this.emailInput = page.locator('[data-testid="email"]');
    this.passwordInput = page.locator('[data-testid="password"]');
    this.loginButton = page.locator('[data-testid="login-button"]');
    this.errorMessage = page.locator('[data-testid="error-message"]');
  }

  async navigate() {
    await this.page.goto('https://example.com/login');
  }

  async login(email, password) {
    await this.emailInput.fill(email);
    await this.passwordInput.fill(password);
    await this.loginButton.click();
  }
}

module.exports = { LoginPage };"""
                }
            ],
            helpers={
                "filename": "helpers.js",
                "code": """const waitForPageLoad = async (page) => {
  await page.waitForLoadState('networkidle');
};

module.exports = { waitForPageLoad };"""
            },
            package_json={
                "dependencies": {
                    "@playwright/test": "^1.40.0"
                }
            },
            explanation="Login functionality tests with page objects"
        )
    ]


def create_sample_gherkin_files() -> List[CucumberFile]:
    """Create sample Gherkin files for demonstration."""
    return [
        CucumberFile(
            feature_name="User Authentication",
            feature_description="Test user login and authentication flows",
            background="Given the application is running\nAnd the login page is accessible",
            scenarios=[
                {
                    "scenario_type": "Scenario",
                    "name": "Successful login with valid credentials",
                    "tags": ["@login", "@positive"],
                    "steps": [
                        {"keyword": "Given", "text": "I am on the login page"},
                        {"keyword": "When", "text": "I enter valid credentials"},
                        {"keyword": "And", "text": "I click the login button"},
                        {"keyword": "Then", "text": "I should be redirected to the dashboard"}
                    ]
                },
                {
                    "scenario_type": "Scenario",
                    "name": "Failed login with invalid credentials",
                    "tags": ["@login", "@negative"],
                    "steps": [
                        {"keyword": "Given", "text": "I am on the login page"},
                        {"keyword": "When", "text": "I enter invalid credentials"},
                        {"keyword": "Then", "text": "I should see an error message"}
                    ]
                }
            ],
            tags=["@authentication"],
            gherkin_content="""@authentication
Feature: User Authentication
  Test user login and authentication flows

  Background:
    Given the application is running
    And the login page is accessible

  @login @positive
  Scenario: Successful login with valid credentials
    Given I am on the login page
    When I enter valid credentials
    And I click the login button
    Then I should be redirected to the dashboard

  @login @negative
  Scenario: Failed login with invalid credentials
    Given I am on the login page
    When I enter invalid credentials
    Then I should see an error message"""
        )
    ]


async def demo_automatic_strategy_selection():
    """Demonstrate automatic execution strategy selection."""
    print("🤖 Demo: Automatic Strategy Selection")
    print("=" * 50)
    
    executor = TestExecutorAgent()
    js_files = create_sample_test_files()
    gherkin_files = create_sample_gherkin_files()
    
    # Scenario 1: With Gherkin files available (should prefer direct Gherkin)
    print("\n📋 Scenario 1: With Source Gherkin Available")
    strategy = executor._decide_execution_strategy(
        js_files=js_files,
        source_gherkin=gherkin_files,
        config_options={}
    )
    print(f"   🎯 Chosen Strategy: {strategy['method']}")
    print(f"   📝 Reason: {strategy['reason']}")
    print(f"   🎲 Confidence: {strategy['confidence']:.2f}")
    
    # Scenario 2: Without Gherkin files (should analyze complexity)
    print("\n📋 Scenario 2: Without Source Gherkin")
    strategy = executor._decide_execution_strategy(
        js_files=js_files,
        source_gherkin=None,
        config_options={}
    )
    print(f"   🎯 Chosen Strategy: {strategy['method']}")
    print(f"   📝 Reason: {strategy['reason']}")
    print(f"   🎲 Confidence: {strategy['confidence']:.2f}")
    
    # Scenario 3: Complex test suite
    print("\n📋 Scenario 3: Complex Test Suite")
    complex_js_files = js_files * 5  # Simulate complex suite
    strategy = executor._decide_execution_strategy(
        js_files=complex_js_files,
        source_gherkin=None,
        config_options={}
    )
    print(f"   🎯 Chosen Strategy: {strategy['method']}")
    print(f"   📝 Reason: {strategy['reason']}")
    print(f"   🎲 Confidence: {strategy['confidence']:.2f}")


async def demo_user_choice_ui():
    """Demonstrate user choice UI interaction."""
    print("\n👤 Demo: User Choice UI Interaction")
    print("=" * 50)
    
    executor = TestExecutorAgent()
    human_proxy = HumanProxyAgent()
    js_files = create_sample_test_files()
    gherkin_files = create_sample_gherkin_files()
    
    # Get automatic recommendation first
    auto_recommendation = executor._decide_execution_strategy(
        js_files=js_files,
        source_gherkin=gherkin_files,
        config_options={}
    )
    
    print(f"\n🤖 System Recommendation: {auto_recommendation['method']}")
    print(f"   📝 Reason: {auto_recommendation['reason']}")
    
    # Create execution strategies for user choice
    strategies = human_proxy.create_execution_strategies(
        has_gherkin=True,
        mcp_available=True,
        complexity_score=0.3,
        auto_recommendation=auto_recommendation
    )
    
    print(f"\n📋 Available Strategies for User:")
    for i, strategy in enumerate(strategies, 1):
        status = "✅ RECOMMENDED" if strategy.recommended else "⚪"
        availability = "🟢 Available" if strategy.available else "🔴 Unavailable"
        print(f"   {i}. {status} {strategy.name}")
        print(f"      {availability} - {strategy.description}")
        print(f"      Confidence: {strategy.confidence:.2f}")
        if strategy.pros:
            print(f"      Pros: {', '.join(strategy.pros[:2])}...")
        print()
    
    # Simulate getting user choice
    try:
        user_choice = await human_proxy.get_user_execution_choice(
            strategies=strategies,
            auto_recommendation=auto_recommendation,
            timeout=5  # Short timeout for demo
        )
        
        print(f"👤 User Choice Result:")
        print(f"   Choice Type: {user_choice['choice']}")
        print(f"   Selected Method: {user_choice['method']}")
        print(f"   Reason: {user_choice['reason']}")
        print(f"   User Initiated: {user_choice['user_initiated']}")
        
    except Exception as e:
        print(f"❌ User choice failed: {str(e)}")


async def demo_configuration_options():
    """Demonstrate different configuration options for strategy selection."""
    print("\n⚙️ Demo: Configuration Options")
    print("=" * 50)
    
    executor = TestExecutorAgent()
    js_files = create_sample_test_files()
    gherkin_files = create_sample_gherkin_files()
    
    # Configuration 1: Force specific strategy
    print("\n📋 Config 1: Force Direct Gherkin Execution")
    config = {"execution_strategy": "gherkin_mcp"}
    strategy = executor._decide_execution_strategy(
        js_files=js_files,
        source_gherkin=gherkin_files,
        config_options=config
    )
    print(f"   🎯 Result: {strategy['method']} (Confidence: {strategy['confidence']:.2f})")
    
    # Configuration 2: Ask user via UI
    print("\n📋 Config 2: Ask User via UI")
    config = {"execution_strategy": "ask_user"}
    strategy = executor._decide_execution_strategy(
        js_files=js_files,
        source_gherkin=gherkin_files,
        config_options=config,
        allow_user_choice=True
    )
    print(f"   🎯 Result: {strategy['method']} (Requires UI: {strategy.get('require_user_input', False)})")
    
    # Configuration 3: Disable MCP
    print("\n📋 Config 3: MCP Disabled")
    # Simulate MCP disabled by mocking the config
    original_get_mcp_config = executor._get_mcp_config
    executor._get_mcp_config = lambda: {"disabled": True}
    
    strategy = executor._decide_execution_strategy(
        js_files=js_files,
        source_gherkin=gherkin_files,
        config_options={}
    )
    print(f"   🎯 Result: {strategy['method']} (Confidence: {strategy['confidence']:.2f})")
    
    # Restore original method
    executor._get_mcp_config = original_get_mcp_config


async def demo_real_world_usage():
    """Demonstrate real-world usage scenarios."""
    print("\n🌍 Demo: Real-World Usage Scenarios")
    print("=" * 50)
    
    executor = TestExecutorAgent()
    js_files = create_sample_test_files()
    gherkin_files = create_sample_gherkin_files()
    
    # Scenario 1: Production deployment (prefer most robust)
    print("\n📋 Production Deployment Scenario")
    config = {
        "execution_strategy": "gherkin_mcp",  # Force most robust
        "browser": "chromium",
        "headless": True,
        "screenshot": "only-on-failure",
        "video": "retain-on-failure"
    }
    
    try:
        print("   🚀 Executing with production config...")
        # This would normally execute the tests
        strategy = executor._decide_execution_strategy(
            js_files=js_files,
            source_gherkin=gherkin_files,
            config_options=config
        )
        print(f"   ✅ Strategy Selected: {strategy['method']}")
        print(f"   📝 Reason: {strategy['reason']}")
        
    except Exception as e:
        print(f"   ❌ Execution failed: {str(e)}")
    
    # Scenario 2: Development with user choice
    print("\n📋 Development with User Choice")
    config = {
        "execution_strategy": "ask_user",  # Let user choose
        "browser": "chromium",
        "headless": False,  # Headed for debugging
        "screenshot": "on",
        "video": "on"
    }
    
    print("   🔧 Development mode - user can choose execution method")
    strategy = executor._decide_execution_strategy(
        js_files=js_files,
        source_gherkin=gherkin_files,
        config_options=config,
        allow_user_choice=True
    )
    print(f"   🎯 Strategy: {strategy['method']}")
    print(f"   👤 Requires User Input: {strategy.get('require_user_input', False)}")
    
    # Scenario 3: CI/CD Pipeline (automatic with fallback)
    print("\n📋 CI/CD Pipeline Scenario")
    config = {
        # No explicit strategy - let system decide
        "browser": "chromium",
        "headless": True,
        "timeout": 60000
    }
    
    strategy = executor._decide_execution_strategy(
        js_files=js_files,
        source_gherkin=gherkin_files,
        config_options=config
    )
    print(f"   🤖 Auto-Selected Strategy: {strategy['method']}")
    print(f"   📊 Confidence: {strategy['confidence']:.2f}")
    print(f"   🔄 Fallback Available: Yes (built-in)")


async def demo_ui_integration_example():
    """Show how UI integration would work in practice."""
    print("\n🖥️ Demo: UI Integration Example")
    print("=" * 50)
    
    # This simulates what would be sent to the frontend
    human_proxy = HumanProxyAgent()
    js_files = create_sample_test_files()
    gherkin_files = create_sample_gherkin_files()
    
    # Create strategies
    strategies = human_proxy.create_execution_strategies(
        has_gherkin=True,
        mcp_available=True,
        complexity_score=0.4
    )
    
    # Create UI payload
    ui_payload = await human_proxy.present_execution_strategy_choice(
        available_strategies=strategies,
        auto_recommendation={"method": "gherkin_mcp", "confidence": 0.9, "reason": "Source Gherkin available"},
        context={
            "test_files_count": len(js_files),
            "has_gherkin": True,
            "has_page_objects": True,
            "complexity_score": 0.4,
            "mcp_available": True
        }
    )
    
    print("📤 UI Payload Example (JSON):")
    print("```json")
    import json
    print(json.dumps(ui_payload, indent=2)[:1000] + "...")
    print("```")
    
    print("\n🎨 Frontend Component Structure:")
    print("   📱 ExecutionStrategySelector")
    print("      ├── 🎯 Strategy Cards (with pros/cons)")
    print("      ├── 🤖 Auto Recommendation Badge")
    print("      ├── 📊 Context Information Panel")
    print("      ├── ⏱️ Timeout Countdown")
    print("      └── 🔘 Action Buttons (Select/Auto/Cancel)")
    
    print("\n📡 WebSocket Communication:")
    print("   Client → Server: execution_strategy_choice")
    print("   Server → Client: strategy_selection_ui")
    print("   Client → Server: user_strategy_response")
    print("   Server → Client: execution_progress_updates")


async def main():
    """Main function to run all demonstrations."""
    print("🚀 Execution Strategy Selection Demos")
    print("=" * 60)
    print("This demo shows how automatic selection and human choice work together.\n")
    
    # Run all demonstrations
    await demo_automatic_strategy_selection()
    await demo_user_choice_ui()
    await demo_configuration_options()
    await demo_real_world_usage()
    await demo_ui_integration_example()
    
    print("\n🎉 All Demos Complete!")
    print("\n📚 Key Takeaways:")
    print("   🤖 System intelligently chooses the best execution method")
    print("   👤 Users can override with manual choice via UI")
    print("   ⚙️ Configuration options provide fine-grained control")
    print("   🔄 Automatic fallback ensures reliability")
    print("   🎯 Direct Gherkin execution is preferred when available")
    print("   🌍 Different scenarios have different optimal strategies")


if __name__ == "__main__":
    asyncio.run(main())
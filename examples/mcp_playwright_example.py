#!/usr/bin/env python3
"""
Example script showing how to manually create and send MCP requests for Playwright test execution.

This example demonstrates:
1. How to format test files for MCP input
2. How to send JSON-RPC requests to MCP server
3. How to handle MCP responses
4. Different test scenarios (simple, complex, with page objects)
"""

import asyncio
import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List

from src.agents.test_executor import PlaywrightMCPClient, TestExecutorAgent
from src.core.models import JavaScriptFile, ExecutionMode


def create_simple_test_example() -> Dict[str, Any]:
    """Create a simple test example for MCP input."""
    return {
        "filename": "simple.spec.js",
        "content": """const { test, expect } = require('@playwright/test');

test.describe('Simple Example Tests', () => {
  test('should load homepage', async ({ page }) => {
    await page.goto('https://example.com');
    await expect(page).toHaveTitle(/Example Domain/);
  });

  test('should have correct heading', async ({ page }) => {
    await page.goto('https://example.com');
    const heading = page.locator('h1');
    await expect(heading).toContainText('Example Domain');
  });
});""",
        "type": "test",
        "metadata": {
            "explanation": "Simple tests to verify basic page loading and content",
            "created_at": datetime.now().isoformat()
        },
        "dependencies": {
            "@playwright/test": "^1.40.0"
        }
    }


def create_complex_test_example() -> Dict[str, Any]:
    """Create a complex test example with page objects and helpers."""
    return {
        "filename": "login-flow.spec.js",
        "content": """const { test, expect } = require('@playwright/test');
const { LoginPage } = require('./LoginPage');
const { DashboardPage } = require('./DashboardPage');
const { testUtils } = require('./helpers');

test.describe('User Authentication Flow', () => {
  let loginPage;
  let dashboardPage;

  test.beforeEach(async ({ page }) => {
    loginPage = new LoginPage(page);
    dashboardPage = new DashboardPage(page);
    await loginPage.navigate();
    await testUtils.waitForPageLoad(page);
  });

  test('successful login with valid credentials', async ({ page }) => {
    await loginPage.login('testuser@example.com', 'password123');
    await expect(page).toHaveURL(/dashboard/);
    await expect(dashboardPage.welcomeMessage).toBeVisible();
    await testUtils.takeScreenshot(page, 'successful-login');
  });

  test('failed login with invalid credentials', async ({ page }) => {
    await loginPage.login('invalid@example.com', 'wrongpassword');
    await expect(loginPage.errorMessage).toBeVisible();
    await expect(loginPage.errorMessage).toContainText('Invalid credentials');
  });

  test('password reset flow', async ({ page }) => {
    await loginPage.clickForgotPassword();
    await loginPage.enterResetEmail('testuser@example.com');
    await loginPage.submitResetRequest();
    await expect(loginPage.resetConfirmation).toBeVisible();
  });
});""",
        "type": "test",
        "metadata": {
            "explanation": "Comprehensive authentication flow tests including login, error handling, and password reset",
            "created_at": datetime.now().isoformat()
        },
        "page_objects": [
            {
                "filename": "LoginPage.js",
                "content": """class LoginPage {
  constructor(page) {
    this.page = page;
    this.emailInput = page.locator('[data-testid="email"]');
    this.passwordInput = page.locator('[data-testid="password"]');
    this.loginButton = page.locator('[data-testid="login-button"]');
    this.errorMessage = page.locator('[data-testid="error-message"]');
    this.forgotPasswordLink = page.locator('[data-testid="forgot-password"]');
    this.resetEmailInput = page.locator('[data-testid="reset-email"]');
    this.resetSubmitButton = page.locator('[data-testid="reset-submit"]');
    this.resetConfirmation = page.locator('[data-testid="reset-confirmation"]');
  }

  async navigate() {
    await this.page.goto('https://example.com/login');
    await this.page.waitForLoadState('networkidle');
  }

  async login(email, password) {
    await this.emailInput.fill(email);
    await this.passwordInput.fill(password);
    await this.loginButton.click();
  }

  async clickForgotPassword() {
    await this.forgotPasswordLink.click();
  }

  async enterResetEmail(email) {
    await this.resetEmailInput.fill(email);
  }

  async submitResetRequest() {
    await this.resetSubmitButton.click();
  }
}

module.exports = { LoginPage };""",
                "type": "page_object"
            },
            {
                "filename": "DashboardPage.js",
                "content": """class DashboardPage {
  constructor(page) {
    this.page = page;
    this.welcomeMessage = page.locator('[data-testid="welcome-message"]');
    this.userMenu = page.locator('[data-testid="user-menu"]');
    this.logoutButton = page.locator('[data-testid="logout-button"]');
  }

  async logout() {
    await this.userMenu.click();
    await this.logoutButton.click();
  }

  async getWelcomeText() {
    return await this.welcomeMessage.textContent();
  }
}

module.exports = { DashboardPage };""",
                "type": "page_object"
            }
        ],
        "helpers": {
            "filename": "helpers.js",
            "content": """/**
 * Test utilities for common operations
 */

const testUtils = {
  /**
   * Wait for page to fully load
   */
  async waitForPageLoad(page, timeout = 30000) {
    await Promise.all([
      page.waitForLoadState('networkidle', { timeout }),
      page.waitForLoadState('domcontentloaded', { timeout })
    ]);
  },

  /**
   * Take screenshot with timestamp
   */
  async takeScreenshot(page, name) {
    const timestamp = new Date().toISOString().replace(/[:.]/g, '-');
    await page.screenshot({ 
      path: `screenshots/${name}-${timestamp}.png`,
      fullPage: true 
    });
  },

  /**
   * Generate random test data
   */
  generateTestUser() {
    const timestamp = Date.now();
    return {
      email: `testuser${timestamp}@example.com`,
      password: `password${timestamp}`,
      firstName: 'Test',
      lastName: 'User'
    };
  },

  /**
   * Wait for element with retry
   */
  async waitForElementWithRetry(page, selector, maxRetries = 3) {
    for (let i = 0; i < maxRetries; i++) {
      try {
        await page.waitForSelector(selector, { timeout: 5000 });
        return true;
      } catch (error) {
        if (i === maxRetries - 1) throw error;
        await page.waitForTimeout(1000);
      }
    }
  }
};

module.exports = { testUtils };""",
            "type": "helper"
        },
        "dependencies": {
            "@playwright/test": "^1.40.0",
            "faker": "^8.0.0",
            "dotenv": "^16.0.0"
        }
    }


def create_mcp_request(test_files: List[Dict[str, Any]], config: Dict[str, Any]) -> Dict[str, Any]:
    """Create a complete MCP JSON-RPC request."""
    return {
        "jsonrpc": "2.0",
        "id": int(str(uuid.uuid4().int)[:10]),  # Use first 10 digits of UUID as ID
        "method": "tools/call",
        "params": {
            "name": "playwright_run",
            "arguments": {
                "test_files": test_files,
                "config": config
            }
        }
    }


async def test_mcp_integration_simple():
    """Test MCP integration with a simple test case."""
    print("🧪 Testing MCP Integration - Simple Test")
    print("=" * 50)
    
    # Create test executor agent
    executor = TestExecutorAgent()
    
    # Create simple test file
    simple_test = create_simple_test_example()
    
    # Create JavaScript file object
    js_file = JavaScriptFile(
        filename=simple_test["filename"],
        code=simple_test["content"],
        page_objects=[],
        helpers={},
        package_json=simple_test["dependencies"],
        explanation=simple_test["metadata"]["explanation"]
    )
    
    # Configuration
    config = {
        "browser": "chromium",
        "headless": True,
        "screenshot": "only-on-failure",
        "video": "retain-on-failure",
        "timeout": 30000
    }
    
    try:
        # Execute via MCP
        print("📤 Sending test to MCP server...")
        result = await executor.execute_playwright_tests(
            js_files=[js_file],
            execution_mode=ExecutionMode.MCP,
            config_options=config
        )
        
        print("✅ MCP Execution Results:")
        print(f"   Success: {result.success}")
        print(f"   Total Tests: {result.total_tests}")
        print(f"   Passed: {result.passed_tests}")
        print(f"   Failed: {result.failed_tests}")
        print(f"   Execution Time: {result.execution_time:.2f}s")
        print(f"   Execution Mode: {result.execution_mode}")
        
        if result.failed_test_details:
            print("❌ Failed Tests:")
            for failed_test in result.failed_test_details:
                print(f"   - {failed_test.get('title', 'Unknown')}: {failed_test.get('error', 'No error details')}")
        
    except Exception as e:
        print(f"❌ MCP execution failed: {str(e)}")
        print("🔄 This is expected if MCP server is not running - the system will fallback to direct execution")


async def test_mcp_integration_complex():
    """Test MCP integration with a complex test case including page objects."""
    print("\n🧪 Testing MCP Integration - Complex Test with Page Objects")
    print("=" * 60)
    
    # Create test executor agent
    executor = TestExecutorAgent()
    
    # Create complex test file
    complex_test = create_complex_test_example()
    
    # Create JavaScript file object
    js_file = JavaScriptFile(
        filename=complex_test["filename"],
        code=complex_test["content"],
        page_objects=complex_test["page_objects"],
        helpers=complex_test["helpers"],
        package_json=complex_test["dependencies"],
        explanation=complex_test["metadata"]["explanation"]
    )
    
    # Configuration for complex test
    config = {
        "browser": "chromium",
        "headless": False,  # Run in headed mode for complex tests
        "screenshot": "on",
        "video": "on",
        "timeout": 60000
    }
    
    try:
        # Execute via MCP
        print("📤 Sending complex test suite to MCP server...")
        result = await executor.execute_playwright_tests(
            js_files=[js_file],
            execution_mode=ExecutionMode.MCP,
            config_options=config
        )
        
        print("✅ MCP Execution Results:")
        print(f"   Success: {result.success}")
        print(f"   Total Tests: {result.total_tests}")
        print(f"   Passed: {result.passed_tests}")
        print(f"   Failed: {result.failed_tests}")
        print(f"   Execution Time: {result.execution_time:.2f}s")
        print(f"   Execution Mode: {result.execution_mode}")
        
        if result.test_results:
            print("📋 Individual Test Results:")
            for test_result in result.test_results:
                status_icon = "✅" if test_result.get("status") == "passed" else "❌"
                print(f"   {status_icon} {test_result.get('title', 'Unknown')} ({test_result.get('duration', 0):.1f}s)")
        
    except Exception as e:
        print(f"❌ MCP execution failed: {str(e)}")
        print("🔄 This is expected if MCP server is not running - the system will fallback to direct execution")


def demonstrate_mcp_request_format():
    """Demonstrate the MCP request format with examples."""
    print("\n📋 MCP Request Format Examples")
    print("=" * 40)
    
    # Simple test request
    simple_test = create_simple_test_example()
    simple_config = {
        "browser": "chromium",
        "headless": True,
        "timeout": 30000
    }
    simple_request = create_mcp_request([simple_test], simple_config)
    
    print("🔹 Simple Test MCP Request:")
    print(json.dumps(simple_request, indent=2)[:500] + "...")
    
    # Complex test request
    complex_test = create_complex_test_example()
    complex_config = {
        "browser": "firefox",
        "headless": False,
        "screenshot": "on",
        "video": "on",
        "timeout": 60000
    }
    complex_request = create_mcp_request([complex_test], complex_config)
    
    print("\n🔹 Complex Test MCP Request Structure:")
    print(f"   Request ID: {complex_request['id']}")
    print(f"   Method: {complex_request['method']}")
    print(f"   Tool Name: {complex_request['params']['name']}")
    print(f"   Test Files: {len(complex_request['params']['arguments']['test_files'])}")
    print(f"   Page Objects: {len(complex_request['params']['arguments']['test_files'][0]['page_objects'])}")
    print(f"   Has Helpers: {'helpers' in complex_request['params']['arguments']['test_files'][0]}")
    print(f"   Dependencies: {len(complex_request['params']['arguments']['test_files'][0]['dependencies'])}")


async def test_mcp_configuration():
    """Test MCP configuration loading."""
    print("\n⚙️ Testing MCP Configuration")
    print("=" * 35)
    
    executor = TestExecutorAgent()
    config = executor._get_mcp_config()
    
    print("📋 Current MCP Configuration:")
    print(f"   Command: {config.get('command')}")
    print(f"   Args: {config.get('args')}")
    print(f"   Timeout: {config.get('timeout')}s")
    print(f"   Disabled: {config.get('disabled')}")
    
    print("\n💡 Configuration Sources (in priority order):")
    print("   1. Environment Variables (MCP_PLAYWRIGHT_*)")
    print("   2. Application Config Files (config/mcp.json, etc.)")
    print("   3. Kiro IDE Workspace (.kiro/settings/mcp.json)")
    print("   4. Kiro IDE User (~/.kiro/settings/mcp.json)")
    print("   5. Default Values")


async def main():
    """Main function to run all MCP examples."""
    print("🚀 MCP Playwright Integration Examples")
    print("=" * 50)
    print("This script demonstrates how to use the MCP integration")
    print("for Playwright test execution.\n")
    
    # Test configuration
    await test_mcp_configuration()
    
    # Demonstrate request formats
    demonstrate_mcp_request_format()
    
    # Test simple integration
    await test_mcp_integration_simple()
    
    # Test complex integration
    await test_mcp_integration_complex()
    
    print("\n🎉 MCP Examples Complete!")
    print("\n📚 For more information:")
    print("   - See docs/mcp-input-format.md for detailed input format")
    print("   - See docs/mcp-playwright-integration.md for setup guide")
    print("   - Check the test files in tests/test_test_executor.py")


if __name__ == "__main__":
    asyncio.run(main())
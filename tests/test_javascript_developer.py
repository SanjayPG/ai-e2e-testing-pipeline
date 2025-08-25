"""Tests for JavaScript Developer Agent."""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio

from src.agents.javascript_developer import JavaScriptDeveloperAgent
from src.agents.base import AgentError
from src.agents.error_handling import AgentRetryError
from src.core.models import CucumberFile, JavaScriptFile


class TestJavaScriptDeveloperAgent:
    """Test cases for JavaScriptDeveloperAgent."""
    
    @pytest_asyncio.fixture
    async def agent(self):
        """Create a test agent instance."""
        with patch('src.agents.base.AsyncOpenAI'), \
             patch.dict('os.environ', {'OPENAI_API_KEY': 'sk-test-key-123456789', 'OPENAI_MODEL': 'gpt-4'}):
            agent = JavaScriptDeveloperAgent()
            yield agent
    
    @pytest.fixture
    def sample_cucumber_file(self):
        """Create a sample Cucumber file for testing."""
        return CucumberFile(
            feature_name="User Login",
            feature_description="Test user login functionality",
            background="Given the application is running",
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
                    ],
                    "examples": []
                },
                {
                    "scenario_type": "Scenario",
                    "name": "Failed login with invalid credentials",
                    "tags": ["@login", "@negative"],
                    "steps": [
                        {"keyword": "Given", "text": "I am on the login page"},
                        {"keyword": "When", "text": "I enter invalid credentials"},
                        {"keyword": "Then", "text": "I should see an error message"}
                    ],
                    "examples": []
                }
            ],
            tags=["@authentication"],
            gherkin_content="""@authentication
Feature: User Login
  Test user login functionality

  Background:
    Given the application is running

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
    
    @pytest.fixture
    def sample_javascript_file(self):
        """Create a sample JavaScript file for testing."""
        return JavaScriptFile(
            filename="user_login.spec.js",
            content="""const { test, expect } = require('@playwright/test');

test.describe('User Login', () => {
  test('Successful login with valid credentials', async ({ page }) => {
    await page.goto('/login');
    await page.fill('[data-testid="username"]', 'test@example.com');
    await page.fill('[data-testid="password"]', 'password123');
    await page.click('[data-testid="login-button"]');
    await expect(page).toHaveURL('/dashboard');
  });

  test('Failed login with invalid credentials', async ({ page }) => {
    await page.goto('/login');
    await page.fill('[data-testid="username"]', 'test@example.com');
    await page.fill('[data-testid="password"]', 'wrongpassword');
    await page.click('[data-testid="login-button"]');
    await expect(page.locator('[data-testid="error-message"]')).toBeVisible();
  });
});""",
            dependencies=["@playwright/test"],
            test_framework="playwright",
            browser_config={
                "browsers": ["chromium"],
                "headless": True,
                "viewport": {"width": 1280, "height": 720}
            }
        )
    
    def test_initialization(self, agent):
        """Test agent initialization."""
        assert agent.name == "JavaScriptDeveloper"
        assert "JavaScript Developer Agent" in agent.system_message
        assert "Playwright" in agent.system_message
        assert "JavaScript" in agent.system_message
    
    def test_custom_initialization(self):
        """Test agent initialization with custom parameters."""
        with patch('src.agents.base.AsyncOpenAI'), \
             patch.dict('os.environ', {'OPENAI_API_KEY': 'sk-test-key-123456789', 'OPENAI_MODEL': 'gpt-4'}):
            custom_message = "Custom system message"
            agent = JavaScriptDeveloperAgent(
                name="CustomJSDeveloper",
                system_message=custom_message,
                description="Custom description"
            )
            
            assert agent.name == "CustomJSDeveloper"
            assert agent.system_message == custom_message
            assert agent.description == "Custom description"
    
    @pytest.mark.asyncio
    async def test_convert_to_javascript_success(self, agent, sample_cucumber_file):
        """Test successful conversion to JavaScript."""
        # Sample JSON response
        json_response = {
            "filename": "user_login.spec.js",
            "content": """const { test, expect } = require('@playwright/test');

test.describe('User Login', () => {
  test.beforeEach(async ({ page }) => {
    // Background: Given the application is running
    await page.goto('/');
  });

  test('Successful login with valid credentials', async ({ page }) => {
    // Given I am on the login page
    await page.goto('/login');
    
    // When I enter valid credentials
    await page.fill('[data-testid="username"]', 'test@example.com');
    await page.fill('[data-testid="password"]', 'password123');
    
    // And I click the login button
    await page.click('[data-testid="login-button"]');
    
    // Then I should be redirected to the dashboard
    await expect(page).toHaveURL('/dashboard');
  });

  test('Failed login with invalid credentials', async ({ page }) => {
    // Given I am on the login page
    await page.goto('/login');
    
    // When I enter invalid credentials
    await page.fill('[data-testid="username"]', 'test@example.com');
    await page.fill('[data-testid="password"]', 'wrongpassword');
    
    // Then I should see an error message
    await expect(page.locator('[data-testid="error-message"]')).toBeVisible();
  });
});""",
            "dependencies": ["@playwright/test"],
            "test_framework": "playwright",
            "browser_config": {
                "browsers": ["chromium", "firefox", "webkit"],
                "headless": True,
                "viewport": {"width": 1280, "height": 720},
                "timeout": 30000
            },
            "setup_instructions": [
                "npm install @playwright/test",
                "npx playwright install"
            ],
            "page_objects": [
                {
                    "name": "LoginPage",
                    "description": "Page object for login functionality",
                    "methods": ["login", "enterCredentials", "clickLoginButton"]
                }
            ],
            "utilities": [
                {
                    "name": "TestHelpers",
                    "description": "Common test helper functions",
                    "functions": ["waitForElement", "fillForm", "assertError"]
                }
            ]
        }
        
        # Mock the process_message method
        agent.process_message = AsyncMock(return_value=json.dumps(json_response))
        
        # Call the convert_to_javascript method
        result = await agent.convert_to_javascript([sample_cucumber_file])
        
        # Verify the result
        assert len(result) == 1
        js_file = result[0]
        assert isinstance(js_file, JavaScriptFile)
        assert js_file.filename == "user_login.spec.js"
        assert "test.describe('User Login'" in js_file.content
        assert "const { test, expect } = require('@playwright/test')" in js_file.content
        assert "@playwright/test" in js_file.dependencies
        assert js_file.test_framework == "playwright"
        assert js_file.browser_config["headless"] is True
        
        # Note: Additional metadata like setup_instructions, page_objects, utilities
        # are not stored as attributes on the JavaScriptFile object to maintain model integrity
        
        # Verify process_message was called with the right prompt
        agent.process_message.assert_called_once()
        call_args = agent.process_message.call_args[0][0]
        assert "GHERKIN CONTENT:" in call_args
        assert sample_cucumber_file.gherkin_content in call_args
        assert "playwright" in call_args
    
    @pytest.mark.asyncio
    async def test_convert_to_javascript_multiple_files(self, agent, sample_cucumber_file):
        """Test conversion of multiple Cucumber files."""
        # Create a second cucumber file
        cucumber_file2 = CucumberFile(
            feature_name="User Registration",
            feature_description="Test user registration functionality",
            background="",
            scenarios=[
                {
                    "scenario_type": "Scenario",
                    "name": "Successful registration",
                    "tags": ["@registration"],
                    "steps": [
                        {"keyword": "Given", "text": "I am on the registration page"},
                        {"keyword": "When", "text": "I enter valid registration data"},
                        {"keyword": "Then", "text": "I should be registered successfully"}
                    ],
                    "examples": []
                }
            ],
            tags=["@registration"],
            gherkin_content="Feature: User Registration\\n  Scenario: Successful registration"
        )
        
        # Sample JSON responses for both files
        json_responses = [
            {
                "filename": "user_login.spec.js",
                "content": "// Login test code",
                "dependencies": ["@playwright/test"],
                "test_framework": "playwright",
                "browser_config": {}
            },
            {
                "filename": "user_registration.spec.js",
                "content": "// Registration test code",
                "dependencies": ["@playwright/test"],
                "test_framework": "playwright",
                "browser_config": {}
            }
        ]
        
        # Mock the process_message method to return different responses
        agent.process_message = AsyncMock(side_effect=[
            json.dumps(json_responses[0]),
            json.dumps(json_responses[1])
        ])
        
        # Call the convert_to_javascript method with multiple files
        result = await agent.convert_to_javascript([sample_cucumber_file, cucumber_file2])
        
        # Verify the result
        assert len(result) == 2
        assert result[0].filename == "user_login.spec.js"
        assert result[1].filename == "user_registration.spec.js"
        assert agent.process_message.call_count == 2
    
    @pytest.mark.asyncio
    async def test_convert_to_javascript_different_frameworks(self, agent, sample_cucumber_file):
        """Test conversion with different test frameworks."""
        frameworks = ["playwright", "cypress", "selenium"]
        
        for framework in frameworks:
            # Sample JSON response
            json_response = {
                "filename": f"test_{framework}.spec.js",
                "content": f"// {framework} test code",
                "dependencies": [f"@{framework}/test"],
                "test_framework": framework,
                "browser_config": {}
            }
            
            # Mock the process_message method
            agent.process_message = AsyncMock(return_value=json.dumps(json_response))
            
            # Call the convert_to_javascript method
            result = await agent.convert_to_javascript([sample_cucumber_file], test_framework=framework)
            
            # Verify the result
            assert len(result) == 1
            assert result[0].test_framework == framework
            assert result[0].filename == f"test_{framework}.spec.js"
    
    @pytest.mark.asyncio
    async def test_convert_to_javascript_unsupported_framework(self, agent, sample_cucumber_file):
        """Test handling of unsupported test framework."""
        with pytest.raises((AgentError, AgentRetryError)):
            await agent.convert_to_javascript([sample_cucumber_file], test_framework="unsupported")
    
    @pytest.mark.asyncio
    async def test_convert_to_javascript_empty_input(self, agent):
        """Test handling of empty input."""
        with pytest.raises((AgentError, AgentRetryError)):
            await agent.convert_to_javascript([])
    
    @pytest.mark.asyncio
    async def test_convert_to_javascript_invalid_json(self, agent, sample_cucumber_file):
        """Test handling of invalid JSON in response."""
        # Response with invalid JSON
        response = "I couldn't format the response as JSON. Here's my JavaScript code..."
        
        # Mock the process_message method
        agent.process_message = AsyncMock(return_value=response)
        
        # Call the convert_to_javascript method and expect an error
        with pytest.raises((AgentError, AgentRetryError)):
            await agent.convert_to_javascript([sample_cucumber_file])
    
    @pytest.mark.asyncio
    async def test_optimize_javascript_code_success(self, agent, sample_javascript_file):
        """Test successful JavaScript code optimization."""
        # Sample JSON response
        json_response = {
            "filename": "user_login.spec.js",
            "content": """const { test, expect } = require('@playwright/test');

// Optimized with helper functions and better selectors
class LoginPage {
  constructor(page) {
    this.page = page;
    this.usernameInput = page.locator('[data-testid="username"]');
    this.passwordInput = page.locator('[data-testid="password"]');
    this.loginButton = page.locator('[data-testid="login-button"]');
    this.errorMessage = page.locator('[data-testid="error-message"]');
  }

  async login(username, password) {
    await this.usernameInput.fill(username);
    await this.passwordInput.fill(password);
    await this.loginButton.click();
  }
}

test.describe('User Login', () => {
  let loginPage;

  test.beforeEach(async ({ page }) => {
    loginPage = new LoginPage(page);
    await page.goto('/login');
  });

  test('Successful login with valid credentials', async ({ page }) => {
    await loginPage.login('test@example.com', 'password123');
    await expect(page).toHaveURL('/dashboard');
  });

  test('Failed login with invalid credentials', async ({ page }) => {
    await loginPage.login('test@example.com', 'wrongpassword');
    await expect(loginPage.errorMessage).toBeVisible();
  });
});""",
            "dependencies": ["@playwright/test"],
            "test_framework": "playwright",
            "browser_config": {
                "browsers": ["chromium", "firefox", "webkit"],
                "headless": True,
                "viewport": {"width": 1280, "height": 720}
            },
            "optimization_notes": [
                "Created LoginPage class for better code organization",
                "Improved selector strategies with data-testid",
                "Added reusable login method to reduce duplication",
                "Enhanced test structure with beforeEach setup"
            ]
        }
        
        # Mock the process_message method
        agent.process_message = AsyncMock(return_value=json.dumps(json_response))
        
        # Call the optimize_javascript_code method
        result = await agent.optimize_javascript_code([sample_javascript_file])
        
        # Verify the result
        assert len(result) == 1
        optimized_file = result[0]
        assert isinstance(optimized_file, JavaScriptFile)
        assert "class LoginPage" in optimized_file.content
        assert "async login(username, password)" in optimized_file.content
        assert hasattr(optimized_file, 'optimization_notes')
        assert len(optimized_file.optimization_notes) == 4
        
        # Verify process_message was called with the right prompt
        agent.process_message.assert_called_once()
        call_args = agent.process_message.call_args[0][0]
        assert "optimize" in call_args.lower()
        assert sample_javascript_file.content in call_args
    
    @pytest.mark.asyncio
    async def test_validate_javascript_syntax_success(self, agent, sample_javascript_file):
        """Test successful JavaScript syntax validation."""
        # Sample JSON response
        json_response = {
            "is_valid": True,
            "syntax_score": 90,
            "errors": [],
            "suggestions": [
                {
                    "file": "user_login.spec.js",
                    "line": 5,
                    "type": "improvement",
                    "message": "Consider using page object pattern for better maintainability",
                    "example": "class LoginPage { ... }"
                }
            ],
            "statistics": {
                "total_files": 1,
                "total_lines": 25,
                "test_count": 2,
                "dependency_count": 1
            },
            "best_practices_score": 85,
            "maintainability_score": 80,
            "performance_score": 90
        }
        
        # Mock the process_message method
        agent.process_message = AsyncMock(return_value=json.dumps(json_response))
        
        # Call the validate_javascript_syntax method
        result = await agent.validate_javascript_syntax([sample_javascript_file])
        
        # Verify the result
        assert isinstance(result, dict)
        assert result["is_valid"] is True
        assert result["syntax_score"] == 90
        assert len(result["errors"]) == 0
        assert len(result["suggestions"]) == 1
        assert result["statistics"]["total_files"] == 1
        assert result["statistics"]["test_count"] == 2
        assert result["best_practices_score"] == 85
        assert result["maintainability_score"] == 80
        assert result["performance_score"] == 90
        
        # Verify process_message was called with the right prompt
        agent.process_message.assert_called_once()
        call_args = agent.process_message.call_args[0][0]
        assert "validate" in call_args.lower()
        assert sample_javascript_file.content in call_args
    
    @pytest.mark.asyncio
    async def test_validate_javascript_syntax_with_errors(self, agent, sample_javascript_file):
        """Test JavaScript syntax validation with errors."""
        # Sample JSON response with errors
        json_response = {
            "is_valid": False,
            "syntax_score": 60,
            "errors": [
                {
                    "file": "user_login.spec.js",
                    "line": 10,
                    "type": "syntax",
                    "message": "Missing semicolon",
                    "severity": "error"
                },
                {
                    "file": "user_login.spec.js",
                    "line": 15,
                    "type": "logic",
                    "message": "Potential race condition in async operation",
                    "severity": "warning"
                }
            ],
            "suggestions": [
                {
                    "file": "user_login.spec.js",
                    "line": 10,
                    "type": "improvement",
                    "message": "Add semicolon at end of statement",
                    "example": "await page.click('[data-testid=\"login-button\"]');"
                }
            ],
            "statistics": {
                "total_files": 1,
                "total_lines": 25,
                "test_count": 2,
                "dependency_count": 1
            },
            "best_practices_score": 70,
            "maintainability_score": 65,
            "performance_score": 75
        }
        
        # Mock the process_message method
        agent.process_message = AsyncMock(return_value=json.dumps(json_response))
        
        # Call the validate_javascript_syntax method
        result = await agent.validate_javascript_syntax([sample_javascript_file])
        
        # Verify the result
        assert isinstance(result, dict)
        assert result["is_valid"] is False
        assert result["syntax_score"] == 60
        assert len(result["errors"]) == 2
        assert result["errors"][0]["type"] == "syntax"
        assert result["errors"][0]["severity"] == "error"
        assert result["errors"][1]["type"] == "logic"
        assert result["errors"][1]["severity"] == "warning"
    
    @pytest.mark.asyncio
    async def test_generate_test_utilities_success(self, agent, sample_javascript_file):
        """Test successful test utilities generation."""
        # Sample JSON response
        json_response = {
            "utilities": {
                "test-helpers.js": {
                    "description": "Common test helper functions",
                    "content": """// Test helper functions
export class TestHelpers {
  static async waitForElement(page, selector, timeout = 5000) {
    await page.waitForSelector(selector, { timeout });
  }

  static async fillForm(page, formData) {
    for (const [selector, value] of Object.entries(formData)) {
      await page.fill(selector, value);
    }
  }

  static async assertError(page, errorSelector) {
    await expect(page.locator(errorSelector)).toBeVisible();
  }
}""",
                    "exports": ["TestHelpers"]
                },
                "page-objects.js": {
                    "description": "Base page object classes",
                    "content": """// Base page object class
export class BasePage {
  constructor(page) {
    this.page = page;
  }

  async goto(url) {
    await this.page.goto(url);
  }

  async waitForLoad() {
    await this.page.waitForLoadState('networkidle');
  }
}

export class LoginPage extends BasePage {
  constructor(page) {
    super(page);
    this.usernameInput = page.locator('[data-testid="username"]');
    this.passwordInput = page.locator('[data-testid="password"]');
    this.loginButton = page.locator('[data-testid="login-button"]');
  }

  async login(username, password) {
    await this.usernameInput.fill(username);
    await this.passwordInput.fill(password);
    await this.loginButton.click();
  }
}""",
                    "exports": ["BasePage", "LoginPage"]
                }
            },
            "setup_files": {
                "global-setup.js": {
                    "description": "Global test setup",
                    "content": """// Global setup for tests
module.exports = async (config) => {
  console.log('Setting up tests...');
  // Add global setup logic here
};"""
                }
            },
            "package_json_additions": {
                "scripts": {
                    "test": "playwright test",
                    "test:headed": "playwright test --headed",
                    "test:debug": "playwright test --debug"
                },
                "devDependencies": {
                    "@playwright/test": "^1.40.0"
                }
            }
        }
        
        # Mock the process_message method
        agent.process_message = AsyncMock(return_value=json.dumps(json_response))
        
        # Call the generate_test_utilities method
        result = await agent.generate_test_utilities([sample_javascript_file])
        
        # Verify the result
        assert isinstance(result, dict)
        assert "test-helpers.js" in result
        assert "page-objects.js" in result
        assert "global-setup.js" in result
        assert "package.json.additions" in result
        
        # Verify content
        assert "class TestHelpers" in result["test-helpers.js"]
        assert "class BasePage" in result["page-objects.js"]
        assert "class LoginPage" in result["page-objects.js"]
        assert "module.exports = async" in result["global-setup.js"]
        
        # Verify package.json additions
        package_additions = json.loads(result["package.json.additions"])
        assert "scripts" in package_additions
        assert "test" in package_additions["scripts"]
        assert "devDependencies" in package_additions
    
    @pytest.mark.asyncio
    async def test_generate_package_json_success(self, agent, sample_javascript_file):
        """Test successful package.json generation."""
        # Sample package.json response
        package_json_content = """{
  "name": "e2e-tests",
  "version": "1.0.0",
  "description": "End-to-end test automation project",
  "main": "index.js",
  "scripts": {
    "test": "playwright test",
    "test:headed": "playwright test --headed",
    "test:debug": "playwright test --debug",
    "test:report": "playwright show-report"
  },
  "devDependencies": {
    "@playwright/test": "^1.40.0",
    "eslint": "^8.0.0",
    "prettier": "^3.0.0"
  },
  "engines": {
    "node": ">=16.0.0"
  }
}"""
        
        # Mock the process_message method
        agent.process_message = AsyncMock(return_value=package_json_content)
        
        # Call the generate_package_json method
        result = await agent.generate_package_json([sample_javascript_file], "my-test-project")
        
        # Verify the result
        assert isinstance(result, str)
        
        # Parse and verify JSON structure
        package_data = json.loads(result)
        assert package_data["name"] == "e2e-tests"
        assert "scripts" in package_data
        assert "test" in package_data["scripts"]
        assert "devDependencies" in package_data
        assert "@playwright/test" in package_data["devDependencies"]
        
        # Verify process_message was called with the right prompt
        agent.process_message.assert_called_once()
        call_args = agent.process_message.call_args[0][0]
        assert "package.json" in call_args
        assert "my-test-project" in call_args
    
    @pytest.mark.asyncio
    async def test_generate_test_utilities_empty_input(self, agent):
        """Test handling of empty input for utilities generation."""
        with pytest.raises((AgentError, AgentRetryError)):
            await agent.generate_test_utilities([])
    
    @pytest.mark.asyncio
    async def test_generate_package_json_empty_input(self, agent):
        """Test handling of empty input for package.json generation."""
        with pytest.raises((AgentError, AgentRetryError)):
            await agent.generate_package_json([])
    
    @pytest.mark.asyncio
    async def test_process_response(self, agent):
        """Test process_response method."""
        response = "Test response"
        processed = await agent.process_response(response)
        assert processed == response  # Should return the same response
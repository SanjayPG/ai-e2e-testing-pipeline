# MCP Playwright Input Format

This document explains the input format expected by the Model Context Protocol (MCP) server for Playwright test execution.

## Overview

The MCP server receives test execution requests via JSON-RPC and expects a specific input structure for the `playwright_run` tool. The input includes test files, configuration, and execution options.

## Complete MCP Request Structure

### JSON-RPC Wrapper

```json
{
  "jsonrpc": "2.0",
  "id": 123,
  "method": "tools/call",
  "params": {
    "name": "playwright_run",
    "arguments": {
      "test_files": [...],
      "config": {...}
    }
  }
}
```

### Test Files Structure

The `test_files` array contains objects with the following structure:

```json
{
  "filename": "auth.spec.js",
  "content": "// Playwright test code here",
  "type": "test",
  "metadata": {
    "explanation": "Test description",
    "created_at": "2025-01-20T10:30:00Z"
  },
  "page_objects": [
    {
      "filename": "LoginPage.js",
      "content": "// Page object code here",
      "type": "page_object"
    }
  ],
  "helpers": {
    "filename": "helpers.js",
    "content": "// Helper functions code here",
    "type": "helper"
  },
  "dependencies": {
    "@playwright/test": "^1.40.0",
    "other-package": "^1.0.0"
  }
}
```

### Configuration Structure

The `config` object contains Playwright execution settings:

```json
{
  "browser": "chromium",
  "headless": true,
  "screenshot": "only-on-failure",
  "video": "retain-on-failure",
  "timeout": 30000
}
```

## Complete Example

Here's a complete MCP request example:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "tools/call",
  "params": {
    "name": "playwright_run",
    "arguments": {
      "test_files": [
        {
          "filename": "login.spec.js",
          "content": "const { test, expect } = require('@playwright/test');\nconst { LoginPage } = require('./LoginPage');\nconst { waitForPageLoad } = require('./helpers');\n\ntest.describe('User Login', () => {\n  let loginPage;\n\n  test.beforeEach(async ({ page }) => {\n    await page.goto('https://example.com/login');\n    loginPage = new LoginPage(page);\n    await waitForPageLoad(page);\n  });\n\n  test('successful login with valid credentials', async ({ page }) => {\n    await loginPage.login('testuser', 'password123');\n    await expect(page).toHaveURL(/dashboard/);\n  });\n\n  test('failed login with invalid credentials', async ({ page }) => {\n    await loginPage.login('testuser', 'wrongpassword');\n    await expect(loginPage.errorMessage).toBeVisible();\n  });\n});",
          "type": "test",
          "metadata": {
            "explanation": "Tests for user login functionality including positive and negative scenarios",
            "created_at": "2025-01-20T10:30:00Z"
          },
          "page_objects": [
            {
              "filename": "LoginPage.js",
              "content": "class LoginPage {\n  constructor(page) {\n    this.page = page;\n    this.usernameInput = page.locator('[data-testid=\"username\"]');\n    this.passwordInput = page.locator('[data-testid=\"password\"]');\n    this.loginButton = page.locator('[data-testid=\"login-button\"]');\n    this.errorMessage = page.locator('[data-testid=\"error-message\"]');\n  }\n\n  async login(username, password) {\n    await this.usernameInput.fill(username);\n    await this.passwordInput.fill(password);\n    await this.loginButton.click();\n  }\n\n  async getErrorMessage() {\n    return await this.errorMessage.textContent();\n  }\n}\n\nmodule.exports = { LoginPage };",
              "type": "page_object"
            }
          ],
          "helpers": {
            "filename": "helpers.js",
            "content": "/**\n * Wait for page to fully load\n * @param {Page} page - Playwright page object\n * @param {number} timeout - Timeout in milliseconds\n */\nconst waitForPageLoad = async (page, timeout = 30000) => {\n  await Promise.all([\n    page.waitForLoadState('networkidle', { timeout }),\n    page.waitForLoadState('domcontentloaded', { timeout })\n  ]);\n};\n\n/**\n * Take screenshot with timestamp\n * @param {Page} page - Playwright page object\n * @param {string} name - Screenshot name\n */\nconst takeScreenshot = async (page, name) => {\n  const timestamp = new Date().toISOString().replace(/[:.]/g, '-');\n  await page.screenshot({ path: `screenshots/${name}-${timestamp}.png` });\n};\n\nmodule.exports = {\n  waitForPageLoad,\n  takeScreenshot\n};",
            "type": "helper"
          },
          "dependencies": {
            "@playwright/test": "^1.40.0",
            "dotenv": "^16.0.0"
          }
        }
      ],
      "config": {
        "browser": "chromium",
        "headless": true,
        "screenshot": "only-on-failure",
        "video": "retain-on-failure",
        "timeout": 30000
      }
    }
  }
}
```

## Field Descriptions

### Test File Fields

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `filename` | string | Yes | Name of the test file (e.g., "login.spec.js") |
| `content` | string | Yes | Complete Playwright test code |
| `type` | string | Yes | Always "test" for main test files |
| `metadata` | object | No | Additional information about the test |
| `metadata.explanation` | string | No | Human-readable description of what the test does |
| `metadata.created_at` | string | No | ISO timestamp of when the test was created |
| `page_objects` | array | No | Array of page object files |
| `helpers` | object | No | Helper functions file |
| `dependencies` | object | No | npm dependencies required for the test |

### Page Object Fields

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `filename` | string | Yes | Name of the page object file (e.g., "LoginPage.js") |
| `content` | string | Yes | Page object class code |
| `type` | string | Yes | Always "page_object" |

### Helper Fields

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `filename` | string | Yes | Name of the helper file (e.g., "helpers.js") |
| `content` | string | Yes | Helper functions code |
| `type` | string | Yes | Always "helper" |

### Configuration Fields

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `browser` | string | "chromium" | Browser to use ("chromium", "firefox", "webkit") |
| `headless` | boolean | true | Whether to run in headless mode |
| `screenshot` | string | "only-on-failure" | Screenshot policy ("on", "off", "only-on-failure") |
| `video` | string | "retain-on-failure" | Video recording policy ("on", "off", "retain-on-failure") |
| `timeout` | number | 30000 | Test timeout in milliseconds |

## MCP Response Format

The MCP server responds with the following structure:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "success": true,
    "execution": {
      "stats": {
        "total": 2,
        "passed": 2,
        "failed": 0,
        "skipped": 0,
        "duration": 15500
      },
      "test_results": [
        {
          "title": "successful login with valid credentials",
          "status": "passed",
          "duration": 8200,
          "error": null
        },
        {
          "title": "failed login with invalid credentials",
          "status": "passed",
          "duration": 7300,
          "error": null
        }
      ],
      "stdout": "Running 2 tests using 1 worker\n\n  ✓ successful login with valid credentials (8s)\n  ✓ failed login with invalid credentials (7s)\n\n  2 passed (16s)",
      "stderr": "",
      "return_code": 0
    },
    "error_message": null
  }
}
```

## Code Generation Example

Here's how the E2E Testing Flow application generates MCP input:

```python
def _prepare_test_files_for_mcp(self, js_files: List[JavaScriptFile]) -> List[Dict[str, Any]]:
    """Prepare test files for MCP server execution."""
    prepared_files = []
    
    for js_file in js_files:
        file_data = {
            "filename": js_file.filename,
            "content": js_file.code,
            "type": "test",
            "metadata": {
                "explanation": js_file.explanation,
                "created_at": js_file.created_at.isoformat() if js_file.created_at else None
            }
        }
        
        # Add page objects
        if js_file.page_objects:
            file_data["page_objects"] = []
            for page_obj in js_file.page_objects:
                file_data["page_objects"].append({
                    "filename": page_obj["filename"],
                    "content": page_obj["code"],
                    "type": "page_object"
                })
        
        # Add helpers
        if js_file.helpers and js_file.helpers.get("code"):
            file_data["helpers"] = {
                "filename": js_file.helpers["filename"],
                "content": js_file.helpers["code"],
                "type": "helper"
            }
        
        # Add dependencies
        if js_file.package_json:
            file_data["dependencies"] = js_file.package_json
        
        prepared_files.append(file_data)
    
    return prepared_files
```

## Usage in Different Scenarios

### Simple Test (No Page Objects)

```json
{
  "test_files": [
    {
      "filename": "simple.spec.js",
      "content": "const { test, expect } = require('@playwright/test');\n\ntest('simple test', async ({ page }) => {\n  await page.goto('https://example.com');\n  await expect(page).toHaveTitle(/Example/);\n});",
      "type": "test",
      "dependencies": {
        "@playwright/test": "^1.40.0"
      }
    }
  ],
  "config": {
    "browser": "chromium",
    "headless": true
  }
}
```

### Complex Test Suite

```json
{
  "test_files": [
    {
      "filename": "e2e-suite.spec.js",
      "content": "// Complex test suite with multiple scenarios",
      "type": "test",
      "page_objects": [
        {
          "filename": "HomePage.js",
          "content": "// Home page object",
          "type": "page_object"
        },
        {
          "filename": "ProductPage.js", 
          "content": "// Product page object",
          "type": "page_object"
        }
      ],
      "helpers": {
        "filename": "testUtils.js",
        "content": "// Test utilities",
        "type": "helper"
      },
      "dependencies": {
        "@playwright/test": "^1.40.0",
        "faker": "^8.0.0",
        "dotenv": "^16.0.0"
      }
    }
  ],
  "config": {
    "browser": "chromium",
    "headless": false,
    "screenshot": "on",
    "video": "on",
    "timeout": 60000
  }
}
```

## Error Handling

If the MCP request is malformed, the server responds with an error:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "error": {
    "code": -32602,
    "message": "Invalid params",
    "data": {
      "details": "Missing required field: test_files"
    }
  }
}
```

## Best Practices

1. **File Organization**: Keep test files, page objects, and helpers well-organized
2. **Dependencies**: Only include necessary dependencies to reduce setup time
3. **Content Size**: Keep individual file content reasonable (< 10KB per file)
4. **Metadata**: Include meaningful explanations for better debugging
5. **Configuration**: Use appropriate timeouts and browser settings for your tests
6. **Error Handling**: Always check the MCP response for errors before processing results
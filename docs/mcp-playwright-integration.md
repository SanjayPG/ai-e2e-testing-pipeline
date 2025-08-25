# MCP Playwright Integration

This document explains how to use the Model Context Protocol (MCP) server integration for Playwright test execution in the E2E Testing Flow application.

## Overview

The Test Executor Agent supports two execution modes:
1. **Direct Execution**: Runs Playwright tests directly using subprocess
2. **MCP Server Integration**: Executes tests via an MCP server using JSON-RPC protocol over stdio

## MCP Server Setup

The MCP integration supports multiple configuration methods, prioritized for different deployment scenarios:

### Configuration Priority (Highest to Lowest)

1. **Environment Variables** (Best for server deployments)
2. **Application Config Files** (Best for server deployments)
3. **Kiro IDE Workspace Config** (Development only)
4. **Kiro IDE User Config** (Development only)
5. **Default Values**

### 1. Environment Variables (Recommended for Server Deployment)

```bash
# MCP command (default: npx)
export MCP_PLAYWRIGHT_COMMAND="uvx"

# MCP arguments (comma-separated, default: @playwright/mcp@latest)
export MCP_PLAYWRIGHT_ARGS="playwright-mcp-server@latest,--verbose"

# Request timeout in seconds (default: 300)
export MCP_PLAYWRIGHT_TIMEOUT="600"

# Disable MCP integration
export MCP_PLAYWRIGHT_DISABLED="false"
```

### 2. Application Config Files (Server Deployment)

**Option A: Dedicated MCP config file** (`config/mcp.json`):
```json
{
  "mcpServers": {
    "playwright": {
      "command": "uvx",
      "args": ["playwright-mcp-server@latest"],
      "timeout": 600,
      "disabled": false
    }
  }
}
```

**Option B: Main application config** (`config.json`):
```json
{
  "app_name": "e2e-testing-flow",
  "mcp": {
    "playwright": {
      "command": "npx",
      "args": ["@playwright/mcp@latest"],
      "timeout": 300
    }
  },
  "other_settings": "..."
}
```

**Option C: Alternative format** (`settings/mcp.json`):
```json
{
  "playwright_mcp": {
    "command": "docker",
    "args": ["run", "--rm", "playwright-mcp:latest"],
    "timeout": 900
  }
}
```

**Option D: Application settings integration**:
```python
# In your settings.py or config.py
class Settings(BaseSettings):
    mcp_playwright_config: Dict[str, Any] = {
        "command": "uvx",
        "args": ["playwright-mcp-server@latest"],
        "timeout": 600,
        "disabled": False
    }
```

### 3. Kiro IDE Config Files (Development Only)

**Workspace Level** (`.kiro/settings/mcp.json`):
```json
{
  "mcpServers": {
    "playwright": {
      "command": "npx",
      "args": ["@playwright/mcp@latest"],
      "disabled": false,
      "timeout": 300
    }
  }
}
```

**User Level** (`~/.kiro/settings/mcp.json`):
```json
{
  "mcpServers": {
    "playwright": {
      "command": "uvx",
      "args": ["playwright-mcp-server@latest"],
      "env": {
        "PLAYWRIGHT_BROWSERS_PATH": "/path/to/browsers"
      },
      "disabled": false
    }
  }
}
```

### MCP Server Protocol

The MCP server communicates via JSON-RPC over stdio. The server should implement the following tools:

#### Initialize Request

First, the client sends an initialization request:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2024-11-05",
    "capabilities": {
      "tools": {}
    },
    "clientInfo": {
      "name": "e2e-testing-flow",
      "version": "1.0.0"
    }
  }
}
```

#### Tool Call: playwright_run

Execute Playwright tests using the `playwright_run` tool:

**Request:**
```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "playwright_run",
    "arguments": {
      "test_files": [
        {
          "filename": "auth.spec.js",
          "content": "// Playwright test code",
          "type": "test",
          "metadata": {
            "explanation": "Test description",
            "created_at": "2025-01-01T00:00:00Z"
          },
          "page_objects": [
            {
              "filename": "LoginPage.js",
              "content": "// Page object code",
              "type": "page_object"
            }
          ],
          "helpers": {
            "filename": "helpers.js",
            "content": "// Helper functions",
            "type": "helper"
          },
          "dependencies": {
            "@playwright/test": "^1.40.0"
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

**Response:**
```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "success": true,
    "execution": {
      "stats": {
        "total": 5,
        "passed": 4,
        "failed": 1,
        "skipped": 0,
        "duration": 25000
      },
      "test_results": [
        {
          "title": "Test name",
          "status": "passed",
          "duration": 5000,
          "error": null
        }
      ],
      "stdout": "Test execution output",
      "stderr": "Error output",
      "return_code": 0
    },
    "error_message": null
  }
}
```

#### List Tools

Get available tools from the MCP server:

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/list"
}
```

## Usage Examples

### Basic Usage

```python
from src.agents.test_executor import TestExecutorAgent
from src.core.models import JavaScriptFile, ExecutionMode

# Create test executor agent
executor = TestExecutorAgent()

# Create JavaScript test file
js_file = JavaScriptFile(
    filename="example.spec.js",
    code="""
    const { test, expect } = require('@playwright/test');
    
    test('example test', async ({ page }) => {
        await page.goto('https://example.com');
        await expect(page).toHaveTitle(/Example/);
    });
    """,
    page_objects=[],
    helpers={},
    package_json={"dependencies": {"@playwright/test": "^1.40.0"}},
    explanation="Example test for demonstration"
)

# Execute via MCP server
result = await executor.execute_playwright_tests(
    js_files=[js_file],
    execution_mode=ExecutionMode.MCP,
    config_options={
        "browser": "chromium",
        "headless": True,
        "screenshot": "only-on-failure"
    }
)

print(f"Execution successful: {result.success}")
print(f"Total tests: {result.total_tests}")
print(f"Passed: {result.passed_tests}")
print(f"Failed: {result.failed_tests}")
```

### With Fallback to Direct Execution

```python
# The agent automatically falls back to direct execution if MCP fails
try:
    result = await executor.execute_playwright_tests(
        js_files=[js_file],
        execution_mode=ExecutionMode.MCP
    )
except Exception as e:
    print(f"Execution failed: {e}")
    # The agent will have already attempted fallback to direct execution
```

### Configuration via Config File

You can also configure MCP settings in your application config:

```python
# In your config.py or settings
class Settings(BaseSettings):
    mcp_playwright: Dict[str, Any] = {
        "server_url": "http://localhost:3000",
        "timeout": 300,
        "api_key": None,
        "retry_attempts": 3,
        "retry_delay": 1.0
    }
```

## Error Handling

The MCP integration includes comprehensive error handling:

1. **Connection Errors**: Automatic fallback to direct execution
2. **Timeout Errors**: Configurable timeout with retry logic
3. **Server Errors**: Detailed error reporting and logging
4. **Result Parsing Errors**: Graceful handling of malformed responses

## Benefits of MCP Integration

1. **Scalability**: Distribute test execution across multiple servers
2. **Resource Management**: Better control over test execution resources
3. **Remote Execution**: Run tests on dedicated test infrastructure
4. **Monitoring**: Enhanced logging and monitoring capabilities
5. **Flexibility**: Easy switching between execution modes

## Troubleshooting

### Common Issues

1. **Connection Refused**: Check if MCP server is running and accessible
2. **Timeout Errors**: Increase timeout values or check server performance
3. **Authentication Errors**: Verify API key configuration
4. **Result Format Errors**: Ensure MCP server returns expected JSON format

### Debug Mode

Enable debug logging to troubleshoot MCP integration issues:

```python
import logging
logging.getLogger('agents.testexecutor').setLevel(logging.DEBUG)
```

### Health Check

Test MCP server connectivity:

```python
from src.agents.test_executor import PlaywrightMCPClient

async def check_mcp_health():
    client = PlaywrightMCPClient("http://localhost:3000")
    is_healthy = await client.health_check()
    print(f"MCP server healthy: {is_healthy}")
```

## Server Deployment Guide

### Deployment Scenarios

#### 1. Docker Container Deployment

**Dockerfile example:**
```dockerfile
FROM python:3.11-slim

# Install Node.js and npm for MCP server
RUN apt-get update && apt-get install -y nodejs npm

# Install Python dependencies
COPY requirements.txt .
RUN pip install -r requirements.txt

# Install MCP server globally
RUN npm install -g @playwright/mcp@latest

# Copy application code
COPY . /app
WORKDIR /app

# Set MCP configuration via environment variables
ENV MCP_PLAYWRIGHT_COMMAND="npx"
ENV MCP_PLAYWRIGHT_ARGS="@playwright/mcp@latest"
ENV MCP_PLAYWRIGHT_TIMEOUT="600"
ENV MCP_PLAYWRIGHT_DISABLED="false"

CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

**docker-compose.yml example:**
```yaml
version: '3.8'
services:
  e2e-testing-flow:
    build: .
    ports:
      - "8000:8000"
    environment:
      - MCP_PLAYWRIGHT_COMMAND=uvx
      - MCP_PLAYWRIGHT_ARGS=playwright-mcp-server@latest
      - MCP_PLAYWRIGHT_TIMEOUT=900
      - OPENAI_API_KEY=${OPENAI_API_KEY}
    volumes:
      - ./config:/app/config:ro
```

#### 2. Kubernetes Deployment

**ConfigMap for MCP settings:**
```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: mcp-config
data:
  mcp.json: |
    {
      "mcpServers": {
        "playwright": {
          "command": "uvx",
          "args": ["playwright-mcp-server@latest"],
          "timeout": 600,
          "disabled": false
        }
      }
    }
```

**Deployment with environment variables:**
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: e2e-testing-flow
spec:
  replicas: 3
  selector:
    matchLabels:
      app: e2e-testing-flow
  template:
    metadata:
      labels:
        app: e2e-testing-flow
    spec:
      containers:
      - name: app
        image: e2e-testing-flow:latest
        env:
        - name: MCP_PLAYWRIGHT_COMMAND
          value: "uvx"
        - name: MCP_PLAYWRIGHT_ARGS
          value: "playwright-mcp-server@latest,--verbose"
        - name: MCP_PLAYWRIGHT_TIMEOUT
          value: "900"
        - name: MCP_PLAYWRIGHT_DISABLED
          value: "false"
        volumeMounts:
        - name: config-volume
          mountPath: /app/config
          readOnly: true
      volumes:
      - name: config-volume
        configMap:
          name: mcp-config
```

#### 3. Traditional Server Deployment

**systemd service file** (`/etc/systemd/system/e2e-testing-flow.service`):
```ini
[Unit]
Description=E2E Testing Flow Service
After=network.target

[Service]
Type=simple
User=app
WorkingDirectory=/opt/e2e-testing-flow
Environment=MCP_PLAYWRIGHT_COMMAND=uvx
Environment=MCP_PLAYWRIGHT_ARGS=playwright-mcp-server@latest
Environment=MCP_PLAYWRIGHT_TIMEOUT=600
Environment=OPENAI_API_KEY=your-api-key
ExecStart=/opt/e2e-testing-flow/venv/bin/python -m uvicorn main:app --host 0.0.0.0 --port 8000
Restart=always

[Install]
WantedBy=multi-user.target
```

### Configuration Best Practices for Server Deployment

#### 1. Environment Variables (Recommended)

```bash
# Production environment variables
export MCP_PLAYWRIGHT_COMMAND="uvx"
export MCP_PLAYWRIGHT_ARGS="playwright-mcp-server@latest"
export MCP_PLAYWRIGHT_TIMEOUT="900"
export MCP_PLAYWRIGHT_DISABLED="false"

# For containerized environments
export PLAYWRIGHT_BROWSERS_PATH="/opt/playwright-browsers"
export PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD="1"
```

#### 2. Configuration Files

**Create `/app/config/mcp.json`:**
```json
{
  "mcpServers": {
    "playwright": {
      "command": "uvx",
      "args": ["playwright-mcp-server@latest"],
      "timeout": 900,
      "disabled": false,
      "env": {
        "PLAYWRIGHT_BROWSERS_PATH": "/opt/playwright-browsers"
      }
    }
  }
}
```

#### 3. Application Settings Integration

```python
# settings.py
from pydantic_settings import BaseSettings
from typing import Dict, Any

class Settings(BaseSettings):
    # MCP Configuration for server deployment
    mcp_playwright_config: Dict[str, Any] = {
        "command": "uvx",
        "args": ["playwright-mcp-server@latest"],
        "timeout": 900,
        "disabled": False
    }
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
```

### Deployment Checklist

#### Pre-deployment Requirements

- [ ] Node.js and npm/uvx installed on server
- [ ] Python dependencies installed
- [ ] MCP server package available (`@playwright/mcp@latest` or `playwright-mcp-server@latest`)
- [ ] Playwright browsers installed (if using direct execution fallback)
- [ ] Environment variables configured
- [ ] Configuration files in place

#### Runtime Verification

```python
# Health check endpoint
@app.get("/health/mcp")
async def mcp_health_check():
    from src.agents.test_executor import TestExecutorAgent
    
    executor = TestExecutorAgent()
    config = executor._get_mcp_config()
    
    return {
        "mcp_enabled": not config.get("disabled", False),
        "mcp_command": config.get("command"),
        "mcp_args": config.get("args"),
        "mcp_timeout": config.get("timeout"),
        "config_source": "environment" if os.getenv("MCP_PLAYWRIGHT_COMMAND") else "file"
    }
```

### Troubleshooting Server Deployment

#### Common Issues

1. **MCP Server Not Found**:
   ```bash
   # Verify MCP server installation
   npx @playwright/mcp@latest --version
   # or
   uvx playwright-mcp-server@latest --version
   ```

2. **Permission Issues**:
   ```bash
   # Ensure proper permissions for MCP server execution
   chmod +x /usr/local/bin/uvx
   ```

3. **Environment Variable Issues**:
   ```python
   # Debug configuration loading
   import os
   print("MCP Command:", os.getenv("MCP_PLAYWRIGHT_COMMAND"))
   print("MCP Args:", os.getenv("MCP_PLAYWRIGHT_ARGS"))
   ```

#### Monitoring and Logging

```python
# Enhanced logging for production
import logging

# Configure MCP-specific logging
mcp_logger = logging.getLogger('agents.testexecutor')
mcp_logger.setLevel(logging.INFO)

# Add structured logging
handler = logging.StreamHandler()
formatter = logging.Formatter(
    '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
handler.setFormatter(formatter)
mcp_logger.addHandler(handler)
```

## Implementation Notes

- The MCP client uses JSON-RPC over stdio communication
- Automatic process management with proper cleanup
- Comprehensive test coverage for all MCP functionality
- Thread-safe implementation for concurrent executions
- Proper resource cleanup and connection management
- Configuration priority system ensures deployment flexibility
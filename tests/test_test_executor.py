"""Tests for Test Executor Agent."""

import asyncio
import json
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch, mock_open

import pytest
import pytest_asyncio

from src.agents.test_executor import TestExecutorAgent
from src.agents.base import AgentError
from src.agents.error_handling import AgentRetryError
from src.core.models import JavaScriptFile, TestExecutionResult, ExecutionMode


class TestTestExecutorAgent:
    """Test cases for TestExecutorAgent."""
    
    @pytest_asyncio.fixture
    async def agent(self):
        """Create a test agent instance."""
        with patch('src.agents.base.AsyncOpenAI'), \
             patch.dict('os.environ', {'OPENAI_API_KEY': 'sk-test-key-123456789', 'OPENAI_MODEL': 'gpt-4'}):
            agent = TestExecutorAgent()
            yield agent
    
    @pytest.fixture
    def js_file(self):
        """Create a sample JavaScript file for testing."""
        return JavaScriptFile(
            filename="auth.spec.js",
            code="""const { test, expect } = require('@playwright/test');

test.describe('User Authentication', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('http://example.com');
  });

  test('Successful login with valid credentials', async ({ page }) => {
    await page.fill('#username', 'testuser');
    await page.fill('#password', 'password123');
    await page.click('#login-button');
    await expect(page).toHaveURL(/dashboard/);
  });

  test('Failed login with invalid password', async ({ page }) => {
    await page.fill('#username', 'testuser');
    await page.fill('#password', 'wrongpassword');
    await page.click('#login-button');
    await expect(page.locator('.error-message')).toBeVisible();
  });
});""",
            page_objects=[
                {
                    "filename": "LoginPage.js",
                    "code": """class LoginPage {
  constructor(page) {
    this.page = page;
    this.usernameInput = page.locator('#username');
    this.passwordInput = page.locator('#password');
    this.loginButton = page.locator('#login-button');
    this.errorMessage = page.locator('.error-message');
  }

  async navigate() {
    await this.page.goto('http://example.com/login');
  }

  async login(username, password) {
    await this.usernameInput.fill(username);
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
                    "@playwright/test": "^1.30.0"
                }
            },
            explanation="This test implements the authentication scenarios using Playwright."
        )
    
    @pytest.fixture
    def execution_result(self):
        """Create a sample test execution result."""
        return TestExecutionResult(
            success=True,
            total_tests=2,
            passed_tests=2,
            failed_tests=0,
            skipped_tests=0,
            execution_time=15.5,
            test_results=[
                {
                    "title": "Successful login with valid credentials",
                    "status": "passed",
                    "duration": 8.2,
                    "error": None
                },
                {
                    "title": "Failed login with invalid password",
                    "status": "passed",
                    "duration": 7.3,
                    "error": None
                }
            ],
            failed_test_details=[],
            error_message=None,
            stdout='{"stats": {"total": 2, "passed": 2, "failed": 0, "skipped": 0, "duration": 15500}}',
            stderr="",
            return_code=0,
            config_used={
                "browser": "chromium",
                "headless": True,
                "screenshot": "only-on-failure",
                "video": "retain-on-failure",
                "timeout": 30000
            },
            execution_mode=ExecutionMode.DIRECT
        )
    
    def test_initialization(self, agent):
        """Test agent initialization."""
        assert agent.name == "TestExecutor"
        assert "Test Executor Agent" in agent.system_message
        assert "Playwright test execution" in agent.system_message
        assert agent.execution_timeout == 300
    
    def test_custom_initialization(self):
        """Test agent initialization with custom parameters."""
        with patch('src.agents.base.AsyncOpenAI'), \
             patch.dict('os.environ', {'OPENAI_API_KEY': 'sk-test-key-123456789', 'OPENAI_MODEL': 'gpt-4'}):
            custom_message = "Custom system message"
            agent = TestExecutorAgent(
                name="CustomTestExecutor",
                system_message=custom_message,
                execution_timeout=600,
                description="Custom description"
            )
            
            assert agent.name == "CustomTestExecutor"
            assert agent.system_message == custom_message
            assert agent.execution_timeout == 600
            assert agent.description == "Custom description"
    
    def test_get_default_config(self, agent):
        """Test default configuration generation."""
        config = agent._get_default_config()
        
        assert config["browser"] == "chromium"
        assert config["headless"] is True
        assert config["screenshot"] == "only-on-failure"
        assert config["video"] == "retain-on-failure"
        assert config["timeout"] == 30000
    
    def test_generate_playwright_config(self, agent):
        """Test Playwright configuration generation."""
        config_options = {
            "browser": "firefox",
            "headless": False,
            "screenshot": "on",
            "video": "on",
            "timeout": 60000
        }
        
        config_content = agent._generate_playwright_config(config_options)
        
        assert "defineConfig" in config_content
        assert "firefox" in config_content
        assert "false" in config_content.lower()
        assert "60000" in config_content
        assert "json" in config_content
        assert "html" in config_content
    
    def test_generate_package_json(self, agent, js_file):
        """Test package.json generation."""
        package_json_content = agent._generate_package_json([js_file])
        package_json = json.loads(package_json_content)
        
        assert package_json["name"] == "playwright-test-execution"
        assert package_json["version"] == "1.0.0"
        assert "test" in package_json["scripts"]
        assert "@playwright/test" in package_json["dependencies"]
        assert "@playwright/test" in package_json["devDependencies"]
    
    @pytest.mark.asyncio
    async def test_execute_playwright_tests_empty_input(self, agent):
        """Test handling of empty input."""
        with pytest.raises((AgentError, AgentRetryError)):
            await agent.execute_playwright_tests([])
    
    @pytest.mark.asyncio
    async def test_execute_playwright_tests_unsupported_mode(self, agent, js_file):
        """Test handling of unsupported execution mode."""
        # Create a mock unsupported mode
        with patch('src.core.models.ExecutionMode') as mock_mode:
            mock_mode.UNSUPPORTED = "unsupported"
            
            with pytest.raises((AgentError, AgentRetryError)):
                await agent.execute_playwright_tests([js_file], execution_mode="unsupported")
    
    @pytest.mark.asyncio
    @patch('asyncio.create_subprocess_exec')
    @patch('tempfile.TemporaryDirectory')
    async def test_execute_direct_success(self, mock_temp_dir, mock_subprocess, agent, js_file):
        """Test successful direct execution."""
        # Mock temporary directory
        temp_path = Path("/tmp/test")
        mock_temp_dir.return_value.__enter__.return_value = str(temp_path)
        
        # Mock file operations
        with patch('pathlib.Path.write_text'), \
             patch('pathlib.Path.__truediv__', return_value=Path("/tmp/test/file")):
            
            # Mock npm version check
            npm_check_process = AsyncMock()
            npm_check_process.returncode = 0
            npm_check_process.communicate.return_value = (b"8.19.0", b"")
            
            # Mock npm install
            npm_install_process = AsyncMock()
            npm_install_process.returncode = 0
            npm_install_process.communicate.return_value = (b"installed", b"")
            
            # Mock playwright test execution
            playwright_process = AsyncMock()
            playwright_process.returncode = 0
            playwright_process.communicate.return_value = (
                b'{"stats": {"total": 2, "passed": 2, "failed": 0, "skipped": 0, "duration": 15500}}',
                b""
            )
            
            mock_subprocess.side_effect = [
                npm_check_process,
                npm_install_process,
                playwright_process
            ]
            
            # Execute tests
            result = await agent._execute_direct([js_file], agent._get_default_config())
            
            # Verify result
            assert isinstance(result, TestExecutionResult)
            assert result.success is True
            assert result.total_tests == 2
            assert result.passed_tests == 2
            assert result.failed_tests == 0
            assert result.execution_time == 15.5
    
    @pytest.mark.asyncio
    @patch('asyncio.create_subprocess_exec')
    async def test_install_dependencies_npm_not_available(self, mock_subprocess, agent):
        """Test handling when npm is not available."""
        # Mock npm check failure
        npm_check_process = AsyncMock()
        npm_check_process.returncode = 1
        npm_check_process.communicate.return_value = (b"", b"npm not found")
        
        mock_subprocess.return_value = npm_check_process
        
        with pytest.raises(AgentError, match="npm is not available"):
            await agent._install_dependencies(Path("/tmp/test"))
    
    @pytest.mark.asyncio
    @patch('asyncio.create_subprocess_exec')
    async def test_install_dependencies_install_failure(self, mock_subprocess, agent):
        """Test handling of npm install failure."""
        # Mock npm version check success
        npm_check_process = AsyncMock()
        npm_check_process.returncode = 0
        npm_check_process.communicate.return_value = (b"8.19.0", b"")
        
        # Mock npm install failure
        npm_install_process = AsyncMock()
        npm_install_process.returncode = 1
        npm_install_process.communicate.return_value = (b"", b"install failed")
        
        mock_subprocess.side_effect = [npm_check_process, npm_install_process]
        
        with pytest.raises(AgentError, match="Failed to install dependencies"):
            await agent._install_dependencies(Path("/tmp/test"))
    
    @pytest.mark.asyncio
    @patch('asyncio.create_subprocess_exec')
    async def test_install_dependencies_timeout(self, mock_subprocess, agent):
        """Test handling of npm install timeout."""
        # Mock npm version check success
        npm_check_process = AsyncMock()
        npm_check_process.returncode = 0
        npm_check_process.communicate.return_value = (b"8.19.0", b"")
        
        # Mock npm install timeout
        npm_install_process = AsyncMock()
        npm_install_process.communicate.side_effect = asyncio.TimeoutError()
        
        mock_subprocess.side_effect = [npm_check_process, npm_install_process]
        
        with pytest.raises(AgentError, match="npm install timed out"):
            await agent._install_dependencies(Path("/tmp/test"))
    
    @pytest.mark.asyncio
    @patch('asyncio.create_subprocess_exec')
    async def test_run_playwright_command_timeout(self, mock_subprocess, agent):
        """Test handling of Playwright command timeout."""
        # Mock playwright process that times out
        playwright_process = AsyncMock()
        playwright_process.communicate.side_effect = asyncio.TimeoutError()
        
        mock_subprocess.return_value = playwright_process
        
        with pytest.raises(AgentError, match="Test execution timed out"):
            await agent._run_playwright_command(
                Path("/tmp/test"),
                ["test.spec.js"],
                agent._get_default_config()
            )
    
    def test_parse_execution_results_json_success(self, agent):
        """Test parsing successful JSON execution results."""
        stdout = '{"stats": {"total": 3, "passed": 2, "failed": 1, "skipped": 0, "duration": 25000}, "suites": [{"specs": [{"tests": [{"title": "test1", "status": "passed", "duration": 10000}, {"title": "test2", "status": "failed", "duration": 15000, "error": {"message": "Assertion failed"}}]}]}]}'
        stderr = ""
        return_code = 1
        config_options = {"browser": "chromium", "headless": True}
        
        result = agent._parse_execution_results(stdout, stderr, return_code, config_options)
        
        assert isinstance(result, TestExecutionResult)
        assert result.success is False  # Because return_code != 0 and failed > 0
        assert result.total_tests == 3
        assert result.passed_tests == 2
        assert result.failed_tests == 1
        assert result.skipped_tests == 0
        assert result.execution_time == 25.0
        assert len(result.test_results) == 2
        assert len(result.failed_test_details) == 1
        assert result.failed_test_details[0]["title"] == "test2"
        assert result.failed_test_details[0]["error"] == "Assertion failed"
    
    def test_parse_execution_results_text_success(self, agent):
        """Test parsing text execution results."""
        stdout = """
        Running 5 tests
        
        ✓ test1 passed (2.5s)
        ✓ test2 passed (1.8s)
        ✗ test3 failed (3.2s)
        ✓ test4 passed (2.1s)
        - test5 skipped
        
        4 passed, 1 failed, 1 skipped
        Total time: 9.6s
        """
        stderr = ""
        return_code = 1
        config_options = {"browser": "chromium", "headless": True}
        
        result = agent._parse_execution_results(stdout, stderr, return_code, config_options)
        
        assert isinstance(result, TestExecutionResult)
        assert result.success is False  # Because failed_tests > 0
        # The regex parsing might pick up multiple numbers, so we check the main ones
        assert result.passed_tests == 4
        assert result.failed_tests == 1
        assert result.skipped_tests == 1
        assert result.execution_time == 9.6
    
    def test_parse_execution_results_parsing_error(self, agent):
        """Test handling of parsing errors."""
        stdout = "Invalid output that can't be parsed"
        stderr = "Some error occurred"
        return_code = 1
        config_options = {"browser": "chromium", "headless": True}
        
        result = agent._parse_execution_results(stdout, stderr, return_code, config_options)
        
        assert isinstance(result, TestExecutionResult)
        assert result.success is False
        assert result.total_tests == 0
        assert result.passed_tests == 0
        assert result.failed_tests == 0
        assert result.skipped_tests == 0
        # The error message should be the stderr when return_code != 0
        assert result.error_message == stderr
        assert result.stdout == stdout
        assert result.stderr == stderr
        assert result.return_code == return_code
    
    @pytest.mark.asyncio
    async def test_execute_via_mcp_success(self, agent, js_file):
        """Test successful MCP execution."""
        # Mock MCP server response
        mcp_response = {
            "success": True,
            "execution": {
                "stats": {
                    "total": 2,
                    "passed": 2,
                    "failed": 0,
                    "skipped": 0,
                    "duration": 15500  # milliseconds
                },
                "test_results": [
                    {
                        "title": "Successful login with valid credentials",
                        "status": "passed",
                        "duration": 8200,
                        "error": None
                    },
                    {
                        "title": "Failed login with invalid password",
                        "status": "passed",
                        "duration": 7300,
                        "error": None
                    }
                ],
                "stdout": "Test execution completed",
                "stderr": "",
                "return_code": 0
            }
        }
        
        # Mock the MCP client
        with patch('src.agents.test_executor.PlaywrightMCPClient') as mock_client_class:
            mock_client = AsyncMock()
            mock_client.execute_tests = AsyncMock(return_value=mcp_response)
            mock_client_class.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client_class.return_value.__aexit__ = AsyncMock(return_value=None)
            
            result = await agent._execute_via_mcp([js_file], agent._get_default_config())
            
            assert isinstance(result, TestExecutionResult)
            assert result.success is True
            assert result.total_tests == 2
            assert result.passed_tests == 2
            assert result.failed_tests == 0
            assert result.execution_time == 15.5  # Converted from ms to seconds
            assert result.execution_mode == ExecutionMode.MCP
            
            # Verify MCP client was called correctly
            mock_client_class.assert_called_once()
            mock_client.execute_tests.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_analyze_test_results_success(self, agent, execution_result):
        """Test successful test result analysis."""
        # Sample JSON response
        json_response = {
            "overall_assessment": "success",
            "performance_analysis": {
                "execution_speed": "normal",
                "efficiency_score": 85,
                "bottlenecks": []
            },
            "failure_analysis": [],
            "quality_metrics": {
                "pass_rate": 100,
                "stability_score": 95,
                "coverage_assessment": "good"
            },
            "recommendations": [
                {
                    "priority": "medium",
                    "category": "performance",
                    "description": "Consider adding parallel execution",
                    "implementation": "Configure Playwright workers"
                }
            ],
            "next_steps": [
                "Add more edge case tests",
                "Implement visual regression testing"
            ]
        }
        
        # Mock the process_message method
        agent.process_message = AsyncMock(return_value=json.dumps(json_response))
        
        # Call the analyze_test_results method
        result = await agent.analyze_test_results(execution_result)
        
        # Verify the result
        assert isinstance(result, dict)
        assert result["overall_assessment"] == "success"
        assert result["performance_analysis"]["efficiency_score"] == 85
        assert result["quality_metrics"]["pass_rate"] == 100
        assert len(result["recommendations"]) == 1
        assert len(result["next_steps"]) == 2
        
        # Verify process_message was called with the right prompt
        agent.process_message.assert_called_once()
        call_args = agent.process_message.call_args[0][0]
        assert "EXECUTION SUMMARY:" in call_args
        assert "Total Tests: 2" in call_args
        assert "Passed: 2" in call_args
        assert "Failed: 0" in call_args
    
    @pytest.mark.asyncio
    async def test_analyze_test_results_with_failures(self, agent):
        """Test analysis of test results with failures."""
        # Create execution result with failures
        failed_execution_result = TestExecutionResult(
            success=False,
            total_tests=3,
            passed_tests=1,
            failed_tests=2,
            skipped_tests=0,
            execution_time=20.0,
            failed_test_details=[
                {
                    "title": "Login with invalid credentials",
                    "status": "failed",
                    "duration": 5.0,
                    "error": "Timeout waiting for element"
                },
                {
                    "title": "Password reset flow",
                    "status": "failed",
                    "duration": 8.0,
                    "error": "Element not found"
                }
            ],
            error_message=None,
            stdout="Test output",
            stderr="Some warnings",
            return_code=1,
            config_used={"browser": "chromium", "headless": True}
        )
        
        # Sample JSON response for failed tests
        json_response = {
            "overall_assessment": "failure",
            "performance_analysis": {
                "execution_speed": "slow",
                "efficiency_score": 60,
                "bottlenecks": ["Slow element lookups", "Network timeouts"]
            },
            "failure_analysis": [
                {
                    "test_name": "Login with invalid credentials",
                    "failure_category": "timeout",
                    "root_cause": "Element selector too generic",
                    "suggested_fix": "Use more specific data-testid selectors"
                },
                {
                    "test_name": "Password reset flow",
                    "failure_category": "selector",
                    "root_cause": "Element not present in DOM",
                    "suggested_fix": "Add proper wait conditions"
                }
            ],
            "quality_metrics": {
                "pass_rate": 33,
                "stability_score": 45,
                "coverage_assessment": "poor"
            },
            "recommendations": [
                {
                    "priority": "high",
                    "category": "reliability",
                    "description": "Improve selector strategy",
                    "implementation": "Use data-testid attributes consistently"
                },
                {
                    "priority": "high",
                    "category": "reliability",
                    "description": "Add proper wait conditions",
                    "implementation": "Use waitForSelector with appropriate timeouts"
                }
            ],
            "next_steps": [
                "Fix failing tests",
                "Improve test stability",
                "Add better error handling"
            ]
        }
        
        # Mock the process_message method
        agent.process_message = AsyncMock(return_value=json.dumps(json_response))
        
        # Call the analyze_test_results method
        result = await agent.analyze_test_results(failed_execution_result)
        
        # Verify the result
        assert isinstance(result, dict)
        assert result["overall_assessment"] == "failure"
        assert result["performance_analysis"]["efficiency_score"] == 60
        assert result["quality_metrics"]["pass_rate"] == 33
        assert len(result["failure_analysis"]) == 2
        assert result["failure_analysis"][0]["failure_category"] == "timeout"
        assert result["failure_analysis"][1]["failure_category"] == "selector"
        assert len(result["recommendations"]) == 2
        assert all(rec["priority"] == "high" for rec in result["recommendations"])
        
        # Verify process_message was called with failure details
        agent.process_message.assert_called_once()
        call_args = agent.process_message.call_args[0][0]
        assert "Failed: 2" in call_args
        assert "FAILED TESTS:" in call_args
        assert "Login with invalid credentials" in call_args
        assert "Password reset flow" in call_args
    
    @pytest.mark.asyncio
    async def test_analyze_test_results_empty_input(self, agent):
        """Test handling of empty input for analysis."""
        with pytest.raises((AgentError, AgentRetryError)):
            await agent.analyze_test_results(None)
    
    @pytest.mark.asyncio
    async def test_analyze_test_results_invalid_json(self, agent, execution_result):
        """Test handling of invalid JSON in analysis response."""
        # Response with invalid JSON
        response = "I couldn't format the response as JSON. Here's my analysis..."
        
        # Mock the process_message method
        agent.process_message = AsyncMock(return_value=response)
        
        # Call the analyze_test_results method and expect an error
        with pytest.raises((AgentError, AgentRetryError)):
            await agent.analyze_test_results(execution_result)
    
    @pytest.mark.asyncio
    async def test_process_response(self, agent):
        """Test process_response method."""
        response = "Test response"
        processed = await agent.process_response(response)
        assert processed == response  # Should return the same response
    
    @pytest.mark.asyncio
    async def test_execution_with_fallback(self, agent, js_file):
        """Test execution with fallback from MCP to direct."""
        with patch.object(agent, '_execute_via_mcp') as mock_mcp, \
             patch.object(agent, '_execute_direct') as mock_direct:
            
            # Mock MCP execution failure
            mock_mcp.side_effect = Exception("MCP server not available")
            
            # Mock successful direct execution
            mock_direct.return_value = TestExecutionResult(
                success=True,
                total_tests=1,
                passed_tests=1,
                failed_tests=0,
                skipped_tests=0,
                execution_time=5.0
            )
            
            # Execute with MCP mode (should fallback to direct)
            result = await agent.execute_playwright_tests([js_file], ExecutionMode.MCP)
            
            # Verify fallback occurred
            assert isinstance(result, TestExecutionResult)
            assert result.success is True
            mock_mcp.assert_called_once()
            mock_direct.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_execution_both_methods_fail(self, agent, js_file):
        """Test execution when both methods fail."""
        with patch.object(agent, '_execute_via_mcp') as mock_mcp, \
             patch.object(agent, '_execute_direct') as mock_direct:
            
            # Mock both execution methods failing
            mock_mcp.side_effect = Exception("MCP server not available")
            mock_direct.side_effect = Exception("Direct execution failed")
            
            # Execute with MCP mode (should try fallback and fail)
            with pytest.raises(AgentRetryError, match="Operation failed after 3 attempts"):
                await agent.execute_playwright_tests([js_file], ExecutionMode.MCP)
            
            # Verify both methods were attempted (multiple times due to retries)
            assert mock_mcp.call_count >= 1
            assert mock_direct.call_count >= 1
    
    @pytest.mark.asyncio
    async def test_execution_direct_mode_failure(self, agent, js_file):
        """Test execution failure in direct mode (no fallback)."""
        with patch.object(agent, '_execute_direct') as mock_direct:
            
            # Mock direct execution failure
            mock_direct.side_effect = Exception("Direct execution failed")
            
            # Execute with direct mode (should not fallback)
            with pytest.raises(AgentRetryError, match="Operation failed after 3 attempts"):
                await agent.execute_playwright_tests([js_file], ExecutionMode.DIRECT)
            
            # Verify direct method was attempted multiple times due to retries
            assert mock_direct.call_count >= 1
    
    @pytest.mark.asyncio
    async def test_execute_via_mcp_failure(self, agent, js_file):
        """Test MCP execution failure."""
        # Mock the MCP client to raise an exception
        with patch('src.agents.test_executor.PlaywrightMCPClient') as mock_client_class:
            mock_client = AsyncMock()
            mock_client.execute_tests = AsyncMock(side_effect=Exception("MCP server connection failed"))
            mock_client_class.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client_class.return_value.__aexit__ = AsyncMock(return_value=None)
            
            with pytest.raises(AgentError, match="MCP test execution failed"):
                await agent._execute_via_mcp([js_file], agent._get_default_config())
            
            # Verify MCP client was called
            mock_client_class.assert_called_once()
            mock_client.execute_tests.assert_called_once()
    
    def test_get_mcp_config(self, agent):
        """Test MCP configuration retrieval."""
        with patch.dict('os.environ', {
            'MCP_PLAYWRIGHT_COMMAND': 'uvx',
            'MCP_PLAYWRIGHT_ARGS': 'playwright-mcp-server@latest,--verbose',
            'MCP_PLAYWRIGHT_TIMEOUT': '600',
            'MCP_PLAYWRIGHT_DISABLED': 'false'
        }):
            config = agent._get_mcp_config()
            
            assert config["command"] == "uvx"
            assert config["args"] == ["playwright-mcp-server@latest", "--verbose"]
            assert config["timeout"] == 600
            assert config["disabled"] is False
    
    def test_prepare_test_files_for_mcp(self, agent, js_file):
        """Test preparation of test files for MCP server."""
        prepared_files = agent._prepare_test_files_for_mcp([js_file])
        
        assert len(prepared_files) == 1
        prepared_file = prepared_files[0]
        
        assert prepared_file["filename"] == "auth.spec.js"
        assert prepared_file["content"] == js_file.code
        assert prepared_file["type"] == "test"
        assert "metadata" in prepared_file
        assert prepared_file["metadata"]["explanation"] == js_file.explanation
        
        # Check page objects
        assert "page_objects" in prepared_file
        assert len(prepared_file["page_objects"]) == 1
        assert prepared_file["page_objects"][0]["filename"] == "LoginPage.js"
        assert prepared_file["page_objects"][0]["type"] == "page_object"
        
        # Check helpers
        assert "helpers" in prepared_file
        assert prepared_file["helpers"]["filename"] == "helpers.js"
        assert prepared_file["helpers"]["type"] == "helper"
        
        # Check dependencies
        assert "dependencies" in prepared_file
        assert prepared_file["dependencies"] == js_file.package_json
    
    def test_convert_mcp_result_to_test_result_success(self, agent):
        """Test conversion of successful MCP result."""
        mcp_result = {
            "success": True,
            "execution": {
                "stats": {
                    "total": 3,
                    "passed": 2,
                    "failed": 1,
                    "skipped": 0,
                    "duration": 25000  # milliseconds
                },
                "test_results": [
                    {
                        "title": "Test 1",
                        "status": "passed",
                        "duration": 10000,
                        "error": None
                    },
                    {
                        "title": "Test 2",
                        "status": "failed",
                        "duration": 15000,
                        "error": "Assertion failed"
                    }
                ],
                "stdout": "Test execution output",
                "stderr": "Some warnings",
                "return_code": 1
            }
        }
        
        config_options = {"browser": "chromium", "headless": True}
        result = agent._convert_mcp_result_to_test_result(mcp_result, config_options)
        
        assert isinstance(result, TestExecutionResult)
        assert result.success is False  # Because failed_tests > 0 and return_code != 0
        assert result.total_tests == 3
        assert result.passed_tests == 2
        assert result.failed_tests == 1
        assert result.skipped_tests == 0
        assert result.execution_time == 25.0  # Converted from ms to seconds
        assert result.execution_mode == ExecutionMode.MCP
        assert len(result.test_results) == 2
        assert len(result.failed_test_details) == 1
        assert result.failed_test_details[0]["title"] == "Test 2"
        assert result.failed_test_details[0]["error"] == "Assertion failed"
        assert result.stdout == "Test execution output"
        assert result.stderr == "Some warnings"
        assert result.return_code == 1
    
    def test_convert_mcp_result_to_test_result_parsing_error(self, agent):
        """Test handling of MCP result parsing errors."""
        # Invalid MCP result structure that will cause an exception
        mcp_result = None  # This will cause an exception when trying to call .get()
        
        config_options = {"browser": "chromium", "headless": True}
        result = agent._convert_mcp_result_to_test_result(mcp_result, config_options)
        
        assert isinstance(result, TestExecutionResult)
        assert result.success is False
        assert result.total_tests == 0
        assert result.passed_tests == 0
        assert result.failed_tests == 0
        assert result.skipped_tests == 0
        assert result.execution_time == 0.0
        assert result.execution_mode == ExecutionMode.MCP
        assert result.error_message is not None
        assert "Failed to parse MCP result" in result.error_message
        assert result.return_code == 1
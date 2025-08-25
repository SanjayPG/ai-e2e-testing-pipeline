"""Test Executor Agent for managing test execution workflows."""

import asyncio
import json
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union
import uuid

from ..core.models import JavaScriptFile, TestExecutionResult, ExecutionMode
from .base import BaseAgent, AgentError
from .error_handling import retry_on_failure
from .logging_config import log_agent_operation


class PlaywrightMCPClient:
    """MCP client for communicating with Playwright MCP server via JSON-RPC."""
    
    def __init__(self, command: str, args: List[str], timeout: int = 300):
        """Initialize MCP client.
        
        Args:
            command: Command to run MCP server (e.g., "npx")
            args: Arguments for the command (e.g., ["@playwright/mcp@latest"])
            timeout: Request timeout in seconds
        """
        self.command = command
        self.args = args
        self.timeout = timeout
        self.process = None
        self.request_id = 0
    
    async def __aenter__(self):
        """Async context manager entry."""
        await self._start_server()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self._stop_server()
    
    async def _start_server(self):
        """Start the MCP server process."""
        try:
            self.process = await asyncio.create_subprocess_exec(
                self.command,
                *self.args,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            # Initialize MCP connection
            await self._send_initialize()
            
        except Exception as e:
            raise Exception(f"Failed to start MCP server: {str(e)}") from e
    
    async def _stop_server(self):
        """Stop the MCP server process."""
        if self.process:
            try:
                self.process.terminate()
                await asyncio.wait_for(self.process.wait(), timeout=5.0)
            except asyncio.TimeoutError:
                self.process.kill()
                await self.process.wait()
            except Exception:
                pass  # Process might already be dead
    
    async def _send_initialize(self):
        """Send initialize request to MCP server."""
        init_request = {
            "jsonrpc": "2.0",
            "id": self._next_id(),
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
        
        response = await self._send_request(init_request)
        if "error" in response:
            raise Exception(f"MCP initialization failed: {response['error']}")
    
    def _next_id(self) -> int:
        """Get next request ID."""
        self.request_id += 1
        return self.request_id
    
    async def _send_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Send JSON-RPC request to MCP server."""
        if not self.process or not self.process.stdin:
            raise Exception("MCP server not started")
        
        try:
            # Send request
            request_json = json.dumps(request) + "\n"
            self.process.stdin.write(request_json.encode())
            await self.process.stdin.drain()
            
            # Read response
            response_line = await asyncio.wait_for(
                self.process.stdout.readline(),
                timeout=self.timeout
            )
            
            if not response_line:
                raise Exception("MCP server closed connection")
            
            response = json.loads(response_line.decode().strip())
            return response
            
        except asyncio.TimeoutError:
            raise Exception(f"MCP request timed out after {self.timeout} seconds")
        except json.JSONDecodeError as e:
            raise Exception(f"Invalid JSON response from MCP server: {str(e)}")
    
    async def execute_tests(self, test_files: List[Dict[str, Any]], config: Dict[str, Any]) -> Dict[str, Any]:
        """Execute tests via MCP server.
        
        Args:
            test_files: List of test files to execute
            config: Test configuration
            
        Returns:
            Test execution results
        """
        try:
            # Call the playwright/run tool
            request = {
                "jsonrpc": "2.0",
                "id": self._next_id(),
                "method": "tools/call",
                "params": {
                    "name": "playwright_run",
                    "arguments": {
                        "test_files": test_files,
                        "config": config
                    }
                }
            }
            
            response = await self._send_request(request)
            
            if "error" in response:
                raise Exception(f"MCP tool call failed: {response['error']}")
            
            return response.get("result", {})
            
        except Exception as e:
            raise Exception(f"Failed to execute tests via MCP: {str(e)}") from e
    
    async def execute_gherkin_tests(self, gherkin_data: List[Dict[str, Any]], config: Dict[str, Any]) -> Dict[str, Any]:
        """Execute Gherkin tests directly via MCP server (most robust approach).
        
        This method sends raw Gherkin to the MCP server for direct execution
        without any intermediate JavaScript generation. The MCP server interprets
        Gherkin steps in real-time and executes them directly with Playwright.
        
        Args:
            gherkin_data: List of Gherkin feature files with metadata
            config: Test configuration
            
        Returns:
            Test execution results
        """
        try:
            # Call the playwright/gherkin_direct tool for direct execution
            request = {
                "jsonrpc": "2.0",
                "id": self._next_id(),
                "method": "tools/call",
                "params": {
                    "name": "playwright_gherkin_direct",
                    "arguments": {
                        "gherkin_files": gherkin_data,
                        "config": config,
                        "execution_options": {
                            "direct_execution": True,  # No JS generation
                            "smart_selectors": True,   # AI-powered selector detection
                            "adaptive_waits": True,    # Dynamic wait strategies
                            "self_healing": True,      # Auto-retry with different strategies
                            "context_aware": True,     # Use page context for decisions
                            "optimize_for_browser": config.get("browser", "chromium"),
                            "screenshot_on_step": config.get("screenshot_steps", False),
                            "video_recording": config.get("video", "retain-on-failure")
                        }
                    }
                }
            }
            
            response = await self._send_request(request)
            
            if "error" in response:
                raise Exception(f"MCP Gherkin direct execution failed: {response['error']}")
            
            return response.get("result", {})
            
        except Exception as e:
            raise Exception(f"Failed to execute Gherkin tests directly via MCP: {str(e)}") from e
    
    async def list_tools(self) -> List[Dict[str, Any]]:
        """List available tools from MCP server."""
        request = {
            "jsonrpc": "2.0",
            "id": self._next_id(),
            "method": "tools/list"
        }
        
        response = await self._send_request(request)
        if "error" in response:
            raise Exception(f"Failed to list tools: {response['error']}")
        
        return response.get("result", {}).get("tools", [])


class TestExecutorAgent(BaseAgent):
    """Agent for executing Playwright tests with multiple execution options.
    
    This agent specializes in managing test execution workflows including:
    - Direct Playwright execution using subprocess
    - MCP server integration for alternative execution
    - Result parsing and error capture
    - Execution method selection and fallback logic
    """
    
    def __init__(
        self,
        name: str = "TestExecutor",
        system_message: Optional[str] = None,
        execution_timeout: int = 300,  # 5 minutes timeout for faster feedback
        **kwargs
    ):
        """Initialize the Test Executor Agent.
        
        Args:
            name: Agent name
            system_message: Custom system message (uses default if None)
            execution_timeout: Timeout for test execution in seconds
            **kwargs: Additional arguments passed to BaseAgent
        """
        if system_message is None:
            system_message = self._get_default_system_message()
        
        super().__init__(name=name, system_message=system_message, **kwargs)
        self.execution_timeout = execution_timeout
        self.logger.info(f"Initialized {self.name} agent with timeout {execution_timeout}s")
    
    def _get_default_system_message(self) -> str:
        """Get the default system message for the Test Executor Agent."""
        return """
        You are a Test Executor Agent specializing in Playwright test execution and management.
        Your expertise includes:
        
        1. Managing Playwright test execution workflows
        2. Handling multiple execution methods (direct subprocess, MCP integration)
        3. Parsing test results and extracting meaningful insights
        4. Error detection and troubleshooting test failures
        5. Performance analysis and execution optimization
        6. Test environment setup and configuration
        7. Parallel test execution and resource management
        8. Result reporting and visualization
        
        Your primary goal is to execute Playwright tests reliably and provide
        comprehensive feedback on test results, including failures, performance
        metrics, and actionable insights for improvement.
        
        When executing tests, follow these principles:
        1. Ensure proper test environment setup before execution
        2. Use appropriate execution methods based on context and requirements
        3. Implement proper error handling and recovery mechanisms
        4. Provide detailed result analysis and failure diagnostics
        5. Optimize execution performance while maintaining reliability
        6. Generate comprehensive reports with actionable insights
        7. Handle parallel execution and resource contention gracefully
        8. Maintain execution logs for debugging and analysis
        
        Always ensure test execution is reliable, results are accurate,
        and provide meaningful feedback for test improvement.
        """
    
    def _decide_execution_strategy(
        self,
        js_files: List[JavaScriptFile],
        source_gherkin: Optional[List['CucumberFile']] = None,
        config_options: Optional[Dict[str, Any]] = None,
        allow_user_choice: bool = False
    ) -> Dict[str, Any]:
        """Intelligently decide the best execution strategy.
        
        Decision factors:
        1. Availability of source Gherkin files (prefer direct Gherkin execution)
        2. MCP server availability and capabilities
        3. Test complexity and requirements
        4. User configuration preferences
        5. Performance considerations
        
        Returns:
            Dictionary with execution strategy details
        """
        strategy = {
            "method": "direct",  # default fallback
            "reason": "Default direct execution",
            "use_gherkin": False,
            "confidence": 0.5
        }
        
        # Get MCP configuration
        mcp_config = self._get_mcp_config()
        mcp_disabled = mcp_config.get("disabled", False)
        
        # Check user preference in config
        execution_preference = None
        if config_options:
            execution_preference = config_options.get("execution_strategy")
        
        # Factor 1: User explicit preference (highest priority)
        if execution_preference:
            if execution_preference == "gherkin_mcp" and source_gherkin and not mcp_disabled:
                strategy.update({
                    "method": "gherkin_mcp",
                    "reason": "User explicitly requested Gherkin MCP execution",
                    "use_gherkin": True,
                    "confidence": 1.0
                })
            elif execution_preference == "javascript_mcp" and not mcp_disabled:
                strategy.update({
                    "method": "javascript_mcp",
                    "reason": "User explicitly requested JavaScript MCP execution",
                    "use_gherkin": False,
                    "confidence": 1.0
                })
            elif execution_preference == "direct":
                strategy.update({
                    "method": "direct",
                    "reason": "User explicitly requested direct execution",
                    "use_gherkin": False,
                    "confidence": 1.0
                })
            elif execution_preference == "ask_user" and allow_user_choice:
                # Trigger UI-based user choice
                strategy.update({
                    "method": "ask_user",
                    "reason": "User requested to choose execution method via UI",
                    "use_gherkin": False,
                    "confidence": 1.0,
                    "require_user_input": True
                })
            self.logger.info(f"Using user-specified execution strategy: {strategy['method']}")
            return strategy
        
        # Factor 2: Source Gherkin availability (prefer direct Gherkin if available)
        if source_gherkin and not mcp_disabled:
            strategy.update({
                "method": "gherkin_mcp",
                "reason": "Source Gherkin available - using direct Gherkin execution for maximum robustness",
                "use_gherkin": True,
                "confidence": 0.9
            })
            self.logger.info("Source Gherkin detected - preferring direct Gherkin MCP execution")
            return strategy
        
        # Factor 3: MCP server availability and JavaScript complexity
        if not mcp_disabled:
            # Analyze JavaScript complexity
            total_lines = sum(len(js_file.code.split('\n')) for js_file in js_files)
            has_page_objects = any(js_file.page_objects for js_file in js_files)
            has_helpers = any(js_file.helpers and js_file.helpers.get("code") for js_file in js_files)
            
            complexity_score = 0
            if total_lines > 200:
                complexity_score += 0.3
            if has_page_objects:
                complexity_score += 0.2
            if has_helpers:
                complexity_score += 0.1
            if len(js_files) > 3:
                complexity_score += 0.2
            
            # For complex tests, MCP might provide better error handling
            if complexity_score > 0.4:
                strategy.update({
                    "method": "javascript_mcp",
                    "reason": f"Complex test suite (score: {complexity_score:.2f}) - MCP provides better error handling",
                    "use_gherkin": False,
                    "confidence": 0.7
                })
                self.logger.info(f"Complex test detected (score: {complexity_score:.2f}) - using JavaScript MCP")
                return strategy
        
        # Factor 4: Environment considerations
        if mcp_disabled:
            strategy.update({
                "method": "direct",
                "reason": "MCP integration is disabled in configuration",
                "use_gherkin": False,
                "confidence": 1.0
            })
            self.logger.info("MCP disabled - using direct execution")
        else:
            # Default to direct execution for simplicity and reliability
            strategy.update({
                "method": "direct",
                "reason": "Default to direct execution for maximum compatibility",
                "use_gherkin": False,
                "confidence": 0.6
            })
            self.logger.info("Using default direct execution strategy")
        
        return strategy

    async def _get_user_execution_choice(
        self,
        js_files: List[JavaScriptFile],
        source_gherkin: Optional[List['CucumberFile']] = None,
        config_options: Optional[Dict[str, Any]] = None,
        auto_recommendation: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Get user's execution strategy choice via UI interaction.
        
        Args:
            js_files: JavaScript test files
            source_gherkin: Optional source Gherkin files
            config_options: Configuration options
            auto_recommendation: System's automatic recommendation
            
        Returns:
            User's choice and preferences
        """
        try:
            # Import here to avoid circular imports
            from .human_proxy import HumanProxyAgent, ExecutionStrategyChoice
            
            # Create human proxy agent for UI interaction
            human_proxy = HumanProxyAgent()
            
            # Analyze test context
            context = {
                "test_files_count": len(js_files),
                "has_gherkin": source_gherkin is not None and len(source_gherkin) > 0,
                "has_page_objects": any(js_file.page_objects for js_file in js_files),
                "complexity_score": self._calculate_complexity_score(js_files),
                "mcp_available": not self._get_mcp_config().get("disabled", False)
            }
            
            # Create available execution strategies
            strategies = human_proxy.create_execution_strategies(
                has_gherkin=context["has_gherkin"],
                mcp_available=context["mcp_available"],
                complexity_score=context["complexity_score"],
                auto_recommendation=auto_recommendation
            )
            
            # Get user choice via UI
            user_choice = await human_proxy.get_user_execution_choice(
                strategies=strategies,
                auto_recommendation=auto_recommendation or {"method": "direct", "confidence": 0.5},
                timeout=300  # 5 minutes timeout
            )
            
            return user_choice
            
        except Exception as e:
            self.logger.error(f"Error getting user choice: {str(e)}")
            # Fallback to auto recommendation
            return {
                "choice": "auto",
                "method": auto_recommendation.get("method", "direct") if auto_recommendation else "direct",
                "reason": f"UI interaction failed: {str(e)}",
                "user_initiated": False
            }
    
    def _calculate_complexity_score(self, js_files: List[JavaScriptFile]) -> float:
        """Calculate complexity score for test files."""
        if not js_files:
            return 0.0
        
        total_lines = sum(len(js_file.code.split('\n')) for js_file in js_files)
        has_page_objects = any(js_file.page_objects for js_file in js_files)
        has_helpers = any(js_file.helpers and js_file.helpers.get("code") for js_file in js_files)
        
        complexity_score = 0.0
        if total_lines > 200:
            complexity_score += 0.3
        if has_page_objects:
            complexity_score += 0.2
        if has_helpers:
            complexity_score += 0.1
        if len(js_files) > 3:
            complexity_score += 0.2
        
        return min(complexity_score, 1.0)  # Cap at 1.0

    @retry_on_failure(max_retries=2, agent_name="TestExecutor")
    async def execute_playwright_tests(
        self,
        js_files: List[JavaScriptFile],
        execution_mode: ExecutionMode = ExecutionMode.DIRECT,
        config_options: Optional[Dict[str, Any]] = None,
        source_gherkin: Optional[List['CucumberFile']] = None
    ) -> TestExecutionResult:
        """Execute Playwright tests using intelligent execution strategy selection.
        
        Args:
            js_files: List of JavaScript test files to execute
            execution_mode: Execution method (DIRECT or MCP)
            config_options: Optional configuration options
            source_gherkin: Optional source Gherkin files (enables direct Gherkin execution)
            
        Returns:
            TestExecutionResult with execution details and results
        """
        if not js_files:
            raise AgentError("At least one JavaScript file must be provided for execution")
        
        if config_options is None:
            config_options = self._get_default_config()
        
        # Decide execution strategy intelligently
        strategy = self._decide_execution_strategy(js_files, source_gherkin, config_options)
        
        log_agent_operation(
            self.name, 
            "execute_playwright_tests", 
            f"Strategy: {strategy['method']} - {strategy['reason']} (confidence: {strategy['confidence']:.2f})"
        )
        
        try:
            # Execute based on intelligent strategy decision
            if strategy["method"] == "gherkin_mcp" and source_gherkin:
                self.logger.info("🎯 Executing via Direct Gherkin MCP (Most Robust)")
                return await self.execute_gherkin_via_mcp(source_gherkin, config_options)
            
            elif strategy["method"] == "javascript_mcp" or execution_mode == ExecutionMode.MCP:
                self.logger.info("🔧 Executing via JavaScript MCP")
                return await self._execute_via_mcp(js_files, config_options)
            
            else:  # direct execution
                self.logger.info("⚡ Executing via Direct Playwright")
                return await self._execute_direct(js_files, config_options)
                
        except Exception as e:
            self.logger.error(f"Primary execution strategy failed: {str(e)}")
            
            # Intelligent fallback strategy
            if strategy["method"] == "gherkin_mcp":
                self.logger.info("🔄 Falling back to JavaScript MCP execution")
                try:
                    return await self._execute_via_mcp(js_files, config_options)
                except Exception as fallback_error:
                    self.logger.info("🔄 Falling back to direct execution")
                    return await self._execute_direct(js_files, config_options)
            
            elif strategy["method"] == "javascript_mcp" or execution_mode == ExecutionMode.MCP:
                self.logger.info("🔄 Falling back to direct execution")
                try:
                    return await self._execute_direct(js_files, config_options)
                except Exception as fallback_error:
                    raise AgentError(f"Both execution methods failed. Primary: {str(e)}, Fallback: {str(fallback_error)}") from e
            
            else:
                raise AgentError(f"Test execution failed: {str(e)}") from e
    
    async def _execute_direct(
        self,
        js_files: List[JavaScriptFile],
        config_options: Dict[str, Any]
    ) -> TestExecutionResult:
        """Execute tests directly using subprocess."""
        # Create a unique execution ID for this test run
        execution_id = str(uuid.uuid4())
        
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            
            # Create test files
            test_files = []
            for js_file in js_files:
                test_file_path = temp_path / js_file.filename
                test_file_path.write_text(js_file.code, encoding='utf-8')
                test_files.append(str(test_file_path))
                
                # Create page objects if they exist
                for page_obj in js_file.page_objects:
                    po_path = temp_path / page_obj["filename"]
                    po_path.write_text(page_obj["code"], encoding='utf-8')
                
                # Create helpers if they exist
                if js_file.helpers:
                    if js_file.helpers.get("code") and js_file.helpers.get("filename"):
                        # New format with filename and code
                        helpers_path = temp_path / js_file.helpers["filename"]
                        helpers_path.write_text(js_file.helpers["code"], encoding='utf-8')
                    else:
                        # Legacy format - create helpers.js from dict content
                        helpers_content = []
                        for key, value in js_file.helpers.items():
                            helpers_content.append(f"// {key}\n{value}")
                        if helpers_content:
                            helpers_path = temp_path / "helpers.js"
                            helpers_path.write_text("\n\n".join(helpers_content), encoding='utf-8')
            
            # Create playwright config
            config_path = temp_path / "playwright.config.js"
            config_content = self._generate_playwright_config(config_options)
            config_path.write_text(config_content, encoding='utf-8')
            
            # Create package.json
            package_json_path = temp_path / "package.json"
            package_json_content = self._generate_package_json(js_files)
            package_json_path.write_text(package_json_content, encoding='utf-8')
            

            
            # Install dependencies
            await self._install_dependencies(temp_path)
            
            # Execute tests
            return await self._run_playwright_command(temp_path, test_files, config_options)
    
    async def _execute_via_mcp(
        self,
        js_files: List[JavaScriptFile],
        config_options: Dict[str, Any]
    ) -> TestExecutionResult:
        """Execute tests via MCP server integration."""
        try:
            self.logger.info("Executing tests via MCP server")
            
            # Get MCP server configuration
            mcp_config = self._get_mcp_config()
            
            # Create MCP client using command and args
            async with PlaywrightMCPClient(
                command=mcp_config.get("command", "npx"),
                args=mcp_config.get("args", ["@playwright/mcp@latest"]),
                timeout=mcp_config.get("timeout", self.execution_timeout)
            ) as mcp_client:
                
                # Prepare test files for MCP
                test_files = self._prepare_test_files_for_mcp(js_files)
                
                # Execute tests via MCP
                mcp_result = await mcp_client.execute_tests(test_files, config_options)
                
                # Convert MCP result to TestExecutionResult
                return self._convert_mcp_result_to_test_result(mcp_result, config_options)
            
        except Exception as e:
            self.logger.error(f"MCP execution failed: {str(e)}")
            raise AgentError(f"MCP test execution failed: {str(e)}") from e
    
    async def execute_gherkin_via_mcp(
        self,
        cucumber_files: List['CucumberFile'],
        config_options: Optional[Dict[str, Any]] = None
    ) -> TestExecutionResult:
        """Execute Gherkin tests directly via MCP server (more robust approach).
        
        This method sends Gherkin feature files directly to the MCP server,
        allowing the server to generate JavaScript code in real-time with
        better context awareness and error handling.
        
        Args:
            cucumber_files: List of Cucumber feature files to execute
            config_options: Optional configuration options
            
        Returns:
            TestExecutionResult with execution details and results
        """
        if not cucumber_files:
            raise AgentError("At least one Cucumber file must be provided for execution")
        
        log_agent_operation(
            self.name, 
            "execute_gherkin_via_mcp", 
            f"Executing {len(cucumber_files)} Gherkin files via MCP server"
        )
        
        if config_options is None:
            config_options = self._get_default_config()
        
        try:
            # Get MCP server configuration
            mcp_config = self._get_mcp_config()
            
            # Create MCP client using command and args
            async with PlaywrightMCPClient(
                command=mcp_config.get("command", "npx"),
                args=mcp_config.get("args", ["@playwright/mcp@latest"]),
                timeout=mcp_config.get("timeout", self.execution_timeout)
            ) as mcp_client:
                
                # Prepare Gherkin files for MCP (more robust approach)
                gherkin_data = self._prepare_gherkin_for_mcp(cucumber_files)
                
                # Execute Gherkin tests via MCP
                mcp_result = await mcp_client.execute_gherkin_tests(gherkin_data, config_options)
                
                # Convert MCP result to TestExecutionResult
                return self._convert_mcp_result_to_test_result(mcp_result, config_options)
            
        except Exception as e:
            self.logger.error(f"Gherkin MCP execution failed: {str(e)}")
            raise AgentError(f"Gherkin MCP test execution failed: {str(e)}") from e
    
    async def _install_dependencies(self, project_path: Path) -> None:
        """Install npm dependencies for the test project."""
        import subprocess
        import platform
        
        try:
            # Check if npm is available
            npm_cmd = "npm.cmd" if platform.system() == "Windows" else "npm"
            
            npm_check = subprocess.run(
                [npm_cmd, "--version"],
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='replace',
                timeout=30
            )
            
            if npm_check.returncode != 0:
                raise AgentError("npm is not available. Please install Node.js and npm.")
            
            self.logger.info("Installing npm dependencies...")
            
            # Install dependencies
            install_process = subprocess.run(
                [npm_cmd, "install"],
                cwd=project_path,
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='replace',
                timeout=120  # 2 minutes timeout for npm install
            )
            
            if install_process.returncode != 0:
                error_msg = install_process.stderr if install_process.stderr else "Unknown npm install error"
                raise AgentError(f"Failed to install dependencies: {error_msg}")
                
            self.logger.info("Dependencies installed successfully")
            
            # Install Playwright browsers
            await self._install_playwright_browsers(project_path)
            
        except subprocess.TimeoutExpired:
            raise AgentError("npm install timed out after 2 minutes")
        except Exception as e:
            raise AgentError(f"Failed to install dependencies: {str(e)}") from e
    
    async def _install_playwright_browsers(self, project_path: Path) -> None:
        """Install Playwright browser binaries."""
        import subprocess
        import platform
        
        try:
            # Check if npx is available
            npx_cmd = "npx.cmd" if platform.system() == "Windows" else "npx"
            
            # First check if browsers are already installed
            self.logger.info("Checking if Playwright browsers are installed...")
            browser_check_process = subprocess.run(
                [npx_cmd, "playwright", "install", "--dry-run"],
                cwd=project_path,
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='replace',
                timeout=60
            )
            
            # If dry-run succeeds and shows no downloads needed, browsers are installed
            if browser_check_process.returncode == 0 and "0 to download" in browser_check_process.stdout:
                self.logger.info("Playwright browsers are already installed")
                return
            
            self.logger.info("Installing Playwright browsers...")
            
            # Install Playwright browsers
            browser_install_process = subprocess.run(
                [npx_cmd, "playwright", "install"],
                cwd=project_path,
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='replace',
                timeout=300  # 5 minutes timeout for browser installation
            )
            
            if browser_install_process.returncode != 0:
                # Try installing with --with-deps flag for system dependencies
                self.logger.info("Retrying browser installation with system dependencies...")
                browser_install_process = subprocess.run(
                    [npx_cmd, "playwright", "install", "--with-deps"],
                    cwd=project_path,
                    capture_output=True,
                    text=True,
                    encoding='utf-8',
                    errors='replace',
                    timeout=300
                )
                
                if browser_install_process.returncode != 0:
                    error_msg = browser_install_process.stderr if browser_install_process.stderr else "Unknown browser install error"
                    self.logger.warning(f"Browser installation failed: {error_msg}")
                    # Don't fail completely - some systems might have browsers pre-installed
                    self.logger.info("Continuing without browser installation - tests may fail if browsers are not available")
                else:
                    self.logger.info("Playwright browsers installed successfully with system dependencies")
            else:
                self.logger.info("Playwright browsers installed successfully")
                
        except subprocess.TimeoutExpired:
            self.logger.warning("Playwright browser installation timed out after 5 minutes")
            self.logger.info("Continuing without browser installation - tests may fail if browsers are not available")
        except Exception as e:
            self.logger.warning(f"Failed to install Playwright browsers: {str(e)}")
            self.logger.info("Continuing without browser installation - tests may fail if browsers are not available")
    
    async def _run_playwright_command(
        self,
        project_path: Path,
        test_files: List[str],
        config_options: Dict[str, Any]
    ) -> TestExecutionResult:
        """Run the Playwright test command and parse results."""
        import subprocess
        import platform
        
        try:
            # Build command with Windows compatibility
            npx_cmd = "npx.cmd" if platform.system() == "Windows" else "npx"
            cmd = [npx_cmd, "playwright", "test"]
            
            # Add specific test files if provided
            if test_files:
                cmd.extend([str(Path(f).name) for f in test_files])
            
            # Reporters are configured in playwright.config.js, no need to specify here
            
            # Add configuration options
            headless_mode = config_options.get("headless", True)
            self.logger.info(f"Test executor config: {config_options}")
            self.logger.info(f"Headless mode: {headless_mode}")
            if not headless_mode:
                self.logger.info("Adding --headed flag for non-headless mode")
                cmd.append("--headed")
            
            # Project is now defined in playwright.config.js, no need to specify here
            
            self.logger.info(f"Running Playwright tests...")
            self.logger.info(f"Command to execute: {' '.join(cmd)}")
            
            # Execute command with better error handling
            try:
                process = subprocess.run(
                    [arg for arg in cmd if arg],  # Filter out empty strings
                    cwd=project_path,
                    capture_output=True,
                    text=True,
                    encoding='utf-8',
                    errors='replace',  # Replace invalid characters instead of failing
                    timeout=self.execution_timeout
                )
            except subprocess.TimeoutExpired as e:
                self.logger.error(f"Playwright command timed out after {self.execution_timeout} seconds")
                self.logger.error(f"Command was: {' '.join(cmd)}")
                # Try to get partial output
                if hasattr(e, 'stdout') and e.stdout:
                    self.logger.error(f"Partial STDOUT: {e.stdout[:1000]}")
                if hasattr(e, 'stderr') and e.stderr:
                    self.logger.error(f"Partial STDERR: {e.stderr[:1000]}")
                raise AgentError(f"Test execution timed out after {self.execution_timeout} seconds")
            
            self.logger.info(f"Test execution completed with return code: {process.returncode}")
            if process.stdout:
                self.logger.info(f"STDOUT: {process.stdout[:500]}...")
            if process.stderr:
                self.logger.info(f"STDERR: {process.stderr[:500]}...")
            
            # Preserve Playwright results directory before parsing
            self._preserve_playwright_results(project_path, config_options)
            
            # Parse results
            return self._parse_execution_results(
                process.stdout,
                process.stderr,
                process.returncode,
                config_options
            )
            
        except subprocess.TimeoutExpired:
            raise AgentError(f"Test execution timed out after {self.execution_timeout} seconds")
        except Exception as e:
            raise AgentError(f"Failed to execute Playwright tests: {str(e)}") from e
    
    def _preserve_playwright_results(self, project_path: Path, config_options: Dict[str, Any]):
        """Preserve Playwright results directory for download."""
        import shutil
        
        try:
            # Get execution ID from config or generate one
            execution_id = config_options.get('execution_id', str(uuid.uuid4()))
            
            log_agent_operation(
                "TestExecutor",
                "preserve_results",
                f"Starting to preserve results for execution_id: {execution_id}"
            )
            
            # Common Playwright results directories
            results_dirs = [
                project_path / "playwright-report",
                project_path / "test-results"
            ]
            
            # Create persistent results directory in the application root (not temp dir)
            # Use absolute path to ensure it persists after temp directory cleanup
            app_root = Path.cwd()  # Get current working directory (application root)
            persistent_results_dir = app_root / "playwright-results" / execution_id
            persistent_results_dir.mkdir(parents=True, exist_ok=True)
            
            results_preserved = False
            
            for results_dir in results_dirs:
                if results_dir.exists() and results_dir.is_dir():
                    try:
                        # Copy the entire results directory
                        dest_dir = persistent_results_dir / results_dir.name
                        if dest_dir.exists():
                            shutil.rmtree(dest_dir)
                        shutil.copytree(results_dir, dest_dir)
                        
                        log_agent_operation(
                            "TestExecutor",
                            "preserve_results",
                            f"Preserved {results_dir.name} to {dest_dir}"
                        )
                        results_preserved = True
                        
                    except Exception as e:
                        log_agent_operation(
                            "TestExecutor",
                            "preserve_results",
                            f"Failed to preserve {results_dir}: {str(e)}"
                        )
            
            if results_preserved:
                log_agent_operation(
                    "TestExecutor",
                    "preserve_results",
                    f"Results preserved for execution {execution_id} in {persistent_results_dir.absolute()}"
                )
            else:
                log_agent_operation(
                    "TestExecutor",
                    "preserve_results",
                    f"No Playwright results directories found to preserve"
                )
                
        except Exception as e:
            log_agent_operation(
                "TestExecutor",
                "preserve_results",
                f"Error preserving results: {str(e)}"
            )
    
    def _parse_execution_results(
        self,
        stdout: str,
        stderr: str,
        return_code: int,
        config_options: Dict[str, Any]
    ) -> TestExecutionResult:
        """Parse Playwright execution results."""
        try:
            self.logger.info(f"Parsing execution results - return code: {return_code}")
            
            # Try to parse JSON output from Playwright
            json_output = None
            
            # First, try to parse the entire stdout as JSON
            if stdout.strip().startswith('{'):
                try:
                    json_output = json.loads(stdout.strip())
                    self.logger.info("Found complete JSON output from Playwright")
                except json.JSONDecodeError:
                    pass
            
            # If that fails, look for JSON lines
            if not json_output:
                for line in stdout.split('\n'):
                    line = line.strip()
                    if line.startswith('{') and ('"stats"' in line or '"config"' in line or '"suites"' in line):
                        try:
                            json_output = json.loads(line)
                            self.logger.info("Found JSON line from Playwright")
                            break
                        except json.JSONDecodeError:
                            continue
            
            if json_output:
                self.logger.info(f"JSON structure keys: {list(json_output.keys())}")
                try:
                    result = self._create_result_from_json(json_output, stderr, return_code, config_options)
                    self.logger.info(f"Successfully created result from JSON - Success: {result.success}")
                    return result
                except Exception as e:
                    self.logger.error(f"Error in _create_result_from_json: {str(e)}")
                    # Fallback to text parsing
                    return self._create_result_from_text(stdout, stderr, return_code, config_options)
            else:
                self.logger.info("No JSON output found, parsing text output")
                return self._create_result_from_text(stdout, stderr, return_code, config_options)
                
        except Exception as e:
            self.logger.error(f"Failed to parse execution results: {str(e)}")
            return TestExecutionResult(
                success=False,
                total_tests=0,
                passed_tests=0,
                failed_tests=0,
                skipped_tests=0,
                execution_time=0.0,
                error_message=f"Failed to parse results: {str(e)}",
                stdout=stdout,
                stderr=stderr,
                return_code=return_code,
                config_used=config_options
            )

    def _extract_detailed_test_results(self, json_output: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Extract detailed test results with screenshots and videos from Playwright JSON."""
        test_results = []
        
        try:
            # Look for test suites in the JSON output
            suites = json_output.get("suites", [])
            
            for suite in suites:
                specs = suite.get("specs", [])
                for spec in specs:
                    tests = spec.get("tests", [])
                    for test in tests:
                        results = test.get("results", [])
                        for result in results:
                            test_data = {
                                "title": test.get("title", "Unknown Test"),
                                "status": result.get("status", "unknown"),
                                "duration": result.get("duration", 0) / 1000.0,  # Convert ms to seconds
                                "error": result.get("error", {}).get("message", "") if result.get("error") else "",
                                "screenshots": self._extract_screenshots(result),
                                "videos": self._extract_videos(result),
                                "steps": self._extract_test_steps(result)
                            }
                            test_results.append(test_data)
            
            self.logger.info(f"Extracted {len(test_results)} detailed test results")
            return test_results
            
        except Exception as e:
            self.logger.error(f"Error extracting detailed test results: {str(e)}")
            return []

    def _extract_failed_test_details(self, json_output: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Extract failed test details with enhanced error information."""
        failed_tests = []
        
        try:
            suites = json_output.get("suites", [])
            
            for suite in suites:
                specs = suite.get("specs", [])
                for spec in specs:
                    tests = spec.get("tests", [])
                    for test in tests:
                        results = test.get("results", [])
                        for result in results:
                            if result.get("status") in ["failed", "timedOut"]:
                                error_info = result.get("error", {})
                                failed_test = {
                                    "title": test.get("title", "Unknown Test"),
                                    "error": error_info.get("message", "Unknown error"),
                                    "stack": error_info.get("stack", ""),
                                    "screenshots": self._extract_screenshots(result),
                                    "videos": self._extract_videos(result),
                                    "steps": self._extract_test_steps(result)
                                }
                                failed_tests.append(failed_test)
            
            self.logger.info(f"Extracted {len(failed_tests)} failed test details")
            return failed_tests
            
        except Exception as e:
            self.logger.error(f"Error extracting failed test details: {str(e)}")
            return []

    def _extract_screenshots(self, result: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Extract screenshot information from test result."""
        screenshots = []
        
        try:
            # Look for attachments in the result
            attachments = result.get("attachments", [])
            for attachment in attachments:
                if attachment.get("contentType", "").startswith("image/"):
                    screenshot = {
                        "name": attachment.get("name", "Screenshot"),
                        "path": attachment.get("path", ""),
                        "data": attachment.get("body", ""),  # Base64 data if available
                        "contentType": attachment.get("contentType", "image/png")
                    }
                    screenshots.append(screenshot)
            
            # Also check steps for screenshots
            steps = result.get("steps", [])
            for step in steps:
                step_attachments = step.get("attachments", [])
                for attachment in step_attachments:
                    if attachment.get("contentType", "").startswith("image/"):
                        screenshot = {
                            "name": f"{step.get('title', 'Step')} - Screenshot",
                            "path": attachment.get("path", ""),
                            "data": attachment.get("body", ""),
                            "contentType": attachment.get("contentType", "image/png")
                        }
                        screenshots.append(screenshot)
            
            return screenshots
            
        except Exception as e:
            self.logger.error(f"Error extracting screenshots: {str(e)}")
            return []

    def _extract_videos(self, result: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Extract video information from test result."""
        videos = []
        
        try:
            # Look for video attachments
            attachments = result.get("attachments", [])
            for attachment in attachments:
                if attachment.get("contentType", "").startswith("video/"):
                    video = {
                        "name": attachment.get("name", "Video"),
                        "path": attachment.get("path", ""),
                        "contentType": attachment.get("contentType", "video/webm")
                    }
                    videos.append(video)
            
            return videos
            
        except Exception as e:
            self.logger.error(f"Error extracting videos: {str(e)}")
            return []

    def _extract_test_steps(self, result: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Extract test step information from test result."""
        steps = []
        
        try:
            step_data = result.get("steps", [])
            for step in step_data:
                step_info = {
                    "title": step.get("title", "Unknown Step"),
                    "status": "passed" if step.get("error") is None else "failed",
                    "duration": step.get("duration", 0) / 1000.0,  # Convert ms to seconds
                    "error": step.get("error", {}).get("message", "") if step.get("error") else ""
                }
                steps.append(step_info)
            
            return steps
            
        except Exception as e:
            self.logger.error(f"Error extracting test steps: {str(e)}")
            return []
    
    def _create_result_from_json(
        self,
        json_output: Dict[str, Any],
        stderr: str,
        return_code: int,
        config_options: Dict[str, Any]
    ) -> TestExecutionResult:
        """Create TestExecutionResult from JSON output."""
        try:
            stats = json_output.get("stats", {})
            self.logger.info(f"Stats from JSON: {stats}")
            
            # Handle modern Playwright JSON format
            expected = stats.get("expected", 0)  # passed tests
            unexpected = stats.get("unexpected", 0)  # failed tests
            skipped = stats.get("skipped", 0)
            flaky = stats.get("flaky", 0)
            
            # Calculate totals
            passed = expected
            failed = unexpected
            total = expected + unexpected + skipped + flaky
            
            # Extract detailed test results with screenshots and videos
            test_results = self._extract_detailed_test_results(json_output)
            failed_test_details = self._extract_failed_test_details(json_output)
            duration = stats.get("duration", 0) / 1000.0  # Convert ms to seconds
            
            self.logger.info(f"Test counts - Total: {total}, Passed: {passed}, Failed: {failed}, Skipped: {skipped}")
        except Exception as e:
            self.logger.error(f"Error parsing stats: {str(e)}")
            total = passed = failed = skipped = 0
            duration = 0.0
        
        # Extract test details
        test_results = []
        for suite in json_output.get("suites", []):
            for spec in suite.get("specs", []):
                for test in spec.get("tests", []):
                    test_results.append({
                        "title": test.get("title", ""),
                        "status": test.get("status", ""),
                        "duration": test.get("duration", 0) / 1000.0,
                        "error": test.get("error", {}).get("message") if test.get("error") else None
                    })
        
        return TestExecutionResult(
            success=return_code == 0 and failed == 0,
            total_tests=total,
            passed_tests=passed,
            failed_tests=failed,
            skipped_tests=skipped,
            execution_time=duration,
            test_results=test_results,  # Now includes screenshots, videos, and steps
            failed_test_details=failed_test_details,  # Enhanced with media and error details
            error_message=stderr if stderr and return_code != 0 else None,
            stdout=json.dumps(json_output, indent=2),
            stderr=stderr,
            return_code=return_code,
            config_used=config_options
        )
    
    def _create_result_from_text(
        self,
        stdout: str,
        stderr: str,
        return_code: int,
        config_options: Dict[str, Any]
    ) -> TestExecutionResult:
        """Create TestExecutionResult from text output."""
        # Parse text output for basic statistics
        total_tests = 0
        passed_tests = 0
        failed_tests = 0
        skipped_tests = 0
        execution_time = 0.0
        
        # Simple regex patterns to extract test counts
        import re
        
        # Look for patterns like "4 passed", "1 failed", etc. at word boundaries
        passed_match = re.search(r'\b(\d+)\s+passed\b', stdout, re.IGNORECASE)
        if passed_match:
            passed_tests = int(passed_match.group(1))
        
        failed_match = re.search(r'\b(\d+)\s+failed\b', stdout, re.IGNORECASE)
        if failed_match:
            failed_tests = int(failed_match.group(1))
        
        skipped_match = re.search(r'\b(\d+)\s+skipped\b', stdout, re.IGNORECASE)
        if skipped_match:
            skipped_tests = int(skipped_match.group(1))
        
        total_tests = passed_tests + failed_tests + skipped_tests
        
        # Look for execution time - prioritize "Total time:" pattern
        total_time_match = re.search(r'Total time:\s*(\d+(?:\.\d+)?)\s*(?:s|seconds?|ms|milliseconds?)', stdout, re.IGNORECASE)
        if total_time_match:
            time_value = float(total_time_match.group(1))
            # Assume seconds if no unit specified, convert ms to seconds
            if 'ms' in total_time_match.group(0).lower():
                execution_time = time_value / 1000.0
            else:
                execution_time = time_value
        else:
            # Fallback to any time pattern
            time_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:s|seconds?|ms|milliseconds?)', stdout, re.IGNORECASE)
            if time_match:
                time_value = float(time_match.group(1))
                # Assume seconds if no unit specified, convert ms to seconds
                if 'ms' in time_match.group(0).lower():
                    execution_time = time_value / 1000.0
                else:
                    execution_time = time_value
        
        return TestExecutionResult(
            success=return_code == 0 and failed_tests == 0,
            total_tests=total_tests,
            passed_tests=passed_tests,
            failed_tests=failed_tests,
            skipped_tests=skipped_tests,
            execution_time=execution_time,
            error_message=stderr if stderr and return_code != 0 else None,
            stdout=stdout,
            stderr=stderr,
            return_code=return_code,
            config_used=config_options
        )
    
    def _generate_playwright_config(self, config_options: Dict[str, Any]) -> str:
        """Generate Playwright configuration file content."""
        browser = config_options.get("browser", "chromium")
        
        config = {
            "testDir": "./",
            "timeout": config_options.get("timeout", 30000),
            "globalTimeout": 300000,  # 5 minutes global timeout
            "use": {
                "headless": config_options.get("headless", True),
                "screenshot": config_options.get("screenshot", "only-on-failure"),
                "video": config_options.get("video", "retain-on-failure"),
                "actionTimeout": 10000,  # 10 seconds for actions
                "navigationTimeout": 30000,  # 30 seconds for navigation
            },
            "projects": [
                {
                    "name": browser,
                    "use": {
                        "browserName": browser
                    }
                }
            ],
            "reporter": [
                ["json", {"outputFile": "test-results.json"}],
                ["html", {"open": "never", "outputFolder": "playwright-report"}]
            ]
        }
        
        return f"""// @ts-check
const {{ defineConfig }} = require('@playwright/test');

module.exports = defineConfig({json.dumps(config, indent=2)});
"""
    
    def _generate_package_json(self, js_files: List[JavaScriptFile]) -> str:
        """Generate package.json content."""
        # Collect all dependencies from JavaScript files
        dependencies = {"@playwright/test": "^1.40.0"}
        
        for js_file in js_files:
            if js_file.package_json and js_file.package_json.get("dependencies"):
                dependencies.update(js_file.package_json["dependencies"])
        
        package_json = {
            "name": "playwright-test-execution",
            "version": "1.0.0",
            "description": "Generated Playwright test execution",
            "scripts": {
                "test": "playwright test",
                "test:headed": "playwright test --headed",
                "test:debug": "playwright test --debug"
            },
            "dependencies": dependencies,
            "devDependencies": {
                "@playwright/test": "^1.40.0"
            }
        }
        
        return json.dumps(package_json, indent=2)
    
    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration options."""
        return {
            "browser": "chromium",
            "headless": True,
            "screenshot": "only-on-failure",
            "video": "retain-on-failure",
            "timeout": 30000
        }
    
    def _get_mcp_config(self) -> Dict[str, Any]:
        """Get MCP server configuration.
        
        Configuration sources (in order of precedence):
        1. Environment variables (highest priority - for server deployments)
        2. Application config file (config.json, settings.json, etc.)
        3. Kiro IDE workspace config (.kiro/settings/mcp.json)
        4. Kiro IDE user config (~/.kiro/settings/mcp.json)
        5. Default values (lowest priority)
        
        Returns:
            Dictionary with MCP server configuration
        """
        # Default MCP configuration
        mcp_config = {
            "command": "npx",
            "args": ["@playwright/mcp@latest"],
            "timeout": self.execution_timeout,
            "disabled": False
        }
        
        # 1. Try to load from application config (for server deployments)
        try:
            from ..core.config import get_settings
            settings = get_settings()
            if hasattr(settings, 'mcp_playwright_config'):
                app_config = settings.mcp_playwright_config
                if isinstance(app_config, dict):
                    mcp_config.update(app_config)
                    self.logger.debug("Loaded MCP config from application settings")
        except Exception as e:
            self.logger.debug(f"Could not load application MCP config: {e}")
        
        # 2. Try to load from standard config files (for server deployments)
        config_paths = [
            Path("config/mcp.json"),
            Path("settings/mcp.json"), 
            Path("mcp.json"),
            Path("config.json")  # Look for mcp section in main config
        ]
        
        for config_path in config_paths:
            try:
                if config_path.exists():
                    with open(config_path, 'r') as f:
                        config_data = json.load(f)
                        
                    # Handle different config file structures
                    playwright_config = None
                    if "mcpServers" in config_data and "playwright" in config_data["mcpServers"]:
                        playwright_config = config_data["mcpServers"]["playwright"]
                    elif "mcp" in config_data and "playwright" in config_data["mcp"]:
                        playwright_config = config_data["mcp"]["playwright"]
                    elif "playwright_mcp" in config_data:
                        playwright_config = config_data["playwright_mcp"]
                    
                    if playwright_config:
                        mcp_config.update(playwright_config)
                        self.logger.debug(f"Loaded MCP config from {config_path}")
                        break
            except Exception as e:
                self.logger.debug(f"Could not load MCP config from {config_path}: {e}")
        
        # 3. Try to load MCP configuration from .kiro/settings/mcp.json (Kiro IDE workspace)
        try:
            workspace_mcp_path = Path(".kiro/settings/mcp.json")
            if workspace_mcp_path.exists():
                with open(workspace_mcp_path, 'r') as f:
                    mcp_settings = json.load(f)
                    playwright_config = mcp_settings.get("mcpServers", {}).get("playwright", {})
                    if playwright_config:
                        # Only update if not already set by higher priority sources
                        for key, value in playwright_config.items():
                            if key not in mcp_config or mcp_config[key] == self._get_default_mcp_value(key):
                                mcp_config[key] = value
                        self.logger.debug("Loaded MCP config from Kiro workspace")
        except Exception as e:
            self.logger.debug(f"Could not load workspace MCP config: {e}")
        
        # 4. Try to load MCP configuration from ~/.kiro/settings/mcp.json (Kiro IDE user)
        try:
            user_mcp_path = Path.home() / ".kiro" / "settings" / "mcp.json"
            if user_mcp_path.exists():
                with open(user_mcp_path, 'r') as f:
                    mcp_settings = json.load(f)
                    playwright_config = mcp_settings.get("mcpServers", {}).get("playwright", {})
                    if playwright_config:
                        # Only update if not already set by higher priority sources
                        for key, value in playwright_config.items():
                            if key not in mcp_config or mcp_config[key] == self._get_default_mcp_value(key):
                                mcp_config[key] = value
                        self.logger.debug("Loaded MCP config from Kiro user settings")
        except Exception as e:
            self.logger.debug(f"Could not load user MCP config: {e}")
        
        # 5. Override with environment variables (highest priority - for server deployments)
        if os.getenv("MCP_PLAYWRIGHT_COMMAND"):
            mcp_config["command"] = os.getenv("MCP_PLAYWRIGHT_COMMAND")
            self.logger.debug("MCP command set from environment variable")
        
        if os.getenv("MCP_PLAYWRIGHT_ARGS"):
            # Parse comma-separated args
            mcp_config["args"] = [arg.strip() for arg in os.getenv("MCP_PLAYWRIGHT_ARGS").split(",")]
            self.logger.debug("MCP args set from environment variable")
        
        if os.getenv("MCP_PLAYWRIGHT_TIMEOUT"):
            mcp_config["timeout"] = int(os.getenv("MCP_PLAYWRIGHT_TIMEOUT"))
            self.logger.debug("MCP timeout set from environment variable")
        
        if os.getenv("MCP_PLAYWRIGHT_DISABLED"):
            mcp_config["disabled"] = os.getenv("MCP_PLAYWRIGHT_DISABLED").lower() in ("true", "1", "yes")
            self.logger.debug("MCP disabled flag set from environment variable")
        
        # Check if MCP is disabled
        if mcp_config.get("disabled", False):
            self.logger.info("MCP integration is disabled via configuration")
        
        return mcp_config
    
    def _get_default_mcp_value(self, key: str) -> Any:
        """Get default value for MCP configuration key."""
        defaults = {
            "command": "npx",
            "args": ["@playwright/mcp@latest"],
            "timeout": self.execution_timeout,
            "disabled": False
        }
        return defaults.get(key)
    
    def _prepare_test_files_for_mcp(self, js_files: List[JavaScriptFile]) -> List[Dict[str, Any]]:
        """Prepare test files for MCP server execution.
        
        Args:
            js_files: List of JavaScript test files
            
        Returns:
            List of test file dictionaries formatted for MCP server
        """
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
            
            # Add page objects as separate files
            if js_file.page_objects:
                file_data["page_objects"] = []
                for page_obj in js_file.page_objects:
                    file_data["page_objects"].append({
                        "filename": page_obj["filename"],
                        "content": page_obj["code"],
                        "type": "page_object"
                    })
            
            # Add helpers as separate files
            if js_file.helpers and js_file.helpers.get("code"):
                file_data["helpers"] = {
                    "filename": js_file.helpers["filename"],
                    "content": js_file.helpers["code"],
                    "type": "helper"
                }
            
            # Add package.json dependencies
            if js_file.package_json:
                file_data["dependencies"] = js_file.package_json
            
            prepared_files.append(file_data)
        
        return prepared_files
    
    def _prepare_gherkin_for_mcp(self, cucumber_files: List['CucumberFile']) -> List[Dict[str, Any]]:
        """Prepare Gherkin files for direct MCP server execution (most robust approach).
        
        This method prepares raw Gherkin content for direct execution by the MCP server,
        allowing the server to interpret and execute steps in real-time without
        any intermediate JavaScript generation.
        
        Args:
            cucumber_files: List of Cucumber feature files
            
        Returns:
            List of Gherkin file dictionaries formatted for direct MCP execution
        """
        gherkin_data = []
        
        for cucumber_file in cucumber_files:
            gherkin_entry = {
                "feature_name": cucumber_file.feature_name,
                "feature_description": cucumber_file.feature_description,
                "gherkin_content": cucumber_file.gherkin_content,
                "background": cucumber_file.background,
                "scenarios": cucumber_file.scenarios,
                "tags": cucumber_file.tags,
                "metadata": {
                    "created_at": cucumber_file.created_at.isoformat() if cucumber_file.created_at else None,
                    "total_scenarios": len(cucumber_file.scenarios),
                    "execution_mode": "direct_gherkin"
                },
                "execution_hints": {
                    "use_smart_selectors": True,
                    "adaptive_waits": True,
                    "self_healing": True,
                    "context_aware": True,
                    "screenshot_on_failure": True,
                    "retry_failed_steps": True
                }
            }
            
            gherkin_data.append(gherkin_entry)
        
        return gherkin_data
    
    def _convert_mcp_result_to_test_result(
        self, 
        mcp_result: Dict[str, Any], 
        config_options: Dict[str, Any]
    ) -> TestExecutionResult:
        """Convert MCP server result to TestExecutionResult.
        
        Args:
            mcp_result: Result from MCP server
            config_options: Configuration options used
            
        Returns:
            TestExecutionResult object
        """
        try:
            # Extract execution data from MCP result
            execution_data = mcp_result.get("execution", {})
            stats = execution_data.get("stats", {})
            
            # Parse test counts
            total_tests = stats.get("total", 0)
            passed_tests = stats.get("passed", 0)
            failed_tests = stats.get("failed", 0)
            skipped_tests = stats.get("skipped", 0)
            
            # Parse execution time (convert from ms to seconds if needed)
            execution_time = stats.get("duration", 0)
            if execution_time > 1000:  # Assume milliseconds if > 1000
                execution_time = execution_time / 1000.0
            
            # Extract test results
            test_results = []
            failed_test_details = []
            
            for test_result in execution_data.get("test_results", []):
                test_data = {
                    "title": test_result.get("title", ""),
                    "status": test_result.get("status", ""),
                    "duration": test_result.get("duration", 0) / 1000.0,  # Convert ms to seconds
                    "error": test_result.get("error")
                }
                test_results.append(test_data)
                
                # Collect failed test details
                if test_result.get("status") == "failed":
                    failed_test_details.append(test_data)
            
            # Determine success status
            success = (
                mcp_result.get("success", False) and 
                failed_tests == 0 and 
                execution_data.get("return_code", 0) == 0
            )
            
            return TestExecutionResult(
                success=success,
                total_tests=total_tests,
                passed_tests=passed_tests,
                failed_tests=failed_tests,
                skipped_tests=skipped_tests,
                execution_time=execution_time,
                test_results=test_results,
                failed_test_details=failed_test_details,
                error_message=mcp_result.get("error_message"),
                stdout=execution_data.get("stdout", ""),
                stderr=execution_data.get("stderr", ""),
                return_code=execution_data.get("return_code", 0),
                config_used=config_options,
                execution_mode=ExecutionMode.MCP
            )
            
        except Exception as e:
            self.logger.error(f"Failed to convert MCP result: {str(e)}")
            # Return a failed result with error information
            return TestExecutionResult(
                success=False,
                total_tests=0,
                passed_tests=0,
                failed_tests=0,
                skipped_tests=0,
                execution_time=0.0,
                error_message=f"Failed to parse MCP result: {str(e)}",
                stdout=str(mcp_result),
                stderr="",
                return_code=1,
                config_used=config_options,
                execution_mode=ExecutionMode.MCP
            )
    
    @retry_on_failure(max_retries=2, agent_name="TestExecutor")
    async def analyze_test_results(
        self,
        execution_result: TestExecutionResult
    ) -> Dict[str, Any]:
        """Analyze test execution results and provide insights.
        
        Args:
            execution_result: Test execution result to analyze
            
        Returns:
            Dictionary with analysis results and recommendations
        """
        if not execution_result:
            raise AgentError("Test execution result must be provided")
        
        log_agent_operation(self.name, "analyze_test_results", "Analyzing test execution results")
        
        prompt = f"""
        Please analyze the following Playwright test execution results and provide insights:
        
        EXECUTION SUMMARY:
        - Success: {execution_result.success}
        - Total Tests: {execution_result.total_tests}
        - Passed: {execution_result.passed_tests}
        - Failed: {execution_result.failed_tests}
        - Skipped: {execution_result.skipped_tests}
        - Execution Time: {execution_result.execution_time:.2f}s
        - Return Code: {execution_result.return_code}
        
        STDOUT:
        {execution_result.stdout[:2000] if execution_result.stdout else 'No stdout'}
        
        STDERR:
        {execution_result.stderr[:1000] if execution_result.stderr else 'No stderr'}
        
        {f"FAILED TESTS: {json.dumps(execution_result.failed_test_details, indent=2)}" if execution_result.failed_test_details else ""}
        
        Provide your analysis in JSON format with the following structure:
        {{
          "overall_assessment": "{{success|partial_success|failure}}",
          "performance_analysis": {{
            "execution_speed": "{{fast|normal|slow}}",
            "efficiency_score": {{0-100}},
            "bottlenecks": ["{{bottleneck description}}"]
          }},
          "failure_analysis": [
            {{
              "test_name": "{{test name}}",
              "failure_category": "{{assertion|timeout|selector|network|other}}",
              "root_cause": "{{likely root cause}}",
              "suggested_fix": "{{suggested fix}}"
            }}
          ],
          "quality_metrics": {{
            "pass_rate": {{percentage}},
            "stability_score": {{0-100}},
            "coverage_assessment": "{{good|fair|poor}}"
          }},
          "recommendations": [
            {{
              "priority": "{{high|medium|low}}",
              "category": "{{performance|reliability|maintainability|coverage}}",
              "description": "{{recommendation description}}",
              "implementation": "{{how to implement}}"
            }}
          ],
          "next_steps": [
            "{{actionable next step}}"
          ]
        }}
        
        Ensure your response is valid JSON that can be parsed programmatically.
        """
        
        try:
            response = await self.process_message(prompt)
            
            # Extract JSON from response
            import re
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if not json_match:
                raise AgentError(f"Failed to extract JSON from response: {response[:100]}...")
            
            json_str = json_match.group(0)
            analysis_result = json.loads(json_str)
            
            self.logger.info(f"Analysis completed - Assessment: {analysis_result.get('overall_assessment', 'unknown')}")
            
            return analysis_result
            
        except Exception as e:
            self.logger.error(f"Error analyzing test results: {str(e)}")
            raise AgentError(f"Failed to analyze test results: {str(e)}") from e
    
    async def process_response(self, response: str, context: Optional[Dict[str, Any]] = None) -> str:
        """Process the raw LLM response.
        
        Args:
            response: Raw response from the LLM
            context: Optional context information
            
        Returns:
            Processed response
        """
        # For the test executor, we just return the raw response
        # as the specific methods handle the JSON extraction
        return response
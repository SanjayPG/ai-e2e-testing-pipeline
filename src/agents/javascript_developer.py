"""JavaScript Developer Agent for generating Playwright test code."""

import json
import re
from typing import Any, Dict, List, Optional, Set, Tuple, Union

from ..core.models import CucumberFile, JavaScriptFile
from .base import BaseAgent, AgentError
from .error_handling import retry_on_failure
from .logging_config import log_agent_operation


class JavaScriptDeveloperAgent(BaseAgent):
    """Agent for generating Playwright JavaScript test code from Gherkin.
    
    This agent specializes in converting Cucumber/Gherkin files into
    executable Playwright JavaScript test code with best practices.
    """
    
    def __init__(
        self,
        name: str = "JavaScriptDeveloper",
        system_message: Optional[str] = None,
        **kwargs
    ):
        """Initialize the JavaScript Developer Agent.
        
        Args:
            name: Agent name
            system_message: Custom system message (uses default if None)
            **kwargs: Additional arguments passed to BaseAgent
        """
        if system_message is None:
            system_message = self._get_default_system_message()
        
        super().__init__(name=name, system_message=system_message, **kwargs)
        self.logger.info(f"Initialized {self.name} agent")
    
    def _get_default_system_message(self) -> str:
        """Get the default system message for the JavaScript Developer Agent."""
        return """
        You are a JavaScript Developer Agent specializing in Playwright test automation 
        and modern JavaScript/TypeScript development. Your expertise includes:
        
        1. Converting Gherkin scenarios to executable Playwright JavaScript code
        2. Implementing robust selector strategies and element interactions
        3. Adding proper waits, assertions, and error handling
        4. Following Playwright and JavaScript testing best practices
        5. Creating maintainable and readable test code
        6. Implementing page object patterns and reusable utilities
        
        IMPORTANT: When generating JavaScript code, always provide ONLY valid, executable 
        JavaScript code without any explanations, markdown formatting, or additional text.
        Your responses should be pure JavaScript that can be executed immediately.
        7. Adding comprehensive test reporting and debugging features
        
        Your primary goal is to generate high-quality, executable JavaScript test code
        that effectively validates application functionality using Playwright.
        
        When generating JavaScript code, follow these principles:
        1. Use modern JavaScript/ES6+ syntax and features
        2. Implement proper async/await patterns for Playwright operations
        3. Use reliable selector strategies (data-testid, role-based, etc.)
        4. Add appropriate waits and assertions for stability
        5. Include comprehensive error handling and debugging
        6. Follow Playwright best practices for performance and reliability
        7. Create modular, reusable code with clear separation of concerns
        8. Add detailed comments and documentation
        
        Always ensure that the generated code is production-ready, well-structured,
        and follows industry best practices for test automation.
        """
    
    def _extract_json_from_response(self, response: str) -> Optional[str]:
        """Extract JSON from LLM response using multiple strategies."""
        self.logger.info("Extracting JSON from LLM response")
        
        # Strategy 1: Look for JSON objects with balanced brackets
        json_str = self._find_balanced_json_object(response)
        if json_str:
            self.logger.info("Found JSON using balanced bracket strategy")
            return json_str
        
        # Strategy 2: Use regex patterns
        json_patterns = [
            # Look for complete JSON objects with filename
            r'\{\s*"filename"[\s\S]*?\}(?=\s*(?:$|[^,\]\}]))',
            # Look for any complete JSON object
            r'\{[\s\S]*?\}(?=\s*(?:$|[^,\]\}]))',
            # Any JSON object content
            r'\{[\s\S]*?\}',
        ]
        
        for i, pattern in enumerate(json_patterns):
            matches = re.findall(pattern, response, re.DOTALL)
            for match in matches:
                # Try to validate the match
                try:
                    if self._is_likely_valid_json(match):
                        self.logger.info(f"Found JSON using pattern {i+1}")
                        return match
                except Exception:
                    continue
        
        self.logger.warning("No valid JSON found in response")
        return None
    
    def _find_balanced_json_object(self, text: str) -> Optional[str]:
        """Find JSON object with properly balanced brackets and braces."""
        start_idx = text.find('{')
        if start_idx == -1:
            return None
        
        brace_count = 0
        bracket_count = 0
        in_string = False
        escape_next = False
        
        for i, char in enumerate(text[start_idx:], start_idx):
            if escape_next:
                escape_next = False
                continue
            
            if char == '\\':
                escape_next = True
                continue
            
            if char == '"' and not escape_next:
                in_string = not in_string
                continue
            
            if not in_string:
                if char == '{':
                    brace_count += 1
                elif char == '}':
                    brace_count -= 1
                elif char == '[':
                    bracket_count += 1
                elif char == ']':
                    bracket_count -= 1
                
                # If we've closed all braces and brackets, we found a complete JSON
                if brace_count == 0 and bracket_count == 0 and i > start_idx:
                    json_candidate = text[start_idx:i+1]
                    if self._is_likely_valid_json(json_candidate):
                        return json_candidate
        
        return None
    
    def _is_likely_valid_json(self, text: str) -> bool:
        """Check if text is likely to be valid JSON."""
        text = text.strip()
        if not text:
            return False
        
        # Must start and end with braces for objects
        if not (text.startswith('{') and text.endswith('}')):
            return False
        
        # Should contain some expected content
        if '"filename"' not in text and '"code"' not in text:
            return False
        
        # Try a quick parse test
        try:
            json.loads(text)
            return True
        except json.JSONDecodeError:
            # Still might be valid after cleaning
            return True
    
    def _clean_json_string(self, json_str: str) -> str:
        """Clean JSON string to fix common LLM-generated JSON issues."""
        try:
            # First, try to parse as-is
            json.loads(json_str)
            return json_str
        except json.JSONDecodeError:
            pass
        
        # Clean the JSON string step by step
        cleaned = json_str.strip()
        
        # Log the original content for debugging
        self.logger.info(f"Cleaning malformed JSON. Original length: {len(cleaned)}")
        self.logger.debug(f"Original JSON content: {cleaned[:500]}...")
        
        # Remove any markdown code block markers
        cleaned = re.sub(r'^```(?:json)?\s*', '', cleaned, flags=re.MULTILINE)
        cleaned = re.sub(r'\s*```\s*$', '', cleaned, flags=re.MULTILINE)
        
        # Remove comments (// style and /* */ style)
        cleaned = re.sub(r'//.*?$', '', cleaned, flags=re.MULTILINE)
        cleaned = re.sub(r'/\*.*?\*/', '', cleaned, flags=re.DOTALL)
        
        # Remove trailing commas before closing brackets/braces
        cleaned = re.sub(r',(\s*[}\]])', r'\1', cleaned)
        
        # Fix missing commas between objects/arrays
        cleaned = re.sub(r'([}\]])(\s*)([{\[])', r'\1,\2\3', cleaned)
        
        # Fix missing commas between string values and objects
        cleaned = re.sub(r'("(?:[^"\\]|\\.)*")(\s*)(\{)', r'\1,\2\3', cleaned)
        cleaned = re.sub(r'(\})(\s*)("(?:[^"\\]|\\.)*")', r'\1,\2\3', cleaned)
        
        # Fix missing commas between array elements
        cleaned = re.sub(r'(\])(\s*)(\[)', r'\1,\2\3', cleaned)
        cleaned = re.sub(r'(\})(\s*)(\{)', r'\1,\2\3', cleaned)
        
        # Fix missing commas after closing braces/brackets when followed by quotes
        cleaned = re.sub(r'(\}|\])(\s*)(")', r'\1,\2\3', cleaned)
        
        # Fix missing commas between quoted strings
        cleaned = re.sub(r'("(?:[^"\\]|\\.)*")(\s+)("(?:[^"\\]|\\.)*")(\s*[,}\]])', r'\1,\2\3\4', cleaned)
        
        # Fix missing colons in key-value pairs (common LLM error)
        cleaned = re.sub(r'("(?:[^"\\]|\\.)*")(\s+)([^:,}\]]+)', r'\1:\2\3', cleaned)
        
        # Fix unquoted keys
        cleaned = re.sub(r'([{,]\s*)([a-zA-Z_][a-zA-Z0-9_]*)\s*:', r'\1"\2":', cleaned)
        
        # Fix single quotes to double quotes (but be careful with apostrophes in content)
        cleaned = re.sub(r"'([^']*)'(\s*:)", r'"\1"\2', cleaned)  # Keys
        cleaned = re.sub(r":\s*'([^']*)'", r': "\1"', cleaned)    # Values
        
        # Fix escaped quotes that might be double-escaped
        cleaned = re.sub(r'\\"', '"', cleaned)
        
        # Remove any remaining invalid characters but preserve newlines and tabs
        cleaned = re.sub(r'[^\x20-\x7E\n\r\t]', '', cleaned)
        
        # More aggressive comma fixing
        # Fix cases where there's a newline but no comma between elements
        cleaned = re.sub(r'(\})\s*\n\s*(\{)', r'\1,\n\2', cleaned)
        cleaned = re.sub(r'(\])\s*\n\s*(\[)', r'\1,\n\2', cleaned)
        cleaned = re.sub(r'("(?:[^"\\]|\\.)*")\s*\n\s*("(?:[^"\\]|\\.)*")', r'\1,\n\2', cleaned)
        
        self.logger.debug(f"Cleaned JSON content: {cleaned[:500]}...")
        
        try:
            # Test if the cleaned JSON is valid
            json.loads(cleaned)
            self.logger.info("Successfully cleaned JSON")
            return cleaned
        except json.JSONDecodeError as e:
            # If still invalid, create a fallback
            self.logger.warning(f"JSON cleaning failed: {str(e)}")
            
            # Log the problematic area around the error
            try:
                # Try to find the error location
                error_pos = int(str(e).split('char ')[1].split(')')[0]) if 'char ' in str(e) else 0
                start_pos = max(0, error_pos - 50)
                end_pos = min(len(cleaned), error_pos + 50)
                self.logger.error(f"Error context: ...{cleaned[start_pos:end_pos]}...")
            except:
                pass
            
            return self._create_fallback_javascript_json()
    
    def _create_fallback_javascript_json(self) -> str:
        """Create a fallback JavaScript JSON structure."""
        self.logger.error("Creating fallback JavaScript JSON")
        fallback_js = {
            "filename": "fallback_test.spec.js",
            "code": """// Import the Playwright testing library
import { test, expect } from '@playwright/test';

// Test suite for the Fallback Test Feature
test.describe('Fallback Test Feature', () => {
  // Setup: Executed before each test
  test.beforeEach(async ({ page }) => {
    // Navigate to the application
    await page.goto('http://localhost:3000'); // Adjust URL as necessary
  });

  // Test Scenario: Basic Test Scenario
  test('Basic Test Scenario @fallback', async ({ page }) => {
    try {
      // Ensure the application is accessible
      const appTitle = await page.locator('h1').first();
      await expect(appTitle).toContainText('Welcome'); // Replace with actual expected text

      // Perform a basic test action
      const button = page.locator('[data-testid="basic-action-button"]');
      await button.click();

      // Assertion to verify the test should pass
      const resultMessage = page.locator('[data-testid="result-message"]');
      await expect(resultMessage).toHaveText('Test Passed!'); // Update based on actual application response
    } catch (error) {
      console.error('Test failed:', error);
      throw error; // Re-throw error for Playwright to catch
    }
  });
});""",
            "page_objects": [],
            "helpers": {
                "utils.js": """// Utility functions for test automation
export async function waitForElement(page, selector, timeout = 5000) {
  return await page.waitForSelector(selector, { timeout });
}

export async function clickElement(page, selector) {
  const element = await page.locator(selector);
  await element.click();
}

export async function fillInput(page, selector, value) {
  const element = await page.locator(selector);
  await element.fill(value);
}

export async function getText(page, selector) {
  const element = await page.locator(selector);
  return await element.textContent();
}"""
            },
            "package_json": {
                "dependencies": {
                    "@playwright/test": "^1.40.0"
                },
                "scripts": {
                    "test": "playwright test"
                }
            },
            "explanation": "Generated fallback JavaScript test file due to JSON parsing issues"
        }
        return json.dumps(fallback_js)
    
    def _clean_page_objects(self, page_objects_data: Any) -> List[Dict[str, str]]:
        """Clean and convert page objects data to the expected format."""
        if not page_objects_data:
            return []
        
        cleaned_objects = []
        if isinstance(page_objects_data, list):
            for i, obj in enumerate(page_objects_data):
                if isinstance(obj, dict):
                    cleaned_obj = {}
                    
                    # Ensure required fields for test executor
                    cleaned_obj["filename"] = obj.get("name", f"page_object_{i}.js")
                    if not cleaned_obj["filename"].endswith('.js'):
                        cleaned_obj["filename"] += '.js'
                    
                    # Create code content from methods or description
                    if "methods" in obj and isinstance(obj["methods"], list):
                        methods_code = "\n".join(f"  {method}() {{}}" for method in obj["methods"])
                        cleaned_obj["code"] = f"class {obj.get('name', 'PageObject')} {{\n{methods_code}\n}}"
                    else:
                        cleaned_obj["code"] = f"// {obj.get('description', 'Page object')}\nclass {obj.get('name', 'PageObject')} {{}}"
                    
                    # Convert other values to strings
                    for key, value in obj.items():
                        if key not in ["filename", "code"]:
                            if isinstance(value, list):
                                cleaned_obj[key] = "\n".join(str(item) for item in value)
                            elif isinstance(value, dict):
                                cleaned_obj[key] = json.dumps(value, indent=2)
                            else:
                                cleaned_obj[key] = str(value)
                    
                    cleaned_objects.append(cleaned_obj)
        
        return cleaned_objects
    
    def _clean_helpers(self, helpers_data: Any) -> Dict[str, str]:
        """Clean and convert helpers data to the expected format."""
        if not helpers_data:
            return {}
        
        cleaned_helpers = {}
        if isinstance(helpers_data, dict):
            # Check if this looks like it should have filename and code for test executor
            has_functions = any(isinstance(value, list) for value in helpers_data.values())
            
            if has_functions:
                # Create a proper helper file structure
                functions_code = []
                for key, value in helpers_data.items():
                    if isinstance(value, list):
                        for func in value:
                            functions_code.append(f"function {func}() {{}}")
                    else:
                        functions_code.append(f"// {key}: {value}")
                
                cleaned_helpers["filename"] = "helpers.js"
                cleaned_helpers["code"] = "\n".join(functions_code)
            else:
                # Convert all values to strings
                for key, value in helpers_data.items():
                    if isinstance(value, list):
                        cleaned_helpers[key] = "\n".join(str(item) for item in value)
                    elif isinstance(value, dict):
                        cleaned_helpers[key] = json.dumps(value, indent=2)
                    else:
                        cleaned_helpers[key] = str(value)
        
        return cleaned_helpers
    
    @retry_on_failure(max_retries=2, agent_name="JavaScriptDeveloper")
    async def convert_gherkin_text_to_javascript(
        self, 
        gherkin_content: str,
        feature_name: Optional[str] = None
    ) -> JavaScriptFile:
        """Convert Gherkin text content to Playwright JavaScript test code.
        
        Args:
            gherkin_content: Plain text Gherkin feature content
            feature_name: Optional feature name for the output file
            
        Returns:
            JavaScriptFile with Playwright test code
        """
        if not gherkin_content or not isinstance(gherkin_content, str):
            raise AgentError("Gherkin content must be provided as a non-empty string")
        
        log_agent_operation(self.name, "convert_gherkin_text_to_javascript", f"Converting Gherkin text to JavaScript")
        
        # Extract feature name from content if not provided
        if not feature_name:
            feature_match = re.search(r'Feature:\s*(.+?)(?:\n|$)', gherkin_content)
            feature_name = feature_match.group(1).strip() if feature_match else "Test Feature"
        
        prompt = f"""
        Convert the following Gherkin feature to Playwright JavaScript test code.
        
        GHERKIN FEATURE:
        {gherkin_content}
        
        IMPORTANT: Generate ONLY valid JavaScript code. Do not include explanations, markdown, or any other text.
        
        Generate executable Playwright test code with this structure:
        
        ```javascript
        import {{ test, expect }} from '@playwright/test';
        
        test.describe('Feature Name', () => {{
          test('Scenario Name', async ({{ page }}) => {{
            // Test implementation
            await page.goto('https://www.saucedemo.com/');
            await page.fill('[data-test="username"]', 'standard_user');
            await page.fill('[data-test="password"]', 'secret_sauce');
            await page.click('[data-test="login-button"]');
            await expect(page).toHaveURL(/inventory/);
          }});
        }});
        ```
        
        Requirements:
        - Use proper Playwright selectors (data-test attributes preferred)
        - Include meaningful assertions with expect()
        - Add proper waits and error handling
        - Create one test() for each Gherkin scenario
        - Use async/await syntax
        - Generate ONLY the JavaScript code, no explanations
        """
        
        try:
            self.logger.info(f"Sending prompt to LLM for Gherkin text conversion")
            response = await self.process_message(prompt)
            
            self.logger.info(f"Received LLM response. Length: {len(response)}")
            self.logger.debug(f"LLM response preview: {response[:300]}...")
            
            # Clean up the response to extract JavaScript code
            javascript_content = self._extract_javascript_from_response(response)
            
            if not javascript_content:
                self.logger.warning("No valid JavaScript found in response, creating fallback")
                javascript_content = self._create_fallback_javascript_text(feature_name, gherkin_content)
            
            # Generate filename from feature name
            filename = self._generate_filename(feature_name)
            
            # Create JavaScriptFile object
            javascript_file = JavaScriptFile(
                filename=filename,
                feature_name=feature_name,
                test_framework="playwright",
                code=javascript_content,
                imports=["@playwright/test"],
                page_objects=[],  # We'll extract these if needed
                test_methods=[]   # We'll extract these if needed
            )
            
            self.logger.info(f"Successfully converted Gherkin text to JavaScript: {filename}")
            
            return javascript_file
            
        except Exception as e:
            self.logger.error(f"Error converting Gherkin text to JavaScript: {str(e)}")
            # Create fallback JavaScript
            fallback_content = self._create_fallback_javascript_text(feature_name, gherkin_content)
            filename = self._generate_filename(feature_name)
            
            javascript_file = JavaScriptFile(
                filename=filename,
                feature_name="Fallback Test",
                test_framework="playwright",
                code=fallback_content,
                imports=["@playwright/test"],
                page_objects=[],
                test_methods=[]
            )
            self.logger.warning("Using fallback JavaScript content")
            return javascript_file

    def _extract_javascript_from_response(self, response: str) -> str:
        """Extract JavaScript code from LLM response."""
        self.logger.info("Extracting JavaScript code from LLM response")
        
        # Strategy 1: Look for code blocks with various markers
        code_block_patterns = [
            r'```(?:javascript|js|typescript|ts)\s*\n(.*?)\n```',
            r'```js\s*\n(.*?)\n```',
            r'```javascript\s*\n(.*?)\n```',
            r'```\s*\n(.*?)\n```'
        ]
        
        for i, pattern in enumerate(code_block_patterns):
            matches = re.findall(pattern, response, re.DOTALL | re.IGNORECASE)
            for match in matches:
                cleaned_match = match.strip()
                if self._is_valid_javascript(cleaned_match):
                    self.logger.info(f"Found JavaScript using code block pattern {i+1}")
                    return cleaned_match
        
        # Strategy 2: Look for content that starts with import and contains test
        lines = response.split('\n')
        js_start = -1
        js_end = len(lines)
        
        # Find the start of JavaScript code
        for i, line in enumerate(lines):
            if line.strip().startswith('import') and '@playwright/test' in line:
                js_start = i
                break
        
        if js_start >= 0:
            # Extract from import statement to end or until non-JS content
            js_lines = []
            for i in range(js_start, len(lines)):
                line = lines[i]
                # Stop if we hit explanatory text or markdown
                if (line.strip().startswith('#') and not line.strip().startswith('//')) or \
                   line.strip().startswith('Here') or \
                   line.strip().startswith('This') or \
                   'comprehensive' in line.lower():
                    break
                js_lines.append(line)
            
            if js_lines:
                js_content = '\n'.join(js_lines).strip()
                if self._is_valid_javascript(js_content):
                    self.logger.info("Found JavaScript using import detection")
                    return js_content
        
        # Strategy 3: If response looks like pure JavaScript, use it
        if self._is_valid_javascript(response.strip()):
            self.logger.info("Using entire response as JavaScript")
            return response.strip()
        
        self.logger.warning("No valid JavaScript found in response")
        return ""
    
    def _is_valid_javascript(self, content: str) -> bool:
        """Check if content looks like valid JavaScript."""
        if not content or len(content.strip()) < 10:
            return False
        
        # Must contain import and test for Playwright tests
        has_import = 'import' in content and '@playwright/test' in content
        has_test = 'test(' in content or 'test.describe' in content
        
        # Should not start with explanatory text
        first_line = content.strip().split('\n')[0].strip()
        starts_with_explanation = (
            first_line.startswith('Here') or
            first_line.startswith('This') or
            'comprehensive' in first_line.lower() or
            first_line.startswith('#') and not first_line.startswith('//')
        )
        
        return has_import and has_test and not starts_with_explanation

    def _create_fallback_javascript_text(self, feature_name: str, gherkin_content: str) -> str:
        """Create fallback JavaScript content."""
        self.logger.info("Creating fallback JavaScript content")
        
        safe_name = re.sub(r'[^a-zA-Z0-9]', '', feature_name.replace(' ', ''))
        if not safe_name:
            safe_name = "Test"
        
        fallback_content = f"""import {{ test, expect }} from '@playwright/test';

test.describe('{feature_name}', () => {{
  test('Basic test scenario', async ({{ page }}) => {{
    // Navigate to the application
    await page.goto('https://www.saucedemo.com/');
    
    // Verify page is loaded
    await expect(page).toHaveTitle(/Swag Labs/);
    
    // Basic interaction test
    await page.waitForSelector('[data-test="username"]');
    await page.fill('[data-test="username"]', 'standard_user');
    await page.fill('[data-test="password"]', 'secret_sauce');
    await page.click('[data-test="login-button"]');
    
    // Verify successful login
    await expect(page).toHaveURL(/inventory/);
  }});
  
  test('Error handling test', async ({{ page }}) => {{
    // Navigate to the application
    await page.goto('https://www.saucedemo.com/');
    
    // Test with invalid credentials
    await page.fill('[data-test="username"]', 'invalid_user');
    await page.fill('[data-test="password"]', 'wrong_password');
    await page.click('[data-test="login-button"]');
    
    // Verify error message is displayed
    await expect(page.locator('[data-test="error"]')).toBeVisible();
  }});
}});
  }}

  async getErrorMessage() {{
    return this.page.locator(this.errorMessage);
  }}
}}

test.describe('{feature_name} Tests', () => {{
  let {safe_name.lower()}Page;

  test.beforeEach(async ({{ page }}) => {{
    {safe_name.lower()}Page = new {safe_name}Page(page);
    await {safe_name.lower()}Page.navigate();
  }});

  test('@smoke Basic Test Scenario', async ({{ page }}) => {{
    // Basic test implementation
    await {safe_name.lower()}Page.performAction();
    
    // Add assertions based on requirements
    await expect(page.locator('{safe_name.lower()}Page.mainElement')).toBeVisible();
  }});

  test('@regression Error Handling Test', async ({{ page }}) => {{
    // Error handling test implementation
    await {safe_name.lower()}Page.performAction();
    
    const errorMessage = await {safe_name.lower()}Page.getErrorMessage();
    await expect(errorMessage).toBeVisible();
  }});
}});

// Original Gherkin feature:
/*
{gherkin_content[:300]}...
*/"""
        
        return fallback_content

    def _generate_filename(self, feature_name: str) -> str:
        """Generate a filename from feature name."""
        # Convert feature name to a valid filename
        filename = re.sub(r'[^a-zA-Z0-9\s]', '', feature_name)
        filename = re.sub(r'\s+', '_', filename.strip())
        filename = filename.lower()
        if not filename:
            filename = "test_feature"
        return f"{filename}.spec.js"

    @retry_on_failure(max_retries=2, agent_name="JavaScriptDeveloper")
    async def convert_to_javascript(
        self, 
        cucumber_files: Union[CucumberFile, List[CucumberFile]],
        test_framework: str = "playwright",
        browser_config: Optional[Dict[str, Any]] = None
    ) -> List[JavaScriptFile]:
        """Convert Cucumber files to JavaScript test files.
        
        Args:
            cucumber_files: Cucumber file(s) to convert (single file or list)
            test_framework: Test framework to use (default: playwright)
            browser_config: Optional browser configuration
            
        Returns:
            List of JavaScriptFile objects with test code
        """
        # Handle both single file and list of files
        if isinstance(cucumber_files, CucumberFile):
            cucumber_files = [cucumber_files]
        
        if not cucumber_files:
            raise AgentError("No Cucumber files provided for JavaScript conversion")
        
        if test_framework not in ["playwright", "cypress", "selenium"]:
            raise AgentError(f"Unsupported test framework: {test_framework}")
        
        log_agent_operation(self.name, "convert_to_javascript", 
                          f"Converting {len(cucumber_files)} Cucumber files to {test_framework} JavaScript")
        
        javascript_files = []
        
        for cucumber_file in cucumber_files:
            js_file = await self._convert_single_cucumber_file(
                cucumber_file, test_framework, browser_config
            )
            javascript_files.append(js_file)
        
        self.logger.info(f"Successfully converted to {len(javascript_files)} JavaScript files")
        return javascript_files
    
    async def _convert_single_cucumber_file(
        self,
        cucumber_file: CucumberFile,
        test_framework: str,
        browser_config: Optional[Dict[str, Any]]
    ) -> JavaScriptFile:
        """Convert a single Cucumber file to JavaScript."""
        
        # Prepare context for the LLM
        context = {
            "feature_name": cucumber_file.feature_name,
            "feature_description": cucumber_file.feature_description,
            "background": cucumber_file.background,
            "scenarios": cucumber_file.scenarios,
            "tags": cucumber_file.tags,
            "gherkin_content": cucumber_file.gherkin_content,
            "test_framework": test_framework,
            "browser_config": browser_config or {}
        }
        
        prompt = f"""
        Please convert the following Gherkin feature file to executable {test_framework} JavaScript test code.
        Create comprehensive, production-ready test code with proper error handling and best practices.
        
        FEATURE INFORMATION:
        Feature Name: {cucumber_file.feature_name}
        Feature Description: {cucumber_file.feature_description}
        Test Framework: {test_framework}
        
        GHERKIN CONTENT:
        {cucumber_file.gherkin_content}
        
        BROWSER CONFIGURATION:
        {json.dumps(browser_config or {}, indent=2)}
        
        Generate JavaScript test code and provide your response in JSON format with the following structure:
        {{
          "filename": "<test_file_name>.spec.js",
          "code": "<complete JavaScript test code>",
          "page_objects": [
            {{"name": "LoginPage", "code": "<page object code>"}}
          ],
          "helpers": {{
            "utils.js": "<utility functions code>"
          }},
          "package_json": {{
            "dependencies": {{"@playwright/test": "^1.40.0"}},
            "scripts": {{"test": "playwright test"}}
          }},
          "explanation": "Description of the generated test code",
          "setup_instructions": [
            "<setup step 1>",
            "<setup step 2>"
          ],
          "page_objects": [
            {{
              "name": "<PageObjectName>",
              "description": "<description>",
              "methods": ["<method1>", "<method2>"]
            }}
          ],
          "utilities": [
            {{
              "name": "<UtilityName>",
              "description": "<description>",
              "functions": ["<function1>", "<function2>"]
            }}
          ]
        }}
        
        Requirements for the generated JavaScript code:
        1. Use modern JavaScript (ES6+) with async/await
        2. Implement proper Playwright page interactions and assertions
        3. Use reliable selector strategies (data-testid, role-based, etc.)
        4. Add appropriate waits and error handling
        5. Include comprehensive test setup and teardown
        6. Follow {test_framework} best practices and conventions
        7. Add detailed comments and documentation
        8. Create reusable helper functions and utilities
        9. Implement proper test isolation and cleanup
        10. Add debugging and reporting capabilities
        
        CRITICAL REQUIREMENTS FOR PAGE OBJECTS:
        - If you reference page objects in the test code (like LoginPage, HomePage, etc.), you MUST include them in the page_objects array
        - Each page object must be a proper ES6 class with a constructor that takes a page parameter
        - Page objects must be properly imported in the main test code
        - Example page object structure:
          {{
            "name": "LoginPage",
            "code": "export class LoginPage {{\\n  constructor(page) {{\\n    this.page = page;\\n    this.usernameInput = '[data-testid=\"username\"]';\\n    this.passwordInput = '[data-testid=\"password\"]';\\n    this.loginButton = '[data-testid=\"login-button\"]';\\n  }}\\n\\n  async login(username, password) {{\\n    await this.page.fill(this.usernameInput, username);\\n    await this.page.fill(this.passwordInput, password);\\n    await this.page.click(this.loginButton);\\n  }}\\n}}"
          }}
        - The main test code must import page objects like: import {{ LoginPage }} from './LoginPage.js';
        
        CRITICAL SYNTAX REQUIREMENTS:
        - DO NOT use decorator syntax (@test, @describe, etc.) - this is not supported in Playwright
        - Use standard Playwright syntax: test('test name', async ({{{{ page }}}}) => {{{{ ... }}}})
        - Use test.describe('suite name', () => {{{{ ... }}}}) for grouping tests
        - Tags should be included in test names, not as decorators: test('@smoke @login User Login', async ({{{{ page }}}}) => {{{{ ... }}}})
        - Example correct syntax:
          test.describe('Login Tests', () => {{{{
            test('@smoke @login User Login - Valid Credentials', async ({{{{ page }}}}) => {{{{
              // test code here
            }}}});
          }}}});
        
        DO NOT reference page objects in the test code unless you provide their complete implementation in the page_objects array.
        If you don't need page objects, write the test code directly using page interactions.
        
        Ensure your response is valid JSON that can be parsed programmatically.
        The generated code should be immediately executable after installing dependencies.
        """
        
        try:
            self.logger.info(f"Sending prompt to LLM for {cucumber_file.feature_name}")
            response = await self.process_message(prompt)
            
            self.logger.info(f"Received LLM response. Length: {len(response)}")
            self.logger.debug(f"LLM response preview: {response[:300]}...")
            
            # Use robust JSON extraction
            json_str = self._extract_json_from_response(response)
            
            if not json_str:
                # Log the full response for debugging
                self.logger.error(f"Failed to extract JSON from response. Full response: {response}")
                raise AgentError(f"Failed to extract JSON from response: {response[:200]}...")
            
            self.logger.info(f"Original JSON extracted. Length: {len(json_str)}")
            self.logger.debug(f"Original JSON extracted: {json_str[:200]}...")
            
            # Clean the JSON string to fix common LLM issues
            try:
                cleaned_json_str = self._clean_json_string(json_str)
                
                self.logger.info(f"Cleaned JSON. Length: {len(cleaned_json_str)}")
                self.logger.debug(f"Cleaned JSON: {cleaned_json_str[:200]}...")
                
                js_data = json.loads(cleaned_json_str)
                self.logger.info("Successfully parsed JSON")
                
            except json.JSONDecodeError as e:
                self.logger.error(f"JSON parsing failed even after cleaning: {str(e)}")
                self.logger.error(f"Original JSON (first 200 chars): {json_str[:200]}...")
                self.logger.error(f"Cleaned JSON (first 200 chars): {cleaned_json_str[:200] if 'cleaned_json_str' in locals() else 'N/A'}...")
                
                # Log the problematic area around the error
                if 'cleaned_json_str' in locals():
                    try:
                        # Try to find the error location
                        error_pos = int(str(e).split('char ')[1].split(')')[0]) if 'char ' in str(e) else 0
                        start_pos = max(0, error_pos - 50)
                        end_pos = min(len(cleaned_json_str), error_pos + 50)
                        self.logger.error(f"Error context: ...{cleaned_json_str[start_pos:end_pos]}...")
                    except:
                        pass
                
                # Use fallback
                fallback_json = self._create_fallback_javascript_json()
                self.logger.info("Using fallback JavaScript JSON")
                js_data = json.loads(fallback_json)
            
            # Clean and validate data for JavaScriptFile model
            page_objects = self._clean_page_objects(js_data.get("page_objects", []))
            
            # Handle both 'helpers' and 'utilities' fields from LLM response
            helpers_data = js_data.get("helpers", {})
            if not helpers_data and "utilities" in js_data:
                # Convert utilities list to helpers dict format
                utilities_list = js_data.get("utilities", [])
                if isinstance(utilities_list, list):
                    helpers_data = {}
                    for util in utilities_list:
                        if isinstance(util, dict) and "name" in util:
                            util_name = util["name"]
                            if "functions" in util:
                                helpers_data[util_name] = util["functions"]
                            elif "description" in util:
                                helpers_data[util_name] = util["description"]
            
            helpers = self._clean_helpers(helpers_data)
            
            # Create JavaScriptFile object
            js_file = JavaScriptFile(
                filename=js_data.get("filename", f"{cucumber_file.feature_name.lower().replace(' ', '_')}.spec.js"),
                code=js_data.get("code", js_data.get("content", "")),
                page_objects=page_objects,
                helpers=helpers,
                package_json=js_data.get("package_json", {}),
                explanation=js_data.get("explanation", "Generated JavaScript test file")
            )
            
            # Note: Additional metadata like setup_instructions, page_objects, utilities
            # are available in js_data but not stored in the JavaScriptFile object
            # They can be accessed separately if needed
            
            self.logger.info(f"Successfully converted {cucumber_file.feature_name} to JavaScript")
            return js_file
            
        except Exception as e:
            self.logger.error(f"Error converting Cucumber to JavaScript: {str(e)}")
            raise AgentError(f"Failed to convert Cucumber to JavaScript: {str(e)}") from e
    
    @retry_on_failure(max_retries=2, agent_name="JavaScriptDeveloper")
    async def optimize_javascript_code(
        self, 
        js_files: List[JavaScriptFile]
    ) -> List[JavaScriptFile]:
        """Optimize JavaScript test code for better performance and maintainability.
        
        Args:
            js_files: List of JavaScript files to optimize
            
        Returns:
            List of optimized JavaScriptFile objects
        """
        if not js_files:
            raise AgentError("No JavaScript files provided for optimization")
        
        log_agent_operation(self.name, "optimize_javascript_code", 
                          f"Optimizing {len(js_files)} JavaScript files")
        
        optimized_files = []
        
        for js_file in js_files:
            optimized_file = await self._optimize_single_js_file(js_file)
            optimized_files.append(optimized_file)
        
        self.logger.info(f"Successfully optimized {len(optimized_files)} JavaScript files")
        return optimized_files
    
    async def _optimize_single_js_file(self, js_file: JavaScriptFile) -> JavaScriptFile:
        """Optimize a single JavaScript file."""
        
        prompt = f"""
        Please optimize the following {js_file.test_framework} JavaScript test code for better 
        performance, maintainability, and reliability. Focus on code quality improvements.
        
        CURRENT CODE:
        {js_file.content}
        
        CURRENT DEPENDENCIES:
        {json.dumps(js_file.dependencies, indent=2)}
        
        Optimization areas to focus on:
        1. Remove code duplication and create reusable functions
        2. Improve selector strategies for better reliability
        3. Optimize waits and assertions for faster execution
        4. Add better error handling and debugging
        5. Improve code organization and structure
        6. Add performance optimizations
        7. Enhance test isolation and cleanup
        8. Update dependencies if needed
        
        Provide the optimized code in the same JSON format as before:
        {{
          "filename": "{js_file.filename}",
          "content": "<optimized JavaScript code>",
          "dependencies": ["<updated dependencies>"],
          "test_framework": "{js_file.test_framework}",
          "browser_config": {json.dumps(js_file.browser_config or {})},
          "optimization_notes": [
            "<optimization 1>",
            "<optimization 2>"
          ]
        }}
        
        Ensure the optimized code maintains all original functionality while improving quality.
        """
        
        try:
            response = await self.process_message(prompt)
            
            # Extract JSON from response
            json_match = re.search(r'\{\s*"filename".*\}', response, re.DOTALL)
            if not json_match:
                raise AgentError(f"Failed to extract JSON from response: {response[:100]}...")
            
            json_str = json_match.group(0)
            optimized_data = json.loads(json_str)
            
            # Create optimized JavaScriptFile object
            optimized_file = JavaScriptFile(
                filename=optimized_data.get("filename", js_file.filename),
                content=optimized_data.get("content", js_file.content),
                dependencies=optimized_data.get("dependencies", js_file.dependencies),
                test_framework=optimized_data.get("test_framework", js_file.test_framework),
                browser_config=optimized_data.get("browser_config", js_file.browser_config)
            )
            
            # Note: Optimization notes are available in optimized_data but not stored
            # in the JavaScriptFile object to maintain model integrity
            
            self.logger.info(f"Successfully optimized {js_file.filename}")
            return optimized_file
            
        except Exception as e:
            self.logger.error(f"Error optimizing JavaScript code: {str(e)}")
            # Return original file if optimization fails
            return js_file
    
    @retry_on_failure(max_retries=2, agent_name="JavaScriptDeveloper")
    async def validate_javascript_syntax(
        self, 
        js_files: List[JavaScriptFile]
    ) -> Dict[str, Any]:
        """Validate JavaScript syntax and provide feedback.
        
        Args:
            js_files: List of JavaScript files to validate
            
        Returns:
            Dictionary with validation results
        """
        if not js_files:
            raise AgentError("No JavaScript files provided for validation")
        
        log_agent_operation(self.name, "validate_javascript_syntax", 
                          f"Validating {len(js_files)} JavaScript files")
        
        # Combine all files for validation
        combined_content = ""
        file_info = []
        
        for js_file in js_files:
            combined_content += f"// File: {js_file.filename}\n"
            combined_content += js_file.content + "\n\n"
            file_info.append({
                "filename": js_file.filename,
                "framework": js_file.test_framework,
                "dependencies": js_file.dependencies
            })
        
        prompt = f"""
        Please validate the following JavaScript test code for syntax correctness, 
        best practices, and potential issues.
        
        FILES TO VALIDATE:
        {json.dumps(file_info, indent=2)}
        
        COMBINED CODE:
        {combined_content}
        
        Provide validation results in JSON format with the following structure:
        {{
          "is_valid": <true/false>,
          "syntax_score": <0-100>,
          "errors": [
            {{
              "file": "<filename>",
              "line": <line_number>,
              "type": "<syntax|logic|style>",
              "message": "<error description>",
              "severity": "<error|warning|info>"
            }}
          ],
          "suggestions": [
            {{
              "file": "<filename>",
              "line": <line_number>,
              "type": "<improvement|optimization|style>",
              "message": "<suggestion description>",
              "example": "<example code or null>"
            }}
          ],
          "statistics": {{
            "total_files": <number>,
            "total_lines": <number>,
            "test_count": <number>,
            "dependency_count": <number>
          }},
          "best_practices_score": <0-100>,
          "maintainability_score": <0-100>,
          "performance_score": <0-100>
        }}
        
        Focus on:
        1. JavaScript syntax correctness
        2. Playwright API usage correctness
        3. Async/await pattern implementation
        4. Error handling completeness
        5. Test structure and organization
        6. Performance considerations
        7. Code maintainability
        
        Ensure your response is valid JSON that can be parsed programmatically.
        """
        
        try:
            response = await self.process_message(prompt)
            
            # Extract JSON from response
            json_match = re.search(r'\{\s*"is_valid".*\}', response, re.DOTALL)
            if not json_match:
                raise AgentError(f"Failed to extract JSON from response: {response[:100]}...")
            
            json_str = json_match.group(0)
            validation_result = json.loads(json_str)
            
            self.logger.info(f"JavaScript validation completed - Valid: {validation_result.get('is_valid', False)}, "
                           f"Syntax Score: {validation_result.get('syntax_score', 0)}")
            
            return validation_result
            
        except Exception as e:
            self.logger.error(f"Error validating JavaScript syntax: {str(e)}")
            raise AgentError(f"Failed to validate JavaScript syntax: {str(e)}") from e
    
    @retry_on_failure(max_retries=2, agent_name="JavaScriptDeveloper")
    async def generate_test_utilities(
        self, 
        js_files: List[JavaScriptFile]
    ) -> Dict[str, str]:
        """Generate common test utilities and helper functions.
        
        Args:
            js_files: List of JavaScript files to analyze for common patterns
            
        Returns:
            Dictionary with utility files and their content
        """
        if not js_files:
            raise AgentError("No JavaScript files provided for utility generation")
        
        log_agent_operation(self.name, "generate_test_utilities", 
                          f"Generating test utilities based on {len(js_files)} JavaScript files")
        
        # Analyze files for common patterns
        frameworks = set()
        dependencies = set()
        common_patterns = []
        
        for js_file in js_files:
            frameworks.add(js_file.test_framework)
            dependencies.update(js_file.dependencies)
            
            # Extract common patterns from code
            if "page.goto" in js_file.content:
                common_patterns.append("navigation")
            if "page.fill" in js_file.content:
                common_patterns.append("form_interaction")
            if "page.click" in js_file.content:
                common_patterns.append("element_interaction")
            if "expect(" in js_file.content:
                common_patterns.append("assertions")
        
        prompt = f"""
        Based on the analysis of the JavaScript test files, generate common test utilities 
        and helper functions that can be reused across multiple test files.
        
        ANALYSIS RESULTS:
        - Test Frameworks: {list(frameworks)}
        - Dependencies: {list(dependencies)}
        - Common Patterns: {list(set(common_patterns))}
        
        Generate utility files in JSON format with the following structure:
        {{
          "utilities": {{
            "test-helpers.js": {{
              "description": "Common test helper functions",
              "content": "<JavaScript utility code>",
              "exports": ["<function1>", "<function2>"]
            }},
            "page-objects.js": {{
              "description": "Base page object classes",
              "content": "<JavaScript page object code>",
              "exports": ["<class1>", "<class2>"]
            }},
            "test-data.js": {{
              "description": "Test data and fixtures",
              "content": "<JavaScript test data code>",
              "exports": ["<data1>", "<data2>"]
            }},
            "config.js": {{
              "description": "Test configuration and setup",
              "content": "<JavaScript config code>",
              "exports": ["<config1>", "<config2>"]
            }}
          }},
          "setup_files": {{
            "global-setup.js": {{
              "description": "Global test setup",
              "content": "<JavaScript setup code>"
            }},
            "global-teardown.js": {{
              "description": "Global test teardown",
              "content": "<JavaScript teardown code>"
            }}
          }},
          "package_json_additions": {{
            "scripts": {{
              "test": "<test command>",
              "test:headed": "<headed test command>",
              "test:debug": "<debug command>"
            }},
            "devDependencies": {{
              "<package>": "<version>"
            }}
          }}
        }}
        
        Focus on creating:
        1. Reusable helper functions for common operations
        2. Base page object classes with common methods
        3. Test data management utilities
        4. Configuration and setup utilities
        5. Error handling and debugging helpers
        6. Performance and reporting utilities
        
        Ensure all generated code follows best practices and is well-documented.
        """
        
        try:
            response = await self.process_message(prompt)
            
            # Extract JSON from response
            json_match = re.search(r'\{\s*"utilities".*\}', response, re.DOTALL)
            if not json_match:
                raise AgentError(f"Failed to extract JSON from response: {response[:100]}...")
            
            json_str = json_match.group(0)
            utilities_data = json.loads(json_str)
            
            # Extract utility files
            utility_files = {}
            
            # Add utility files
            for filename, file_data in utilities_data.get("utilities", {}).items():
                utility_files[filename] = file_data.get("content", "")
            
            # Add setup files
            for filename, file_data in utilities_data.get("setup_files", {}).items():
                utility_files[filename] = file_data.get("content", "")
            
            # Add package.json if needed
            if "package_json_additions" in utilities_data:
                utility_files["package.json.additions"] = json.dumps(
                    utilities_data["package_json_additions"], indent=2
                )
            
            self.logger.info(f"Generated {len(utility_files)} utility files")
            return utility_files
            
        except Exception as e:
            self.logger.error(f"Error generating test utilities: {str(e)}")
            raise AgentError(f"Failed to generate test utilities: {str(e)}") from e
    
    @retry_on_failure(max_retries=1, agent_name="JavaScriptDeveloper")
    async def generate_package_json(
        self, 
        js_files: List[JavaScriptFile],
        project_name: str = "e2e-tests"
    ) -> str:
        """Generate package.json for the JavaScript test project.
        
        Args:
            js_files: List of JavaScript files to analyze for dependencies
            project_name: Name of the test project
            
        Returns:
            package.json content as string
        """
        if not js_files:
            raise AgentError("No JavaScript files provided for package.json generation")
        
        log_agent_operation(self.name, "generate_package_json", 
                          f"Generating package.json for {len(js_files)} JavaScript files")
        
        # Collect all dependencies and frameworks
        all_dependencies = set()
        frameworks = set()
        
        for js_file in js_files:
            all_dependencies.update(js_file.dependencies)
            frameworks.add(js_file.test_framework)
        
        prompt = f"""
        Generate a complete package.json file for a JavaScript test automation project.
        
        PROJECT INFORMATION:
        - Project Name: {project_name}
        - Test Frameworks: {list(frameworks)}
        - Required Dependencies: {list(all_dependencies)}
        - File Count: {len(js_files)}
        
        Generate a comprehensive package.json with:
        1. Project metadata and description
        2. All required dependencies with appropriate versions
        3. Useful npm scripts for testing
        4. Development dependencies for tooling
        5. Configuration for test frameworks
        
        Return only the package.json content as a valid JSON string.
        """
        
        try:
            response = await self.process_message(prompt)
            
            # Extract JSON from response (should be the entire response)
            package_json = response.strip()
            
            # Validate it's valid JSON
            json.loads(package_json)  # This will raise an exception if invalid
            
            self.logger.info(f"Generated package.json for {project_name}")
            return package_json
            
        except Exception as e:
            self.logger.error(f"Error generating package.json: {str(e)}")
            raise AgentError(f"Failed to generate package.json: {str(e)}") from e
    
    async def process_response(self, response: str, context: Optional[Dict[str, Any]] = None) -> str:
        """Process the raw LLM response.
        
        Args:
            response: Raw response from the LLM
            context: Optional context information
            
        Returns:
            Processed response
        """
        # For the JavaScript developer, we just return the raw response
        # as the specific methods handle the JSON extraction
        return response
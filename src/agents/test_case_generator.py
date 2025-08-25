"""Test Case Generator Agent for creating comprehensive test cases."""

import json
import re
from typing import Any, Dict, List, Optional

from ..core.models import TestCase, TestStep, AnalysisResult
from .base import BaseAgent, AgentError
from .error_handling import retry_on_failure, validate_input
from .logging_config import log_agent_operation


class TestCaseGeneratorAgent(BaseAgent):
    """Agent for generating comprehensive test cases from requirements.
    
    This agent specializes in creating detailed test cases including positive,
    negative, and edge cases based on analyzed requirements.
    """
    
    def __init__(
        self,
        name: str = "TestCaseGenerator",
        system_message: Optional[str] = None,
        **kwargs
    ):
        """Initialize the Test Case Generator Agent.
        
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
        """Get the default system message for the Test Case Generator Agent."""
        return """
        You are a Test Case Generator Agent specializing in creating comprehensive 
        test cases for software applications. Your expertise includes:
        
        1. Generating positive test cases for happy path scenarios
        2. Creating negative test cases for error conditions and invalid inputs
        3. Designing edge cases for boundary conditions and unusual scenarios
        4. Prioritizing test cases based on risk and business impact
        5. Creating detailed test steps with clear preconditions and expected results
        6. Ensuring comprehensive test coverage across all requirements
        7. Organizing test cases by categories and test types
        
        Your primary goal is to generate thorough test cases that will effectively
        validate software functionality and catch potential defects. You should
        consider various testing perspectives including functional, usability,
        security, performance, and compatibility testing where applicable.
        
        When generating test cases, follow these principles:
        1. Create clear, actionable test steps that can be executed by testers
        2. Include specific test data and expected results
        3. Cover both valid and invalid input scenarios
        4. Consider user workflows and real-world usage patterns
        5. Prioritize test cases based on risk and business criticality
        6. Ensure test cases are independent and can be executed in any order
        7. Include appropriate setup and cleanup steps
        
        IMPORTANT: Always generate test cases in plain text format, never in JSON format.
        Use the structured text format with clear headings like "TEST CASE:", "TITLE:", etc.
        Do not use JSON arrays, objects, or any JSON syntax in your responses.
        
        Always maintain a systematic approach and focus on creating test cases
        that provide maximum coverage with optimal efficiency.
        """
    
    def _extract_json_from_response_DEPRECATED(self, response: str) -> Optional[str]:
        """DEPRECATED: Extract JSON from LLM response using multiple strategies."""
        self.logger.warning("DEPRECATED: JSON extraction method called - should use text-based approach")
        return None
        
        # Strategy 2: Use regex patterns
        json_patterns = [
            # Look for complete JSON arrays
            r'\[[\s\S]*?\](?=\s*(?:$|[^,\]\}]))',  # Complete array to end or non-JSON char
            # Look for arrays with objects
            r'\[\s*\{[\s\S]*?\}\s*(?:,\s*\{[\s\S]*?\}\s*)*\]',  # Array of objects
            # Any array content
            r'\[[\s\S]*?\]',  # Any array content
            # Single object (convert to array)
            r'\{[\s\S]*?\}',  # Single object
        ]
        
        for i, pattern in enumerate(json_patterns):
            matches = re.findall(pattern, response, re.DOTALL)
            for match in matches:
                # Try to validate the match
                try:
                    # Basic validation - check if it looks like valid JSON structure
                    if self._is_likely_valid_json(match):
                        self.logger.info(f"Found JSON using pattern {i+1}")
                        return match
                except Exception:
                    continue
        
        self.logger.warning("No valid JSON found in response")
        return None
    
    def _find_balanced_json_array(self, text: str) -> Optional[str]:
        """Find JSON array with properly balanced brackets and braces."""
        start_idx = text.find('[')
        if start_idx == -1:
            return None
        
        bracket_count = 0
        brace_count = 0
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
                if char == '[':
                    bracket_count += 1
                elif char == ']':
                    bracket_count -= 1
                elif char == '{':
                    brace_count += 1
                elif char == '}':
                    brace_count -= 1
                
                # If we've closed all brackets and braces, we found a complete JSON
                if bracket_count == 0 and brace_count == 0 and i > start_idx:
                    json_candidate = text[start_idx:i+1]
                    if self._is_likely_valid_json(json_candidate):
                        return json_candidate
        
        return None
    
    def _is_likely_valid_json(self, text: str) -> bool:
        """Check if text is likely to be valid JSON."""
        text = text.strip()
        if not text:
            return False
        
        # Must start with [ or {
        if not (text.startswith('[') or text.startswith('{')):
            return False
        
        # Must end with ] or }
        if not (text.endswith(']') or text.endswith('}')):
            return False
        
        # Should contain some JSON-like content
        if '"id"' not in text and '"title"' not in text:
            return False
        
        # Try a quick parse test
        try:
            json.loads(text)
            return True
        except json.JSONDecodeError:
            # Still might be valid after cleaning
            return True
    
    def _clean_json_string_DEPRECATED(self, json_str: str) -> str:
        """DEPRECATED: Clean JSON string to fix common LLM-generated JSON issues."""
        self.logger.warning("DEPRECATED: JSON cleaning method called - should use text-based approach")
        return json_str
        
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
        
        # Specific fixes for test case JSON structure (same as Cucumber specialist)
        # Fix the specific error pattern: missing comma after keyword value
        cleaned = re.sub(r'("(?:Given|When|Then|And|But)"),(\s*"text")', r'\1,\2', cleaned)
        
        # Fix the exact pattern from the error: "When", \n "text": "..."
        cleaned = re.sub(r'("(?:Given|When|Then|And|But)"),\s*\n\s*("text")', r'\1,\n          \2', cleaned)
        
        # Fix the specific error pattern: "Given", followed by newline and "text": "value":
        cleaned = re.sub(r'("(?:Given|When|Then|And|But)"),\s*\n\s*("text":\s*"[^"]*"):', r'\1,\n          \2', cleaned)
        
        # Fix colon after text value (should be comma)
        cleaned = re.sub(r'("text":\s*"[^"]*"):\s*', r'\1,', cleaned)
        
        # Fix missing commas in step objects specifically
        cleaned = re.sub(r'("keyword":\s*"[^"]*")\s+("text")', r'\1,\2', cleaned)
        cleaned = re.sub(r'("text":\s*"[^"]*")\s+("")', r'\1,\2', cleaned)
        
        # Fix the exact error pattern from logs
        cleaned = re.sub(r'("keyword":\s*"(?:Given|When|Then|And|But)"),\s*\n\s*("text":\s*"[^"]*"):', r'\1,\n        \2', cleaned)
        
        # More aggressive JSON structure fixes
        # Fix missing commas in arrays at specific positions (line 20 column 60 pattern)
        cleaned = re.sub(r'(\])\s*\n\s*(\{)', r'\1,\n    \2', cleaned)
        cleaned = re.sub(r'(\})\s*\n\s*(\])', r'\1\n  \2', cleaned)
        
        # Fix incomplete JSON structures
        # Ensure arrays are properly closed
        if cleaned.count('[') > cleaned.count(']'):
            cleaned += ']' * (cleaned.count('[') - cleaned.count(']'))
        if cleaned.count('{') > cleaned.count('}'):
            cleaned += '}' * (cleaned.count('{') - cleaned.count('}'))
        
        # Fix common patterns that cause delimiter errors
        # Pattern: "value" followed by newline and another key without comma
        cleaned = re.sub(r'("(?:[^"\\]|\\.)*")\s*\n\s*("(?:id|title|description|category|priority|type|preconditions|test_data|steps|expected_result|tags|estimated_duration)")', r'\1,\n    \2', cleaned)
        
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
        
        # Try to fix common structural issues
        # Ensure proper array structure
        if not cleaned.strip().startswith('['):
            # If it looks like a single object, wrap it in an array
            if cleaned.strip().startswith('{'):
                cleaned = '[' + cleaned + ']'
        
        self.logger.debug(f"Cleaned JSON content: {cleaned[:500]}...")
        
        try:
            # Test if the cleaned JSON is valid
            json.loads(cleaned)
            self.logger.info("Successfully cleaned JSON")
            return cleaned
        except json.JSONDecodeError as e:
            # If still invalid, try a more aggressive approach
            self.logger.warning(f"JSON cleaning failed, attempting fallback: {str(e)}")
            self.logger.debug(f"Failed cleaned JSON: {cleaned[:500]}...")
            return self._fallback_json_extraction(json_str)
    
    def _fallback_json_extraction(self, text: str) -> str:
        """Fallback method to extract valid JSON from malformed text."""
        self.logger.info("Attempting fallback JSON extraction")
        
        # First, try to extract any JSON-like structure and fix it
        # Look for patterns that might contain test case data
        patterns = [
            # Look for complete test case arrays with proper structure
            r'\[\s*\{[^{}]*"id"[^{}]*"title"[^{}]*"steps"[^{}]*\}(?:\s*,\s*\{[^{}]*"id"[^{}]*"title"[^{}]*"steps"[^{}]*\})*\s*\]',
            # Look for any array that contains objects with id field
            r'\[\s*\{[^{}]*"id"[^{}]*\}(?:\s*,\s*\{[^{}]*"id"[^{}]*\})*\s*\]',
            # Look for any valid JSON array structure
            r'\[[\s\S]*?\]',
            # Look for single object and convert to array
            r'\{[\s\S]*?\}',
        ]
        
        for i, pattern in enumerate(patterns):
            self.logger.debug(f"Trying pattern {i+1}: {pattern[:50]}...")
            matches = re.findall(pattern, text, re.DOTALL)
            
            for j, match in enumerate(matches):
                self.logger.debug(f"Found match {j+1}: {match[:100]}...")
                
                try:
                    # Clean the match before parsing
                    cleaned_match = self._basic_json_clean(match)
                    parsed = json.loads(cleaned_match)
                    
                    # If it's a single object, convert to array
                    if isinstance(parsed, dict):
                        parsed = [parsed]
                    
                    # Validate that we have at least some test case structure
                    if isinstance(parsed, list) and len(parsed) > 0:
                        # Check if first item looks like a test case
                        first_item = parsed[0]
                        if isinstance(first_item, dict) and ('id' in first_item or 'title' in first_item):
                            self.logger.info(f"Successfully extracted {len(parsed)} test cases from pattern {i+1}")
                            return json.dumps(parsed)
                    
                except json.JSONDecodeError as e:
                    self.logger.debug(f"Match {j+1} failed to parse: {str(e)}")
                    continue
        
        # Try to extract individual test case objects and combine them
        self.logger.info("Attempting to extract individual test case objects")
        test_case_objects = []
        
        # Look for individual test case objects with more flexible patterns
        object_patterns = [
            r'\{[^{}]*"id"[^{}]*"title"[^{}]*\}',  # Simple objects
            r'\{(?:[^{}]|\{[^{}]*\})*"id"(?:[^{}]|\{[^{}]*\})*"title"(?:[^{}]|\{[^{}]*\})*\}',  # Nested objects
            r'\{[\s\S]*?"id"[\s\S]*?"title"[\s\S]*?\}',  # Any content between
        ]
        
        for pattern in object_patterns:
            matches = re.findall(pattern, text, re.DOTALL)
            for match in matches:
                try:
                    cleaned_match = self._basic_json_clean(match)
                    parsed = json.loads(cleaned_match)
                    if isinstance(parsed, dict) and ('id' in parsed or 'title' in parsed):
                        test_case_objects.append(parsed)
                except json.JSONDecodeError:
                    continue
        
        if test_case_objects:
            self.logger.info(f"Extracted {len(test_case_objects)} individual test case objects")
            return json.dumps(test_case_objects)
        
        # Try to fix the JSON by reconstructing it from partial matches
        self.logger.info("Attempting to reconstruct JSON from partial matches")
        
        # Look for key-value pairs and try to reconstruct test cases
        id_matches = re.findall(r'"id":\s*"([^"]*)"', text)
        title_matches = re.findall(r'"title":\s*"([^"]*)"', text)
        
        if id_matches and title_matches and len(id_matches) == len(title_matches):
            reconstructed_cases = []
            for i, (test_id, title) in enumerate(zip(id_matches, title_matches)):
                reconstructed_case = {
                    "id": test_id,
                    "title": title,
                    "description": f"Test case for {title}",
                    "category": "Functional",
                    "priority": "Medium",
                    "type": "Positive",
                    "preconditions": [],
                    "test_data": {},
                    "steps": [{
                        "step_number": 1,
                        "action": f"Execute test for {title}",
                        "expected_result": "Test should pass"
                    }],
                    "expected_result": "Test case executes successfully",
                    "tags": ["generated"],
                    "estimated_duration": 5
                }
                reconstructed_cases.append(reconstructed_case)
            
            if reconstructed_cases:
                self.logger.info(f"Reconstructed {len(reconstructed_cases)} test cases from partial matches")
                return json.dumps(reconstructed_cases)
        
        # If all else fails, create a minimal valid test case
        self.logger.error("Could not extract valid JSON, creating minimal test case")
        minimal_test_case = [{
            "id": "TC-001",
            "title": "Basic Test Case",
            "description": "Generated fallback test case",
            "category": "Functional",
            "priority": "Medium",
            "type": "Positive",
            "preconditions": [],
            "test_data": {},
            "steps": [{
                "step_number": 1,
                "action": "Perform basic test action",
                "expected_result": "Test should pass"
            }],
            "expected_result": "Test case executes successfully",
            "tags": ["fallback"],
            "estimated_duration": 5
        }]
        return json.dumps(minimal_test_case)
    
    def _basic_json_clean(self, json_str: str) -> str:
        """Basic JSON cleaning for fallback extraction."""
        cleaned = json_str.strip()
        
        # Remove trailing commas
        cleaned = re.sub(r',(\s*[}\]])', r'\1', cleaned)
        
        # Fix unquoted keys
        cleaned = re.sub(r'([{,]\s*)([a-zA-Z_][a-zA-Z0-9_]*)\s*:', r'\1"\2":', cleaned)
        
        # Fix single quotes
        cleaned = re.sub(r"'([^']*)'", r'"\1"', cleaned)
        
        return cleaned
    
    @retry_on_failure(max_retries=2, agent_name="TestCaseGenerator")
    async def generate_test_cases_text(
        self, 
        requirements_text: str, 
        analysis_result: Optional[AnalysisResult] = None
    ) -> str:
        """Generate comprehensive test cases from requirements in plain text format.
        
        Args:
            requirements_text: Raw requirements text
            analysis_result: Optional analysis result from Requirements Analyst
            
        Returns:
            Plain text string containing test cases in human-readable format
        """
        # Validate input
        if not requirements_text or not isinstance(requirements_text, str) or len(requirements_text.strip()) == 0:
            raise AgentError("Requirements must be a non-empty string")
        
        log_agent_operation(self.name, "generate_test_cases_text", "Starting text-based test case generation")
        
        # Build context from analysis result if provided
        context = ""
        if analysis_result:
            context = f"""
            ANALYSIS CONTEXT:
            - Requirements Count: {analysis_result.requirements_count}
            - Complexity Score: {analysis_result.complexity_score}
            - Key Features: {', '.join(analysis_result.key_features)}
            - Risk Areas: {', '.join(analysis_result.risk_areas)}
            """
        
        prompt = f"""
        Please generate comprehensive test cases for the following software requirements.
        Create positive, negative, and edge test cases with detailed steps.
        
        {context}
        
        REQUIREMENTS:
        {requirements_text}
        
        IMPORTANT: Generate test cases in PLAIN TEXT format only. Do NOT use JSON format.
        Do NOT use curly braces, square brackets, or any JSON syntax.
        
        Use this exact plain text structure for each test case:

        TEST CASE: TC-001
        TITLE: User Login - Valid Credentials
        DESCRIPTION: Test user login functionality with valid credentials
        CATEGORY: Functional
        PRIORITY: High
        TYPE: Positive
        PRECONDITIONS:
        - User account exists
        - Application is accessible
        TEST DATA:
        - Username: testuser@example.com
        - Password: ValidPass123
        STEPS:
        1. Navigate to login page
           Expected: Login page is displayed
        2. Enter valid username
           Expected: Username is accepted
        3. Enter valid password
           Expected: Password is accepted
        4. Click login button
           Expected: User is successfully logged in and redirected to dashboard
        TAGS: login, authentication, smoke
        ESTIMATED DURATION: 2 minutes

        ---

        Generate multiple test cases covering:
        1. Happy path scenarios (positive cases)
        2. Error conditions and invalid inputs (negative cases)
        3. Boundary conditions and edge cases
        4. Security considerations where applicable
        5. Different user roles and permissions if mentioned
        
        Separate each test case with "---" and ensure clear, readable formatting.
        Remember: Use PLAIN TEXT format only, no JSON, no curly braces, no square brackets.
        """
        
        try:
            self.logger.info(f"Sending prompt to LLM. Requirements length: {len(requirements_text)}")
            response = await self.process_message(prompt)
            
            self.logger.info(f"Received LLM response. Length: {len(response)}")
            self.logger.debug(f"LLM response preview: {response[:300]}...")
            
            # Clean up the response
            cleaned_response = response.strip()
            
            # Ensure we have test cases
            if not cleaned_response or "TEST CASE:" not in cleaned_response:
                self.logger.warning("No test cases found in response, creating fallback")
                cleaned_response = self._create_fallback_text_test_cases(requirements_text)
            
            self.logger.info(f"Successfully generated text-based test cases. Length: {len(cleaned_response)}")
            
            return cleaned_response
            
        except Exception as e:
            self.logger.error(f"Error generating text-based test cases: {str(e)}")
            # Create fallback test cases
            fallback_text = self._create_fallback_text_test_cases(requirements_text)
            self.logger.warning("Using fallback text-based test cases")
            return fallback_text

    def _create_fallback_text_test_cases(self, requirements_text: str) -> str:
        """Create fallback test cases in text format."""
        self.logger.info("Creating fallback text-based test cases")
        
        fallback_text = f"""TEST CASE: TC-001
TITLE: Basic Functionality Test
DESCRIPTION: Test basic functionality based on requirements
CATEGORY: Functional
PRIORITY: High
TYPE: Positive
PRECONDITIONS:
- Application is accessible
- System is in ready state
TEST DATA:
- Input: Valid test data
STEPS:
1. Access the application
   Expected: Application loads successfully
2. Perform basic operation based on requirements
   Expected: Operation completes successfully
3. Verify expected outcome
   Expected: Results match requirements
TAGS: basic, functional
ESTIMATED DURATION: 3 minutes

---

TEST CASE: TC-002
TITLE: Error Handling Test
DESCRIPTION: Test error handling and validation
CATEGORY: Functional
PRIORITY: Medium
TYPE: Negative
PRECONDITIONS:
- Application is accessible
TEST DATA:
- Input: Invalid test data
STEPS:
1. Access the application
   Expected: Application loads successfully
2. Attempt operation with invalid data
   Expected: Appropriate error message is displayed
3. Verify system remains stable
   Expected: System handles error gracefully
TAGS: error-handling, validation
ESTIMATED DURATION: 2 minutes

---

Requirements tested: {requirements_text[:100]}..."""
        
        return fallback_text

    def _parse_text_to_test_cases(self, text_content: str) -> List[TestCase]:
        """Parse text-based test cases back into TestCase objects."""
        test_cases = []
        
        # Split by test case separator
        test_case_blocks = text_content.split('---')
        
        for i, block in enumerate(test_case_blocks):
            block = block.strip()
            if not block or "TEST CASE:" not in block:
                continue
            
            try:
                # Parse each field
                tc_id = self._extract_field(block, "TEST CASE:", "TC-{:03d}".format(i+1))
                title = self._extract_field(block, "TITLE:", f"Test Case {i+1}")
                description = self._extract_field(block, "DESCRIPTION:", "")
                category = self._extract_field(block, "CATEGORY:", "Functional")
                priority = self._extract_field(block, "PRIORITY:", "Medium")
                test_type = self._extract_field(block, "TYPE:", "Positive")
                
                # Normalize test_type to match enum values
                test_type = test_type.lower()
                if test_type == "edge":
                    test_type = "edge-case"
                
                # Parse preconditions
                preconditions = self._extract_list_field(block, "PRECONDITIONS:")
                
                # Parse test data
                test_data = self._extract_test_data(block)
                
                # Parse steps
                steps = self._extract_steps(block)
                
                # Parse tags
                tags_text = self._extract_field(block, "TAGS:", "")
                tags = [tag.strip() for tag in tags_text.split(',') if tag.strip()]
                
                # Parse duration
                duration_text = self._extract_field(block, "ESTIMATED DURATION:", "3")
                estimated_duration = int(re.search(r'\d+', duration_text).group()) if re.search(r'\d+', duration_text) else 3
                
                # Create TestCase object
                test_case = TestCase(
                    id=tc_id,
                    title=title,
                    description=description,
                    test_type=test_type.lower(),
                    priority=priority.lower(),
                    preconditions=preconditions,
                    steps=steps,
                    expected_results=[steps[-1].expected_outcome if steps else "Test should complete successfully"],
                    tags=tags,
                    estimated_duration=estimated_duration
                )
                
                test_cases.append(test_case)
                
            except Exception as e:
                self.logger.warning(f"Failed to parse test case block {i+1}: {str(e)}")
                continue
        
        return test_cases

    def _extract_field(self, text: str, field_name: str, default: str = "") -> str:
        """Extract a single field value from text."""
        pattern = rf"{re.escape(field_name)}\s*(.+?)(?=\n[A-Z]+:|$)"
        match = re.search(pattern, text, re.MULTILINE | re.DOTALL)
        return match.group(1).strip() if match else default

    def _extract_list_field(self, text: str, field_name: str) -> List[str]:
        """Extract a list field (like preconditions) from text."""
        pattern = rf"{re.escape(field_name)}\s*\n((?:- .+\n?)*)"
        match = re.search(pattern, text, re.MULTILINE)
        if not match:
            return []
        
        items = []
        for line in match.group(1).split('\n'):
            line = line.strip()
            if line.startswith('- '):
                items.append(line[2:].strip())
        return items

    def _extract_test_data(self, text: str) -> Dict[str, Any]:
        """Extract test data from text."""
        pattern = r"TEST DATA:\s*\n((?:- .+\n?)*)"
        match = re.search(pattern, text, re.MULTILINE)
        if not match:
            return {}
        
        test_data = {}
        for line in match.group(1).split('\n'):
            line = line.strip()
            if line.startswith('- ') and ':' in line:
                key, value = line[2:].split(':', 1)
                test_data[key.strip()] = value.strip()
        return test_data

    def _extract_steps(self, text: str) -> List[TestStep]:
        """Extract test steps from text."""
        # More flexible pattern to match STEPS section
        pattern = r"STEPS:\s*\n(.*?)(?=\n[A-Z]+:|$)"
        match = re.search(pattern, text, re.MULTILINE | re.DOTALL)
        if not match:
            return []
        
        steps_text = match.group(1).strip()
        if not steps_text:
            return []
        
        steps = []
        
        # Split by numbered steps and process each one
        step_lines = steps_text.split('\n')
        current_step = None
        current_action = ""
        current_expected = ""
        
        for line in step_lines:
            line = line.strip()
            if not line:
                continue
                
            # Check if this is a new step (starts with number and dot)
            step_match = re.match(r'^(\d+)\.\s*(.+)', line)
            if step_match:
                # Save previous step if exists
                if current_step is not None:
                    steps.append(TestStep(
                        step_number=current_step,
                        action=current_action.strip(),
                        expected_outcome=current_expected.strip() if current_expected else "Step should complete successfully",
                        data={}
                    ))
                
                # Start new step
                current_step = int(step_match.group(1))
                current_action = step_match.group(2)
                current_expected = ""
                
            # Check if this is an expected result line
            elif line.lower().startswith('expected:'):
                current_expected = line[9:].strip()  # Remove "Expected:" prefix
            elif current_step is not None:
                # This is a continuation of the current action or expected result
                if current_expected:
                    current_expected += " " + line
                else:
                    current_action += " " + line
        
        # Don't forget the last step
        if current_step is not None:
            steps.append(TestStep(
                step_number=current_step,
                action=current_action.strip(),
                expected_outcome=current_expected.strip() if current_expected else "Step should complete successfully",
                data={}
            ))
        
        return steps

    @retry_on_failure(max_retries=2, agent_name="TestCaseGenerator")
    async def generate_test_cases(
        self, 
        requirements_text: str, 
        analysis_result: Optional[AnalysisResult] = None
    ) -> List[TestCase]:
        """Generate comprehensive test cases from requirements using text-based approach ONLY.
        
        Args:
            requirements_text: Raw requirements text
            analysis_result: Optional analysis result from Requirements Analyst
            
        Returns:
            List of generated TestCase objects
        """
        # Validate input
        if not requirements_text or not isinstance(requirements_text, str) or len(requirements_text.strip()) == 0:
            raise AgentError("Requirements must be a non-empty string")
        
        log_agent_operation(self.name, "generate_test_cases", "Starting PURE text-based test case generation")
        self.logger.info("=== USING ONLY TEXT-BASED APPROACH - NO JSON PROCESSING ===")
        self.logger.info("=== NEW CODE VERSION - TEXT FORMAT ONLY ===")
        
        try:
            # Generate test cases in text format ONLY
            text_content = await self.generate_test_cases_text(requirements_text, analysis_result)
            self.logger.info(f"Generated text content length: {len(text_content)}")
            
            # Parse text back to TestCase objects
            test_cases = self._parse_text_to_test_cases(text_content)
            self.logger.info(f"Parsed {len(test_cases)} test cases from text")
            
            if not test_cases:
                self.logger.warning("No test cases parsed from text, creating minimal fallback")
                # Create a minimal fallback test case
                fallback_case = TestCase(
                    id="TC-001",
                    title="Basic Test Case",
                    description="Generated fallback test case",
                    test_type="positive",
                    priority="medium",
                    preconditions=["System is accessible"],
                    steps=[TestStep(
                        step_number=1,
                        action="Perform basic test action",
                        expected_outcome="Action should complete successfully",
                        data={}
                    )],
                    expected_results=["Test should pass"],
                    tags=["fallback"],
                    estimated_duration=3
                )
                test_cases = [fallback_case]
            
            self.logger.info(f"Successfully generated {len(test_cases)} test cases using text-based approach")
            return test_cases
            
        except Exception as e:
            self.logger.error(f"Error in text-based test case generation: {str(e)}")
            # Create emergency fallback
            emergency_case = TestCase(
                id="TC-EMERGENCY-001",
                title="Emergency Fallback Test Case",
                description="Emergency fallback due to generation error",
                test_type="positive",
                priority="medium",
                preconditions=["System is accessible"],
                steps=[TestStep(
                    step_number=1,
                    action="Perform basic test action",
                    expected_outcome="Action should complete successfully",
                    data={}
                )],
                expected_results=["Test should pass"],
                tags=["emergency", "fallback"],
                estimated_duration=3
            )
            self.logger.warning("Using emergency fallback test case")
            return [emergency_case]
    
    @retry_on_failure(max_retries=2, agent_name="TestCaseGenerator")
    async def generate_test_cases_json_DEPRECATED(
        self, 
        requirements_text: str, 
        analysis_result: Optional[AnalysisResult] = None
    ) -> List[TestCase]:
        """Generate comprehensive test cases from requirements using JSON approach.
        
        Args:
            requirements_text: Raw requirements text
            analysis_result: Optional analysis result from Requirements Analyst
            
        Returns:
            List of generated TestCase objects
        """
        # Validate input
        if not requirements_text or not isinstance(requirements_text, str) or len(requirements_text.strip()) == 0:
            raise AgentError("Requirements must be a non-empty string")
        
        log_agent_operation(self.name, "generate_test_cases_json", "Starting JSON-based test case generation")
        
        # Build context from analysis result if provided
        context = ""
        if analysis_result:
            context = f"""
            ANALYSIS CONTEXT:
            - Requirements Count: {analysis_result.requirements_count}
            - Complexity Score: {analysis_result.complexity_score}
            - Key Features: {', '.join(analysis_result.key_features)}
            - Risk Areas: {', '.join(analysis_result.risk_areas)}
            """
        
        prompt = f"""
        Please generate comprehensive test cases for the following software requirements.
        Create positive, negative, and edge test cases with detailed steps.
        
        {context}
        
        REQUIREMENTS:
        {requirements_text}
        
        Generate test cases in JSON format following this structure:
        [
          {{
            "id": "TC-001",
            "title": "User Login - Valid Credentials",
            "description": "Test user login functionality with valid credentials",
            "category": "Functional",
            "priority": "High",
            "type": "Positive",
            "preconditions": ["User account exists", "Application is accessible"],
            "test_data": {{"username": "testuser@example.com", "password": "ValidPass123"}},
            "steps": [
              {{
                "step_number": 1,
                "action": "Navigate to login page",
                "expected_result": "Login page is displayed"
              }},
              {{
                "step_number": 2,
                "action": "Enter valid username",
                "expected_result": "Username is accepted"
              }}
            ],
            "expected_result": "User is successfully logged in and redirected to dashboard",
            "tags": ["login", "authentication", "smoke"],
            "estimated_duration": 2
          }},
          // More test cases...
        ]
        
        Ensure comprehensive coverage including:
        1. Happy path scenarios (positive cases)
        2. Error conditions and invalid inputs (negative cases)
        3. Boundary conditions and edge cases
        4. Security considerations where applicable
        5. Different user roles and permissions if mentioned
        
        Ensure your response is valid JSON that can be parsed programmatically.
        """
        
        try:
            self.logger.info(f"Sending prompt to LLM. Requirements length: {len(requirements_text)}")
            response = await self.process_message(prompt)
            
            self.logger.info(f"Received LLM response. Length: {len(response)}")
            self.logger.debug(f"LLM response preview: {response[:300]}...")
            
            # Use a more sophisticated JSON extraction method
            json_str = self._extract_json_from_response_DEPRECATED(response)
            
            if not json_str:
                # Log the full response for debugging
                self.logger.error(f"Failed to extract JSON from response. Full response: {response}")
                raise AgentError(f"Failed to extract JSON array from response: {response[:200]}...")
            
            # Log the original JSON for debugging
            self.logger.info(f"Original JSON extracted. Length: {len(json_str)}")
            self.logger.debug(f"Original JSON extracted: {json_str[:200]}...")
            
            # Clean the JSON string to fix common LLM issues
            try:
                cleaned_json_str = self._clean_json_string_DEPRECATED(json_str)
                
                # Log the cleaned JSON for debugging
                self.logger.info(f"Cleaned JSON. Length: {len(cleaned_json_str)}")
                self.logger.debug(f"Cleaned JSON: {cleaned_json_str[:200]}...")
                
                test_cases_data = json.loads(cleaned_json_str)
                self.logger.info(f"Successfully parsed JSON. Found {len(test_cases_data)} test cases")
                
            except json.JSONDecodeError as e:
                # If cleaning failed, log the error and use fallback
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
                
                # Use fallback extraction
                fallback_json = self._fallback_json_extraction(response)
                self.logger.info(f"Using fallback JSON: {fallback_json[:100]}...")
                test_cases_data = json.loads(fallback_json)
                self.logger.warning(f"Using fallback test cases. Found {len(test_cases_data)} test cases")
            
            # Convert to TestCase objects
            test_cases = []
            for i, tc_data in enumerate(test_cases_data):
                # Ensure we have required fields with defaults
                test_case_id = tc_data.get("id", f"TC-{i+1:03d}")
                if not test_case_id or test_case_id.strip() == "":
                    test_case_id = f"TC-{i+1:03d}"
                
                test_case_title = tc_data.get("title", f"Test Case {i+1}")
                if not test_case_title or test_case_title.strip() == "":
                    test_case_title = f"Test Case {i+1}"
                
                # Convert steps to TestStep objects
                steps = []
                step_data_list = tc_data.get("steps", [])
                
                # If no steps provided, create a default step
                if not step_data_list:
                    step_data_list = [{{
                        "step_number": 1,
                        "action": "Execute test case",
                        "expected_result": "Test should pass"
                    }}]
                
                for step_data in step_data_list:
                    step = TestStep(
                        step_number=step_data.get("step_number", 1),
                        action=step_data.get("action", "Perform test action"),
                        expected_outcome=step_data.get("expected_result", step_data.get("expected_outcome", "Expected result")),
                        data=step_data.get("test_data", step_data.get("data", {}))
                    )
                    steps.append(step)
                
                # Normalize test_type values
                test_type_raw = tc_data.get("type", "positive").lower()
                test_type_mapping = {{
                    "edge": "edge-case",
                    "edge_case": "edge-case",
                    "boundary": "boundary",
                    "positive": "positive",
                    "negative": "negative",
                    "integration": "integration",
                    "smoke": "smoke"
                }}
                test_type = test_type_mapping.get(test_type_raw, "positive")
                
                # Normalize priority values
                priority_raw = tc_data.get("priority", "medium").lower()
                priority_mapping = {{
                    "low": "low",
                    "medium": "medium", 
                    "high": "high",
                    "critical": "critical"
                }}
                priority = priority_mapping.get(priority_raw, "medium")
                
                # Create TestCase object with validated data
                test_case = TestCase(
                    id=test_case_id,
                    title=test_case_title,
                    description=tc_data.get("description", f"Description for {test_case_title}"),
                    test_type=test_type,
                    priority=priority,
                    preconditions=tc_data.get("preconditions", []),
                    steps=steps,
                    expected_results=[tc_data.get("expected_result", "Test should complete successfully")],
                    tags=tc_data.get("tags", ["generated"]),
                    estimated_duration=tc_data.get("estimated_duration", 5)
                )
                test_cases.append(test_case)
            
            self.logger.info(f"Generated {len(test_cases)} test cases")
            
            return test_cases
            
        except Exception as e:
            self.logger.error(f"Error generating test cases: {str(e)}")
            raise AgentError(f"Failed to generate test cases: {str(e)}") from e
    
    @retry_on_failure(max_retries=1, agent_name="TestCaseGenerator")
    async def generate_positive_test_cases(self, requirements_text: str) -> List[TestCase]:
        """Generate positive test cases for happy path scenarios.
        
        Args:
            requirements_text: Raw requirements text
            
        Returns:
            List of positive TestCase objects
        """
        log_agent_operation(self.name, "generate_positive_test_cases", "Generating positive test cases")
        
        prompt = f"""
        Please generate positive test cases (happy path scenarios) for the following requirements.
        Focus on valid inputs, successful workflows, and expected user behaviors.
        
        REQUIREMENTS:
        {requirements_text}
        
        Generate test cases in the same JSON format as before, but focus only on positive scenarios
        where everything works as expected. Include realistic test data and comprehensive steps.
        
        Ensure your response is valid JSON that can be parsed programmatically.
        """
        
        return await self._generate_test_cases_by_type(prompt, "Positive")
    
    @retry_on_failure(max_retries=1, agent_name="TestCaseGenerator")
    async def generate_negative_test_cases(self, requirements_text: str) -> List[TestCase]:
        """Generate negative test cases for error conditions.
        
        Args:
            requirements_text: Raw requirements text
            
        Returns:
            List of negative TestCase objects
        """
        log_agent_operation(self.name, "generate_negative_test_cases", "Generating negative test cases")
        
        prompt = f"""
        Please generate negative test cases for the following requirements.
        Focus on invalid inputs, error conditions, unauthorized access, and failure scenarios.
        
        REQUIREMENTS:
        {requirements_text}
        
        Generate test cases in the same JSON format as before, but focus only on negative scenarios
        including:
        1. Invalid input data (empty, null, wrong format, too long/short)
        2. Unauthorized access attempts
        3. System errors and failure conditions
        4. Network issues and timeouts
        5. Boundary violations
        
        Ensure your response is valid JSON that can be parsed programmatically.
        """
        
        return await self._generate_test_cases_by_type(prompt, "Negative")
    
    @retry_on_failure(max_retries=1, agent_name="TestCaseGenerator")
    async def generate_edge_test_cases(self, requirements_text: str) -> List[TestCase]:
        """Generate edge test cases for boundary conditions.
        
        Args:
            requirements_text: Raw requirements text
            
        Returns:
            List of edge TestCase objects
        """
        log_agent_operation(self.name, "generate_edge_test_cases", "Generating edge test cases")
        
        prompt = f"""
        Please generate edge test cases for the following requirements.
        Focus on boundary conditions, unusual scenarios, and corner cases.
        
        REQUIREMENTS:
        {requirements_text}
        
        Generate test cases in the same JSON format as before, but focus only on edge scenarios
        including:
        1. Boundary values (minimum/maximum limits)
        2. Unusual but valid input combinations
        3. Concurrent user scenarios
        4. Large data sets or high volume scenarios
        5. Rare but possible user workflows
        6. System resource limitations
        
        Ensure your response is valid JSON that can be parsed programmatically.
        """
        
        return await self._generate_test_cases_by_type(prompt, "edge-case")
    
    async def _generate_test_cases_by_type(self, prompt: str, test_type: str) -> List[TestCase]:
        """Helper method to generate test cases by type.
        
        Args:
            prompt: The prompt to send to the LLM
            test_type: The type of test cases being generated
            
        Returns:
            List of TestCase objects
        """
        try:
            response = await self.process_message(prompt)
            
            # Extract JSON array from response
            json_match = re.search(r'\[\s*\{.*\}\s*\]', response, re.DOTALL)
            if not json_match:
                raise AgentError(f"Failed to extract JSON array from response: {response[:100]}...")
            
            json_str = json_match.group(0)
            test_cases_data = json.loads(json_str)
            
            # Convert to TestCase objects
            test_cases = []
            for tc_data in test_cases_data:
                # Convert steps to TestStep objects
                steps = []
                for step_data in tc_data.get("steps", []):
                    step = TestStep(
                        step_number=step_data.get("step_number", 1),
                        action=step_data.get("action", ""),
                        expected_outcome=step_data.get("expected_result", ""),
                        data=step_data.get("test_data", {})
                    )
                    steps.append(step)
                
                # Create TestCase object
                test_case = TestCase(
                    id=tc_data.get("id", ""),
                    title=tc_data.get("title", ""),
                    description=tc_data.get("description", ""),
                    test_type=test_type.lower(),  # Override with the specified type
                    priority=tc_data.get("priority", "medium").lower(),
                    preconditions=tc_data.get("preconditions", []),
                    steps=steps,
                    expected_results=[tc_data.get("expected_result", "")],
                    tags=tc_data.get("tags", []),
                    estimated_duration=tc_data.get("estimated_duration", 5)
                )
                test_cases.append(test_case)
            
            self.logger.info(f"Generated {len(test_cases)} {test_type.lower()} test cases")
            
            return test_cases
            
        except Exception as e:
            self.logger.error(f"Error generating {test_type.lower()} test cases: {str(e)}")
            raise AgentError(f"Failed to generate {test_type.lower()} test cases: {str(e)}") from e
    
    @retry_on_failure(max_retries=1, agent_name="TestCaseGenerator")
    async def prioritize_test_cases(self, test_cases: List[TestCase]) -> List[TestCase]:
        """Prioritize test cases based on risk and business impact.
        
        Args:
            test_cases: List of test cases to prioritize
            
        Returns:
            List of test cases sorted by priority
        """
        log_agent_operation(self.name, "prioritize_test_cases", f"Prioritizing {len(test_cases)} test cases")
        
        # Convert test cases to JSON for analysis
        test_cases_json = []
        for tc in test_cases:
            tc_dict = {
                "id": tc.id,
                "title": tc.title,
                "description": tc.description,
                "test_type": tc.test_type,
                "priority": tc.priority,
                "tags": tc.tags
            }
            test_cases_json.append(tc_dict)
        
        prompt = f"""
        Please analyze and prioritize the following test cases based on:
        1. Business criticality and user impact
        2. Risk of defects and failure consequences
        3. Frequency of use and user workflows
        4. Dependencies and blocking potential
        5. Complexity and effort required
        
        TEST CASES:
        {json.dumps(test_cases_json, indent=2)}
        
        Return the test case IDs in priority order (highest to lowest) as a JSON array:
        ["TC-001", "TC-005", "TC-003", "TC-002", "TC-004"]
        
        Also update the priority field for each test case if needed (High, Medium, Low).
        
        Provide your response in JSON format:
        {{
          "prioritized_order": ["TC-001", "TC-005", "TC-003"],
          "priority_updates": {{
            "TC-001": "High",
            "TC-005": "High",
            "TC-003": "Medium"
          }},
          "reasoning": "Brief explanation of prioritization logic"
        }}
        
        Ensure your response is valid JSON that can be parsed programmatically.
        """
        
        try:
            response = await self.process_message(prompt)
            
            # Extract JSON from response
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if not json_match:
                raise AgentError(f"Failed to extract JSON from response: {response[:100]}...")
            
            json_str = json_match.group(0)
            priority_data = json.loads(json_str)
            
            # Update priorities if provided
            priority_updates = priority_data.get("priority_updates", {})
            for tc in test_cases:
                if tc.id in priority_updates:
                    tc.priority = priority_updates[tc.id]
            
            # Sort test cases by the prioritized order
            prioritized_order = priority_data.get("prioritized_order", [])
            if prioritized_order:
                # Create a mapping for sorting
                order_map = {tc_id: idx for idx, tc_id in enumerate(prioritized_order)}
                
                # Sort test cases based on the prioritized order
                test_cases.sort(key=lambda tc: order_map.get(tc.id, len(prioritized_order)))
            
            self.logger.info(f"Prioritized {len(test_cases)} test cases")
            
            return test_cases
            
        except Exception as e:
            self.logger.error(f"Error prioritizing test cases: {str(e)}")
            # Return original list if prioritization fails
            return test_cases
    
    @retry_on_failure(max_retries=1, agent_name="TestCaseGenerator")
    async def refine_test_cases(
        self, 
        test_cases: List[TestCase], 
        requirements_text: str, 
        feedback: str
    ) -> List[TestCase]:
        """Refine test cases based on reviewer feedback.
        
        Args:
            test_cases: Existing test cases to refine
            requirements_text: Original requirements text
            feedback: Feedback from the reviewer for improvements
            
        Returns:
            List of refined test cases
        """
        if not test_cases:
            raise AgentError("No test cases provided for refinement")
        
        if not feedback or not isinstance(feedback, str) or len(feedback.strip()) == 0:
            raise AgentError("Feedback must be provided for test case refinement")
        
        log_agent_operation(self.name, "refine_test_cases", f"Refining {len(test_cases)} test cases based on feedback")
        
        # Convert test cases to JSON for the LLM
        test_cases_json = []
        for tc in test_cases:
            tc_dict = {
                "id": tc.id,
                "title": tc.title,
                "description": tc.description,
                "test_type": tc.test_type,
                "priority": tc.priority,
                "preconditions": tc.preconditions,
                "steps": [
                    {
                        "step_number": step.step_number,
                        "action": step.action,
                        "expected_outcome": step.expected_outcome,
                        "data": step.data
                    } for step in tc.steps
                ],
                "expected_results": tc.expected_results,
                "tags": tc.tags
            }
            test_cases_json.append(tc_dict)
        
        prompt = f"""
        Please refine the following test cases based on the provided feedback and requirements.
        Focus on addressing the specific issues mentioned in the feedback while maintaining
        the existing test case structure and IDs where possible.
        
        REQUIREMENTS:
        {requirements_text}
        
        CURRENT TEST CASES:
        {json.dumps(test_cases_json, indent=2)}
        
        REVIEWER FEEDBACK:
        {feedback}
        
        Please provide refined test cases that address the feedback. You may:
        1. Modify existing test cases to improve quality
        2. Add new test cases to fill identified gaps
        3. Remove redundant test cases if identified
        4. Enhance test steps for better clarity and completeness
        
        Provide your response in the same JSON format as the generate_test_cases method.
        Ensure each test case has a unique ID, clear title, detailed steps, and appropriate priority.
        """
        
        try:
            response = await self.process_message(prompt)
            
            # Extract JSON from response
            json_match = re.search(r'\[\\s*\{.*\}\s*\]', response, re.DOTALL)
            if not json_match:
                raise AgentError(f"Failed to extract JSON from response: {response[:100]}...")
            
            json_str = json_match.group(0)
            test_cases_data = json.loads(json_str)
            
            # Convert to TestCase objects
            refined_test_cases = []
            for tc_data in test_cases_data:
                # Create TestStep objects
                steps = []
                for step_data in tc_data.get("steps", []):
                    step = TestStep(
                        step_number=step_data.get("step_number", 1),
                        action=step_data.get("action", ""),
                        expected_outcome=step_data.get("expected_outcome", ""),
                        data=step_data.get("data", {}),
                        notes=step_data.get("notes")
                    )
                    steps.append(step)
                
                # Create TestCase object
                test_case = TestCase(
                    id=tc_data.get("id", f"TC-{len(refined_test_cases) + 1:03d}"),
                    title=tc_data.get("title", ""),
                    description=tc_data.get("description", ""),
                    test_type=tc_data.get("test_type", "positive"),
                    priority=tc_data.get("priority", "medium"),
                    preconditions=tc_data.get("preconditions", []),
                    steps=steps,
                    expected_results=tc_data.get("expected_results", []),
                    tags=tc_data.get("tags", []),
                    estimated_duration=tc_data.get("estimated_duration"),
                    automation_notes=tc_data.get("automation_notes")
                )
                refined_test_cases.append(test_case)
            
            self.logger.info(f"Successfully refined {len(refined_test_cases)} test cases")
            
            return refined_test_cases
            
        except Exception as e:
            self.logger.error(f"Error refining test cases: {str(e)}")
            raise AgentError(f"Failed to refine test cases: {str(e)}") from e
    
    @retry_on_failure(max_retries=1, agent_name="TestCaseGenerator")
    async def enhance_test_cases(self, test_cases: List[TestCase], requirements_text: str) -> List[TestCase]:
        """Enhance existing test cases with additional details and improvements.
        
        Args:
            test_cases: List of test cases to enhance
            requirements_text: Original requirements for context
            
        Returns:
            List of enhanced TestCase objects
        """
        log_agent_operation(self.name, "enhance_test_cases", f"Enhancing {len(test_cases)} test cases")
        
        # Convert test cases to JSON for analysis
        test_cases_json = []
        for tc in test_cases:
            tc_dict = {
                "id": tc.id,
                "title": tc.title,
                "description": tc.description,
                "test_type": tc.test_type,
                "priority": tc.priority,
                "preconditions": tc.preconditions,
                "steps": [
                    {
                        "step_number": step.step_number,
                        "action": step.action,
                        "expected_outcome": step.expected_outcome,
                        "data": step.data
                    } for step in tc.steps
                ],
                "expected_results": tc.expected_results,
                "tags": tc.tags,
                "estimated_duration": tc.estimated_duration
            }
            test_cases_json.append(tc_dict)
        
        test_cases_json_str = json.dumps(test_cases_json, indent=2)
        prompt = f"""Please enhance the following test cases by adding more detail, improving clarity,
and ensuring comprehensive coverage. Consider the original requirements for context.

ORIGINAL REQUIREMENTS:
{requirements_text}

CURRENT TEST CASES:
{test_cases_json_str}

For each test case, enhance:
1. Add more specific test data where needed
2. Improve step descriptions for clarity
3. Add missing preconditions or setup steps
4. Enhance expected results with specific criteria
5. Add relevant tags for better organization
6. Adjust estimated duration if needed
7. Add cleanup steps if necessary

Return the enhanced test cases in the same JSON format as the input.
Ensure your response is valid JSON that can be parsed programmatically."""
        
        try:
            response = await self.process_message(prompt)
            
            # Extract JSON array from response
            json_match = re.search(r'\[\s*\{.*\}\s*\]', response, re.DOTALL)
            if not json_match:
                raise AgentError(f"Failed to extract JSON array from response: {response[:100]}...")
            
            json_str = json_match.group(0)
            enhanced_data = json.loads(json_str)
            
            # Convert back to TestCase objects
            enhanced_test_cases = []
            for tc_data in enhanced_data:
                # Convert steps to TestStep objects
                steps = []
                for step_data in tc_data.get("steps", []):
                    step = TestStep(
                        step_number=step_data.get("step_number", 1),
                        action=step_data.get("action", ""),
                        expected_outcome=step_data.get("expected_result", ""),
                        data=step_data.get("test_data", {})
                    )
                    steps.append(step)
                
                # Create enhanced TestCase object
                test_case = TestCase(
                    id=tc_data.get("id", ""),
                    title=tc_data.get("title", ""),
                    description=tc_data.get("description", ""),
                    test_type=tc_data.get("type", "positive").lower(),
                    priority=tc_data.get("priority", "medium").lower(),
                    preconditions=tc_data.get("preconditions", []),
                    steps=steps,
                    expected_results=tc_data.get("expected_result", ""),
                    tags=tc_data.get("tags", []),
                    estimated_duration=tc_data.get("estimated_duration", 5)
                )
                enhanced_test_cases.append(test_case)
            
            self.logger.info(f"Enhanced {len(enhanced_test_cases)} test cases")
            
            return enhanced_test_cases
            
        except Exception as e:
            self.logger.error(f"Error enhancing test cases: {str(e)}")
            # Return original test cases if enhancement fails
            return test_cases
    
    async def process_response(self, response: str, context: Optional[Dict[str, Any]] = None) -> str:
        """Process the raw LLM response.
        
        Args:
            response: Raw response from the LLM
            context: Optional context information
            
        Returns:
            Processed response
        """
        # For the test case generator, we just return the raw response
        # as the specific methods handle the JSON extraction
        return response
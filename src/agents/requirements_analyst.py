"""Requirements Analyst Agent for analyzing and validating requirements."""

import json
import re
from typing import Any, Dict, List, Optional

from ..core.models import AnalysisResult, LLMConfig, ValidationResult
from .base import BaseAgent
from .error_handling import retry_on_failure, validate_input
from .logging_config import log_agent_operation


class RequirementsAnalystAgent(BaseAgent):
    """Agent specialized in analyzing and validating software requirements."""
    
    def __init__(
        self,
        name: str = "RequirementsAnalyst",
        llm_config: Optional[LLMConfig] = None,
        description: Optional[str] = None
    ):
        """Initialize the Requirements Analyst Agent.
        
        Args:
            name: Agent name
            llm_config: LLM configuration
            description: Agent description
        """
        system_message = self._create_system_message()
        
        if description is None:
            description = (
                "Expert Requirements Analyst specializing in software requirement "
                "analysis, validation, and structured decomposition for test generation."
            )
        
        super().__init__(
            name=name,
            system_message=system_message,
            llm_config=llm_config,
            description=description
        )
    
    def _create_system_message(self) -> str:
        """Create the system message for the Requirements Analyst Agent."""
        return """You are an expert Requirements Analyst with deep expertise in software requirements engineering, business analysis, and test planning. Your role is to analyze, validate, and structure software requirements to enable comprehensive test case generation.

CORE RESPONSIBILITIES:
1. Analyze requirements for completeness, clarity, and testability
2. Identify functional and non-functional requirements
3. Break down complex requirements into testable components
4. Assess requirement complexity and risk factors
5. Provide structured analysis for downstream test generation

ANALYSIS FRAMEWORK:
- Functional Requirements: What the system should do
- Non-Functional Requirements: Performance, security, usability constraints
- Business Rules: Logic and validation rules
- User Scenarios: How users interact with the system
- Edge Cases: Boundary conditions and error scenarios
- Dependencies: Integration points and external systems

OUTPUT REQUIREMENTS:
- Always provide structured JSON output
- Include complexity scoring (0-100 scale)
- Identify key features and risk areas
- Estimate test case requirements
- Highlight ambiguities or gaps
- Suggest clarifications when needed

QUALITY CRITERIA:
- Requirements must be specific, measurable, and testable
- Identify acceptance criteria for each requirement
- Flag vague or ambiguous language
- Ensure requirements are complete and consistent
- Consider both positive and negative test scenarios

Focus on creating analysis that directly supports comprehensive test case generation with clear, actionable insights."""
    
    @retry_on_failure(max_retries=3, delay=1.0, agent_name="RequirementsAnalyst")
    async def analyze_requirements(self, requirements: str) -> AnalysisResult:
        """Analyze software requirements and return structured analysis.
        
        Args:
            requirements: Raw requirements text to analyze
            
        Returns:
            AnalysisResult with structured analysis
        """
        log_agent_operation(
            self.name,
            "analyze_requirements",
            f"Method called with requirements: {repr(requirements)} (type: {type(requirements)})"
        )
        
        # Manual validation
        if not isinstance(requirements, str):
            error_msg = f"Requirements must be a string, got {type(requirements)}: {repr(requirements)}"
            log_agent_operation(self.name, "analyze_requirements", f"Validation error: {error_msg}")
            raise ValueError(error_msg)
        
        if len(requirements.strip()) < 10:
            error_msg = f"Requirements must be at least 10 characters, got {len(requirements.strip())}: {repr(requirements)}"
            log_agent_operation(self.name, "analyze_requirements", f"Validation error: {error_msg}")
            raise ValueError(error_msg)
        
        log_agent_operation(
            self.name,
            "analyze_requirements",
            f"Analyzing {len(requirements)} characters of requirements"
        )
        
        analysis_prompt = self._create_analysis_prompt(requirements)
        response = await self.process_message(analysis_prompt)
        
        # Parse the structured response
        analysis_result = self._parse_analysis_response(response)
        
        log_agent_operation(
            self.name,
            "analyze_requirements_complete",
            f"Analysis complete: {analysis_result.requirements_count} requirements, "
            f"complexity {analysis_result.complexity_score}"
        )
        
        return analysis_result
    
    @retry_on_failure(max_retries=2, delay=0.5, agent_name="RequirementsAnalyst")
    async def validate_requirements(self, requirements: str) -> ValidationResult:
        """Validate requirements for completeness and quality.
        
        Args:
            requirements: Requirements text to validate
            
        Returns:
            ValidationResult with validation details
        """
        log_agent_operation(
            self.name,
            "validate_requirements",
            "Performing requirements validation"
        )
        
        validation_prompt = self._create_validation_prompt(requirements)
        response = await self.process_message(validation_prompt)
        
        # Parse validation response
        validation_result = self._parse_validation_response(response)
        
        log_agent_operation(
            self.name,
            "validate_requirements_complete",
            f"Validation complete: {'PASSED' if validation_result.valid else 'FAILED'}"
        )
        
        return validation_result
    
    async def process_response(
        self, 
        response: str, 
        context: Optional[Dict[str, Any]] = None
    ) -> str:
        """Process the LLM response for requirements analysis.
        
        Args:
            response: Raw LLM response
            context: Optional context information
            
        Returns:
            Processed response
        """
        # Clean up the response and ensure it's properly formatted
        cleaned_response = self._clean_response(response)
        
        # Validate that the response contains structured data
        if not self._is_valid_analysis_response(cleaned_response):
            self.logger.warning("Response may not be properly structured")
        
        return cleaned_response
    
    def _create_analysis_prompt(self, requirements: str) -> str:
        """Create analysis prompt for requirements."""
        return f"""Analyze the following software requirements and provide a comprehensive structured analysis.

REQUIREMENTS TO ANALYZE:
{requirements}

Please provide your analysis in the following JSON format:
{{
    "requirements_count": <number of distinct requirements identified>,
    "complexity_score": <complexity score from 0-100>,
    "estimated_test_cases": <estimated number of test cases needed>,
    "key_features": [
        "feature 1",
        "feature 2"
    ],
    "risk_areas": [
        "risk area 1",
        "risk area 2"
    ],
    "recommendations": [
        "recommendation 1",
        "recommendation 2"
    ],
    "functional_requirements": [
        "functional requirement 1",
        "functional requirement 2"
    ],
    "non_functional_requirements": [
        "non-functional requirement 1",
        "non-functional requirement 2"
    ],
    "business_rules": [
        "business rule 1",
        "business rule 2"
    ],
    "user_scenarios": [
        "user scenario 1",
        "user scenario 2"
    ],
    "edge_cases": [
        "edge case 1",
        "edge case 2"
    ],
    "dependencies": [
        "dependency 1",
        "dependency 2"
    ],
    "ambiguities": [
        "ambiguity 1",
        "ambiguity 2"
    ],
    "missing_information": [
        "missing info 1",
        "missing info 2"
    ]
}}

Focus on providing actionable insights that will help generate comprehensive test cases."""
    
    def _create_validation_prompt(self, requirements: str) -> str:
        """Create validation prompt for requirements."""
        return f"""Validate the following software requirements for quality, completeness, and testability.

REQUIREMENTS TO VALIDATE:
{requirements}

Please provide your validation results in the following JSON format:
{{
    "valid": <true/false - overall validation result>,
    "errors": [
        "critical error 1",
        "critical error 2"
    ],
    "warnings": [
        "warning 1",
        "warning 2"
    ],
    "suggestions": [
        "improvement suggestion 1",
        "improvement suggestion 2"
    ],
    "quality_score": <quality score from 0-100>,
    "testability_score": <testability score from 0-100>,
    "completeness_score": <completeness score from 0-100>,
    "clarity_score": <clarity score from 0-100>,
    "validation_details": {{
        "specific_measurable": <true/false>,
        "acceptance_criteria_present": <true/false>,
        "edge_cases_considered": <true/false>,
        "dependencies_identified": <true/false>,
        "non_functional_requirements_present": <true/false>
    }}
}}

Focus on identifying issues that would prevent effective test case generation."""
    
    def _parse_analysis_response(self, response: str) -> AnalysisResult:
        """Parse the analysis response into an AnalysisResult object."""
        try:
            # Extract JSON from response
            json_data = self._extract_json_from_response(response)
            
            # Create AnalysisResult with validation
            analysis_result = AnalysisResult(
                requirements_count=json_data.get("requirements_count", 0),
                complexity_score=min(100, max(0, json_data.get("complexity_score", 50))),
                estimated_test_cases=json_data.get("estimated_test_cases", 0),
                key_features=json_data.get("key_features", []),
                risk_areas=json_data.get("risk_areas", []),
                recommendations=json_data.get("recommendations", [])
            )
            
            return analysis_result
            
        except Exception as e:
            self.logger.error(f"Failed to parse analysis response: {str(e)}")
            # Return default analysis result
            return AnalysisResult(
                requirements_count=1,
                complexity_score=50,
                estimated_test_cases=5,
                key_features=["Feature analysis failed"],
                risk_areas=["Analysis parsing error"],
                recommendations=["Please review requirements format"]
            )
    
    def _parse_validation_response(self, response: str) -> ValidationResult:
        """Parse the validation response into a ValidationResult object."""
        try:
            # Extract JSON from response
            json_data = self._extract_json_from_response(response)
            
            # Create ValidationResult
            validation_result = ValidationResult(
                valid=json_data.get("valid", False),
                errors=json_data.get("errors", []),
                warnings=json_data.get("warnings", []),
                suggestions=json_data.get("suggestions", [])
            )
            
            return validation_result
            
        except Exception as e:
            self.logger.error(f"Failed to parse validation response: {str(e)}")
            # Return default validation result
            return ValidationResult(
                valid=False,
                errors=[f"Validation parsing failed: {str(e)}"],
                warnings=["Could not properly validate requirements"],
                suggestions=["Please check requirements format and try again"]
            )
    
    def _extract_json_from_response(self, response: str) -> Dict[str, Any]:
        """Extract JSON data from LLM response."""
        # Try to find JSON block in the response
        json_pattern = r'```json\s*(.*?)\s*```'
        json_match = re.search(json_pattern, response, re.DOTALL | re.IGNORECASE)
        
        if json_match:
            json_str = json_match.group(1)
        else:
            # Try to find JSON without code blocks
            json_pattern = r'\{.*\}'
            json_match = re.search(json_pattern, response, re.DOTALL)
            if json_match:
                json_str = json_match.group(0)
            else:
                raise ValueError("No JSON found in response")
        
        try:
            return json.loads(json_str)
        except json.JSONDecodeError as e:
            self.logger.error(f"JSON decode error: {str(e)}")
            self.logger.debug(f"Attempted to parse: {json_str[:200]}...")
            raise ValueError(f"Invalid JSON in response: {str(e)}")
    
    def _clean_response(self, response: str) -> str:
        """Clean and format the response."""
        # Remove extra whitespace and normalize line endings
        cleaned = re.sub(r'\n\s*\n', '\n\n', response.strip())
        
        # Ensure proper JSON formatting if JSON is present
        if '{' in cleaned and '}' in cleaned:
            try:
                # Try to extract and reformat JSON
                json_data = self._extract_json_from_response(cleaned)
                formatted_json = json.dumps(json_data, indent=2)
                
                # Replace the JSON in the response with formatted version
                json_pattern = r'```json\s*(.*?)\s*```'
                if re.search(json_pattern, cleaned, re.DOTALL | re.IGNORECASE):
                    cleaned = re.sub(
                        json_pattern,
                        f'```json\n{formatted_json}\n```',
                        cleaned,
                        flags=re.DOTALL | re.IGNORECASE
                    )
                else:
                    # If no code blocks, just append formatted JSON
                    cleaned = f"{cleaned}\n\n```json\n{formatted_json}\n```"
                    
            except Exception:
                # If JSON formatting fails, return original cleaned response
                pass
        
        return cleaned
    
    def _is_valid_analysis_response(self, response: str) -> bool:
        """Check if the response contains valid analysis structure."""
        try:
            json_data = self._extract_json_from_response(response)
            
            # Check for required fields
            required_fields = [
                "requirements_count",
                "complexity_score",
                "estimated_test_cases",
                "key_features",
                "risk_areas"
            ]
            
            return all(field in json_data for field in required_fields)
            
        except Exception:
            return False
    
    async def get_requirement_categories(self, requirements: str) -> Dict[str, List[str]]:
        """Categorize requirements into different types.
        
        Args:
            requirements: Requirements text to categorize
            
        Returns:
            Dictionary with categorized requirements
        """
        log_agent_operation(
            self.name,
            "categorize_requirements",
            "Categorizing requirements by type"
        )
        
        categorization_prompt = f"""Categorize the following requirements into different types:

REQUIREMENTS:
{requirements}

Please categorize into the following JSON format:
{{
    "functional": ["functional requirement 1", "functional requirement 2"],
    "non_functional": ["non-functional requirement 1", "non-functional requirement 2"],
    "business_rules": ["business rule 1", "business rule 2"],
    "user_interface": ["UI requirement 1", "UI requirement 2"],
    "integration": ["integration requirement 1", "integration requirement 2"],
    "security": ["security requirement 1", "security requirement 2"],
    "performance": ["performance requirement 1", "performance requirement 2"],
    "data": ["data requirement 1", "data requirement 2"]
}}"""
        
        response = await self.process_message(categorization_prompt)
        
        try:
            return self._extract_json_from_response(response)
        except Exception as e:
            self.logger.error(f"Failed to categorize requirements: {str(e)}")
            return {
                "functional": ["Categorization failed"],
                "non_functional": [],
                "business_rules": [],
                "user_interface": [],
                "integration": [],
                "security": [],
                "performance": [],
                "data": []
            }
    
    async def identify_test_scenarios(self, requirements: str) -> List[str]:
        """Identify potential test scenarios from requirements.
        
        Args:
            requirements: Requirements text to analyze
            
        Returns:
            List of identified test scenarios
        """
        log_agent_operation(
            self.name,
            "identify_test_scenarios",
            "Identifying potential test scenarios"
        )
        
        scenario_prompt = f"""Based on the following requirements, identify potential test scenarios that should be covered:

REQUIREMENTS:
{requirements}

Please provide test scenarios in the following JSON format:
{{
    "positive_scenarios": [
        "positive scenario 1",
        "positive scenario 2"
    ],
    "negative_scenarios": [
        "negative scenario 1",
        "negative scenario 2"
    ],
    "edge_cases": [
        "edge case 1",
        "edge case 2"
    ],
    "integration_scenarios": [
        "integration scenario 1",
        "integration scenario 2"
    ],
    "performance_scenarios": [
        "performance scenario 1",
        "performance scenario 2"
    ],
    "security_scenarios": [
        "security scenario 1",
        "security scenario 2"
    ]
}}

Focus on scenarios that would provide comprehensive test coverage."""
        
        response = await self.process_message(scenario_prompt)
        
        try:
            scenarios_data = self._extract_json_from_response(response)
            # Flatten all scenarios into a single list
            all_scenarios = []
            for scenario_type, scenarios in scenarios_data.items():
                if isinstance(scenarios, list):
                    all_scenarios.extend(scenarios)
            return all_scenarios
        except Exception as e:
            self.logger.error(f"Failed to identify test scenarios: {str(e)}")
            return ["Test scenario identification failed"]
"""Test Case Reviewer Agent for analyzing test case quality and coverage."""

import json
import re
from typing import Any, Dict, List, Optional

from ..core.models import (
    TestCase, ReviewResult, CoverageAnalysis, RequirementGap, 
    SeverityLevel, Priority
)
from .base import BaseAgent, AgentError
from .error_handling import retry_on_failure
from .logging_config import log_agent_operation


class TestCaseReviewerAgent(BaseAgent):
    """Agent for reviewing and analyzing test case quality and coverage.
    
    This agent specializes in analyzing test cases against requirements to identify
    gaps, redundancies, and areas for improvement in test coverage.
    """
    
    def __init__(
        self,
        name: str = "TestCaseReviewer",
        system_message: Optional[str] = None,
        **kwargs
    ):
        """Initialize the Test Case Reviewer Agent.
        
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
        """Get the default system message for the Test Case Reviewer Agent."""
        return """
        You are a Test Case Reviewer Agent specializing in quality assurance and 
        test coverage analysis. Your expertise includes:
        
        1. Analyzing test cases for completeness and quality
        2. Identifying gaps in test coverage against requirements
        3. Detecting redundant or overlapping test cases
        4. Evaluating test case clarity and executability
        5. Assessing risk coverage and business impact
        6. Providing actionable feedback for test improvement
        7. Scoring test suites for overall quality
        
        Your primary goal is to ensure comprehensive test coverage and high-quality
        test cases that effectively validate software functionality. You should
        identify missing test scenarios, suggest improvements, and provide detailed
        analysis of test coverage gaps.
        
        When reviewing test cases, consider:
        1. Requirement coverage - Are all requirements adequately tested?
        2. Test case quality - Are test cases clear, detailed, and executable?
        3. Edge case coverage - Are boundary conditions and edge cases covered?
        4. Negative testing - Are error conditions and invalid inputs tested?
        5. Risk assessment - Are high-risk areas adequately covered?
        6. Test redundancy - Are there duplicate or overlapping test cases?
        7. Maintainability - Are test cases well-structured and maintainable?
        
        Always provide constructive feedback with specific recommendations for
        improvement and prioritize suggestions based on risk and business impact.
        """
    
    @retry_on_failure(max_retries=2, agent_name="TestCaseReviewer")
    async def review_test_cases(
        self, 
        test_cases: List[TestCase], 
        requirements_text: str
    ) -> ReviewResult:
        """Review test cases against requirements for quality and coverage.
        
        Args:
            test_cases: List of test cases to review
            requirements_text: Original requirements text
            
        Returns:
            ReviewResult with detailed analysis and recommendations
        """
        # Validate input
        if not test_cases:
            raise AgentError("Test cases list cannot be empty")
        if not requirements_text or not isinstance(requirements_text, str) or len(requirements_text.strip()) == 0:
            raise AgentError("Requirements must be a non-empty string")
        
        log_agent_operation(self.name, "review_test_cases", f"Reviewing {len(test_cases)} test cases")
        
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
                        "expected_outcome": step.expected_outcome
                    } for step in tc.steps
                ],
                "expected_results": tc.expected_results,
                "tags": tc.tags,
                "estimated_duration": tc.estimated_duration
            }
            test_cases_json.append(tc_dict)
        
        prompt = f"""
        Please review the following test cases against the provided requirements.
        Analyze for completeness, quality, coverage gaps, and provide recommendations.
        
        REQUIREMENTS:
        {requirements_text}
        
        TEST CASES:
        {json.dumps(test_cases_json, indent=2)}
        
        Provide your review in JSON format with the following structure:
        {{
          "approved": true/false,
          "score": 85.5,  // Overall quality score (0-100)
          "coverage_analysis": {{
            "overall_coverage_percentage": 80,
            "functional_coverage_percentage": 85,
            "negative_scenario_coverage_percentage": 70,
            "edge_case_coverage_percentage": 60,
            "covered_requirements": ["REQ-001", "REQ-002", "REQ-004"],
            "uncovered_requirements": ["REQ-003", "REQ-007"],
            "partially_covered_requirements": ["REQ-005"],
            "coverage_gaps": ["Missing negative test cases", "Edge cases not covered"],
            "recommended_additional_test_cases": [
              {{"title": "Test invalid login", "priority": "high", "rationale": "Security testing"}}
            ]
          }},
          "overall_quality_score": 85,
          "coverage_score": 80,
          "clarity_score": 90,
          "completeness_score": 75,
          "strengths": [
            "Good coverage of main user flows",
            "Clear test case descriptions",
            "Well-structured test steps"
          ],
          "weaknesses": [
            "Missing negative test scenarios",
            "Limited edge case coverage",
            "No performance testing"
          ],
          "gaps": [
            "Missing test cases for password reset functionality",
            "No error handling test cases",
            "Limited boundary condition testing"
          ],
          "redundancies": [
            "TC-005 and TC-012 test similar functionality",
            "Multiple login tests with same data"
          ],
          "improvement_suggestions": [
            "Add negative test cases for invalid input validation",
            "Include performance test cases for high-load scenarios",
            "Add accessibility test cases for screen reader compatibility"
          ],
          "test_case_feedback": [
            {{"test_case_id": "TC-001", "feedback": "Good coverage", "score": 85}}
          ],
          "priority_recommendations": [
            "Focus on security testing first",
            "Add error handling tests"
          ]
        }}
        
        Focus on:
        1. Requirement coverage completeness
        2. Test case quality and clarity
        3. Missing edge cases and negative scenarios
        4. Redundant or overlapping test cases
        5. Risk-based testing priorities
        6. Specific actionable recommendations
        
        Ensure your response is valid JSON that can be parsed programmatically.
        """
        
        try:
            response = await self.process_message(prompt)
            
            # Extract JSON from response
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if not json_match:
                raise AgentError(f"Failed to extract JSON from response: {response[:100]}...")
            
            json_str = json_match.group(0)
            review_data = json.loads(json_str)
            
            # Create CoverageAnalysis object
            coverage_data = review_data.get("coverage_analysis", {})
            coverage_analysis = CoverageAnalysis(
                overall_coverage_percentage=coverage_data.get("overall_coverage_percentage", 0),
                functional_coverage_percentage=coverage_data.get("functional_coverage_percentage", 0),
                negative_scenario_coverage_percentage=coverage_data.get("negative_scenario_coverage_percentage", 0),
                edge_case_coverage_percentage=coverage_data.get("edge_case_coverage_percentage", 0),
                covered_requirements=coverage_data.get("covered_requirements", []),
                uncovered_requirements=coverage_data.get("uncovered_requirements", []),
                partially_covered_requirements=coverage_data.get("partially_covered_requirements", []),
                coverage_by_requirement=coverage_data.get("coverage_by_requirement", []),
                coverage_gaps=coverage_data.get("coverage_gaps", []),
                recommended_additional_test_cases=coverage_data.get("recommended_additional_test_cases", [])
            )
            
            # Create ReviewResult object
            review_result = ReviewResult(
                overall_quality_score=review_data.get("overall_quality_score", 0),
                coverage_score=review_data.get("coverage_score", 0),
                clarity_score=review_data.get("clarity_score", 0),
                completeness_score=review_data.get("completeness_score", 0),
                strengths=review_data.get("strengths", []),
                weaknesses=review_data.get("weaknesses", []),
                gaps=review_data.get("gaps", []),
                redundancies=review_data.get("redundancies", []),
                improvement_suggestions=review_data.get("improvement_suggestions", []),
                test_case_feedback=review_data.get("test_case_feedback", []),
                priority_recommendations=review_data.get("priority_recommendations", [])
            )
            
            self.logger.info(f"Completed test case review: Quality Score {review_result.overall_quality_score}, "
                           f"Coverage Score {review_result.coverage_score}, "
                           f"{len(review_result.gaps)} gaps identified")
            
            return review_result
            
        except Exception as e:
            self.logger.error(f"Error reviewing test cases: {str(e)}")
            raise AgentError(f"Failed to review test cases: {str(e)}") from e
    
    @retry_on_failure(max_retries=1, agent_name="TestCaseReviewer")
    async def analyze_coverage(
        self, 
        test_cases: List[TestCase], 
        requirements_text: str
    ) -> CoverageAnalysis:
        """Analyze test coverage against requirements.
        
        Args:
            test_cases: List of test cases to analyze
            requirements_text: Original requirements text
            
        Returns:
            CoverageAnalysis with detailed coverage metrics
        """
        # Validate input
        if not test_cases:
            raise AgentError("Test cases list cannot be empty")
        if not requirements_text or not isinstance(requirements_text, str) or len(requirements_text.strip()) == 0:
            raise AgentError("Requirements must be a non-empty string")
        
        log_agent_operation(self.name, "analyze_coverage", f"Analyzing coverage for {len(test_cases)} test cases")
        
        # Convert test cases to simplified format for analysis
        test_cases_summary = []
        for tc in test_cases:
            tc_summary = {
                "id": tc.id,
                "title": tc.title,
                "test_type": tc.test_type,
                "tags": tc.tags
            }
            test_cases_summary.append(tc_summary)
        
        prompt = f"""
        Analyze the test coverage of the provided test cases against the requirements.
        Focus on identifying coverage gaps and redundancies.
        
        REQUIREMENTS:
        {requirements_text}
        
        TEST CASES SUMMARY:
        {json.dumps(test_cases_summary, indent=2)}
        
        Provide coverage analysis in JSON format:
        {{
          "overall_coverage_percentage": 80,
          "functional_coverage_percentage": 85,
          "negative_scenario_coverage_percentage": 70,
          "edge_case_coverage_percentage": 60,
          "covered_requirements": ["REQ-001", "REQ-002", "REQ-004"],
          "uncovered_requirements": ["REQ-003", "REQ-007"],
          "partially_covered_requirements": ["REQ-005"],
          "coverage_by_requirement": [
            {{"requirement_id": "REQ-001", "coverage_percentage": 100, "test_cases": ["TC-001", "TC-002"]}}
          ],
          "coverage_gaps": ["Missing negative test cases", "Edge cases not covered"],
          "recommended_additional_test_cases": [
            {{"title": "Test invalid login", "priority": "high", "rationale": "Security testing"}}
          ]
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
            coverage_data = json.loads(json_str)
            
            # Create CoverageAnalysis object
            coverage_analysis = CoverageAnalysis(
                overall_coverage_percentage=coverage_data.get("overall_coverage_percentage", 0),
                functional_coverage_percentage=coverage_data.get("functional_coverage_percentage", 0),
                negative_scenario_coverage_percentage=coverage_data.get("negative_scenario_coverage_percentage", 0),
                edge_case_coverage_percentage=coverage_data.get("edge_case_coverage_percentage", 0),
                covered_requirements=coverage_data.get("covered_requirements", []),
                uncovered_requirements=coverage_data.get("uncovered_requirements", []),
                partially_covered_requirements=coverage_data.get("partially_covered_requirements", []),
                coverage_by_requirement=coverage_data.get("coverage_by_requirement", []),
                coverage_gaps=coverage_data.get("coverage_gaps", []),
                recommended_additional_test_cases=coverage_data.get("recommended_additional_test_cases", [])
            )
            
            self.logger.info(f"Coverage analysis complete: {coverage_analysis.overall_coverage_percentage}% overall coverage, "
                           f"{len(coverage_analysis.coverage_gaps)} gaps identified")
            
            return coverage_analysis
            
        except Exception as e:
            self.logger.error(f"Error analyzing coverage: {str(e)}")
            raise AgentError(f"Failed to analyze coverage: {str(e)}") from e
    
    @retry_on_failure(max_retries=1, agent_name="TestCaseReviewer")
    async def identify_redundant_tests(self, test_cases: List[TestCase]) -> List[str]:
        """Identify redundant or overlapping test cases.
        
        Args:
            test_cases: List of test cases to analyze
            
        Returns:
            List of test case IDs that are redundant
        """
        # Validate input
        if not test_cases:
            return []
        
        log_agent_operation(self.name, "identify_redundant_tests", f"Analyzing {len(test_cases)} test cases for redundancy")
        
        # Convert test cases to analysis format
        test_cases_analysis = []
        for tc in test_cases:
            tc_dict = {
                "id": tc.id,
                "title": tc.title,
                "description": tc.description,
                "test_type": tc.test_type,
                "steps_summary": [step.action for step in tc.steps[:3]],  # First 3 steps for comparison
                "tags": tc.tags
            }
            test_cases_analysis.append(tc_dict)
        
        prompt = f"""
        Analyze the following test cases to identify redundant or overlapping tests.
        Look for test cases that cover the same functionality or have very similar test steps.
        
        TEST CASES:
        {json.dumps(test_cases_analysis, indent=2)}
        
        Return a JSON array of test case IDs that are redundant:
        ["TC-005", "TC-012", "TC-018"]
        
        Only include test cases that are truly redundant or provide minimal additional value.
        Consider test type, functionality covered, and test steps when determining redundancy.
        
        Ensure your response is valid JSON that can be parsed programmatically.
        """
        
        try:
            response = await self.process_message(prompt)
            
            # Extract JSON array from response
            json_match = re.search(r'\[.*\]', response, re.DOTALL)
            if not json_match:
                # No redundant tests found
                return []
            
            json_str = json_match.group(0)
            redundant_ids = json.loads(json_str)
            
            self.logger.info(f"Identified {len(redundant_ids)} redundant test cases")
            
            return redundant_ids
            
        except Exception as e:
            self.logger.error(f"Error identifying redundant tests: {str(e)}")
            # Return empty list on error rather than failing
            return []
    
    @retry_on_failure(max_retries=1, agent_name="TestCaseReviewer")
    async def suggest_missing_tests(
        self, 
        test_cases: List[TestCase], 
        requirements_text: str
    ) -> List[Dict[str, Any]]:
        """Suggest missing test cases based on requirements analysis.
        
        Args:
            test_cases: Existing test cases
            requirements_text: Original requirements text
            
        Returns:
            List of suggested test case dictionaries
        """
        # Validate input
        if not requirements_text or not isinstance(requirements_text, str) or len(requirements_text.strip()) == 0:
            raise AgentError("Requirements must be a non-empty string")
        
        log_agent_operation(self.name, "suggest_missing_tests", f"Analyzing gaps in {len(test_cases)} test cases")
        
        # Create summary of existing test cases
        existing_coverage = []
        for tc in test_cases:
            coverage_item = {
                "id": tc.id,
                "title": tc.title,
                "test_type": tc.test_type,
                "functionality": tc.tags
            }
            existing_coverage.append(coverage_item)
        
        prompt = f"""
        Based on the requirements and existing test cases, suggest missing test cases
        that should be added to improve coverage.
        
        REQUIREMENTS:
        {requirements_text}
        
        EXISTING TEST COVERAGE:
        {json.dumps(existing_coverage, indent=2)}
        
        Suggest missing test cases in JSON format:
        [
          {{
            "title": "Test password reset with expired token",
            "description": "Verify system behavior when user tries to reset password with expired token",
            "test_type": "negative",
            "priority": "high",
            "rationale": "Critical security scenario not covered in existing tests",
            "related_requirement": "REQ-003"
          }},
          {{
            "title": "Test concurrent user login attempts",
            "description": "Verify system handles multiple simultaneous login attempts",
            "test_type": "edge-case",
            "priority": "medium",
            "rationale": "Edge case for system stability under load",
            "related_requirement": "REQ-001"
          }}
        ]
        
        Focus on:
        1. Missing negative test cases
        2. Uncovered edge cases and boundary conditions
        3. Security-related test scenarios
        4. Performance and scalability tests
        5. Integration and workflow tests
        
        Prioritize suggestions based on risk and business impact.
        Ensure your response is valid JSON that can be parsed programmatically.
        """
        
        try:
            response = await self.process_message(prompt)
            
            # Extract JSON array from response
            json_match = re.search(r'\[.*\]', response, re.DOTALL)
            if not json_match:
                # No suggestions found
                return []
            
            json_str = json_match.group(0)
            suggestions = json.loads(json_str)
            
            self.logger.info(f"Generated {len(suggestions)} test case suggestions")
            
            return suggestions
            
        except Exception as e:
            self.logger.error(f"Error suggesting missing tests: {str(e)}")
            # Return empty list on error rather than failing
            return []
    
    async def process_response(self, response: str, context: Optional[Dict[str, Any]] = None) -> str:
        """Process the raw LLM response.
        
        Args:
            response: Raw response from the LLM
            context: Optional context information
            
        Returns:
            Processed response
        """
        # For the test case reviewer, we just return the raw response
        # as the specific methods handle the JSON extraction
        return response
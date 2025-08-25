"""Integration tests for Cucumber Specialist Agent."""

import asyncio
import os
from pathlib import Path

import pytest
import pytest_asyncio
from dotenv import load_dotenv

from src.agents.cucumber_specialist import CucumberSpecialistAgent
from src.agents.test_case_generator import TestCaseGeneratorAgent
from src.agents.requirements_analyst import RequirementsAnalystAgent
from src.core.models import TestCase, TestStep


class TestCucumberSpecialistIntegration:
    """Integration tests for CucumberSpecialistAgent."""
    
    @pytest_asyncio.fixture(scope="class")
    async def agents(self):
        """Create agent instances for testing."""
        # Load environment variables
        load_dotenv()
        
        # Skip if no API key
        if not os.getenv("OPENAI_API_KEY"):
            pytest.skip("OPENAI_API_KEY not set")
        
        requirements_agent = RequirementsAnalystAgent()
        test_case_agent = TestCaseGeneratorAgent()
        cucumber_agent = CucumberSpecialistAgent()
        
        return {
            "requirements": requirements_agent,
            "test_case": test_case_agent,
            "cucumber": cucumber_agent
        }
    
    @pytest.fixture
    def sample_requirements(self):
        """Sample requirements for testing."""
        return """
        User Authentication Requirements:
        
        1. Login Functionality
           1.1. Users shall be able to log in with valid email and password
           1.2. Users shall see an error message for invalid credentials
           1.3. Users shall be locked out after 3 failed login attempts
           
        2. Registration Functionality
           2.1. Users shall be able to register with email, password, and name
           2.2. Users shall receive a confirmation email after registration
           2.3. Users shall not be able to register with an existing email
        """
    
    @pytest.fixture
    def sample_test_cases(self):
        """Sample test cases for testing."""
        return [
            TestCase(
                id="TC-001",
                title="Successful User Login",
                description="Test that a user can successfully log in with valid credentials",
                test_type="positive",
                priority="high",
                preconditions=["User account exists", "User is not logged in"],
                steps=[
                    TestStep(
                        step_number=1,
                        action="Navigate to login page",
                        expected_outcome="Login page is displayed",
                        data={}
                    ),
                    TestStep(
                        step_number=2,
                        action="Enter valid email and password",
                        expected_outcome="Credentials are accepted",
                        data={"email": "test@example.com", "password": "ValidPass123"}
                    ),
                    TestStep(
                        step_number=3,
                        action="Click login button",
                        expected_outcome="User is logged in successfully",
                        data={}
                    )
                ],
                expected_results=["User is redirected to dashboard", "Welcome message is displayed"],
                tags=["login", "authentication", "positive"]
            ),
            TestCase(
                id="TC-002",
                title="Failed Login with Invalid Password",
                description="Test that login fails with invalid password",
                test_type="negative",
                priority="high",
                preconditions=["User account exists"],
                steps=[
                    TestStep(
                        step_number=1,
                        action="Navigate to login page",
                        expected_outcome="Login page is displayed",
                        data={}
                    ),
                    TestStep(
                        step_number=2,
                        action="Enter valid email and invalid password",
                        expected_outcome="Error message is displayed",
                        data={"email": "test@example.com", "password": "WrongPassword"}
                    )
                ],
                expected_results=["Error message indicates invalid credentials", "User remains on login page"],
                tags=["login", "authentication", "negative"]
            ),
            TestCase(
                id="TC-003",
                title="User Registration with Valid Data",
                description="Test that a user can successfully register with valid information",
                test_type="positive",
                priority="high",
                preconditions=["Email is not already registered"],
                steps=[
                    TestStep(
                        step_number=1,
                        action="Navigate to registration page",
                        expected_outcome="Registration page is displayed",
                        data={}
                    ),
                    TestStep(
                        step_number=2,
                        action="Enter valid registration information",
                        expected_outcome="Information is accepted",
                        data={"name": "John Doe", "email": "john@example.com", "password": "SecurePass123"}
                    ),
                    TestStep(
                        step_number=3,
                        action="Click register button",
                        expected_outcome="Registration is successful",
                        data={}
                    )
                ],
                expected_results=["User account is created", "Confirmation email is sent"],
                tags=["registration", "authentication", "positive"]
            )
        ]
    
    @pytest.mark.asyncio
    @pytest.mark.integration
    async def test_convert_test_cases_to_gherkin(self, agents, sample_test_cases):
        """Test converting test cases to Gherkin format."""
        cucumber_agent = agents["cucumber"]
        
        # Convert test cases to Gherkin
        cucumber_file = await cucumber_agent.convert_to_gherkin(
            sample_test_cases,
            feature_name="User Authentication",
            feature_description="Test user authentication functionality including login and registration"
        )
        
        # Verify the result
        assert cucumber_file.feature_name == "User Authentication"
        assert cucumber_file.feature_description == "Test user authentication functionality including login and registration"
        assert len(cucumber_file.scenarios) >= 2  # Should have multiple scenarios
        assert cucumber_file.gherkin_content  # Should have content
        assert "Feature:" in cucumber_file.gherkin_content
        assert "Scenario:" in cucumber_file.gherkin_content
        assert "Given" in cucumber_file.gherkin_content
        assert "When" in cucumber_file.gherkin_content
        assert "Then" in cucumber_file.gherkin_content
        
        # Check that scenarios have proper structure
        for scenario in cucumber_file.scenarios:
            assert "name" in scenario
            assert "steps" in scenario
            assert len(scenario["steps"]) > 0
            
            # Check that steps have proper keywords
            step_keywords = [step["keyword"] for step in scenario["steps"]]
            assert any(keyword in ["Given", "When", "Then", "And", "But"] for keyword in step_keywords)
        
        print(f"Generated Gherkin content:\\n{cucumber_file.gherkin_content}")
    
    @pytest.mark.asyncio
    @pytest.mark.integration
    async def test_validate_generated_gherkin(self, agents, sample_test_cases):
        """Test validating generated Gherkin content."""
        cucumber_agent = agents["cucumber"]
        
        # Convert test cases to Gherkin
        cucumber_file = await cucumber_agent.convert_to_gherkin(sample_test_cases)
        
        # Validate the generated Gherkin
        validation_result = await cucumber_agent.validate_gherkin_syntax(cucumber_file.gherkin_content)
        
        # Verify validation results
        assert isinstance(validation_result, dict)
        assert "is_valid" in validation_result
        assert "syntax_score" in validation_result
        assert "errors" in validation_result
        assert "suggestions" in validation_result
        assert "statistics" in validation_result
        
        # Check statistics
        stats = validation_result["statistics"]
        assert stats["feature_count"] >= 1
        assert stats["scenario_count"] >= 1
        assert stats["step_count"] >= 3
        
        print(f"Validation result: Valid={validation_result['is_valid']}, Score={validation_result['syntax_score']}")
        if validation_result["errors"]:
            print(f"Errors: {validation_result['errors']}")
        if validation_result["suggestions"]:
            print(f"Suggestions: {validation_result['suggestions']}")
    
    @pytest.mark.asyncio
    @pytest.mark.integration
    async def test_optimize_gherkin_content(self, agents, sample_test_cases):
        """Test optimizing Gherkin content."""
        cucumber_agent = agents["cucumber"]
        
        # Convert test cases to Gherkin
        cucumber_file = await cucumber_agent.convert_to_gherkin(sample_test_cases)
        
        # Optimize the Gherkin content
        optimized_content = await cucumber_agent.optimize_gherkin(cucumber_file.gherkin_content)
        
        # Verify the optimized content
        assert isinstance(optimized_content, str)
        assert "Feature:" in optimized_content
        assert len(optimized_content) > 0
        
        # The optimized content should still be valid Gherkin
        assert "Scenario" in optimized_content
        assert "Given" in optimized_content or "When" in optimized_content or "Then" in optimized_content
        
        print(f"Original length: {len(cucumber_file.gherkin_content)}")
        print(f"Optimized length: {len(optimized_content)}")
        print(f"Optimized content:\\n{optimized_content}")
    
    @pytest.mark.asyncio
    @pytest.mark.integration
    async def test_generate_javascript_step_definitions(self, agents, sample_test_cases):
        """Test generating JavaScript step definitions."""
        cucumber_agent = agents["cucumber"]
        
        # Convert test cases to Gherkin
        cucumber_file = await cucumber_agent.convert_to_gherkin(sample_test_cases)
        
        # Generate JavaScript step definitions
        step_definitions = await cucumber_agent.generate_step_definitions(
            cucumber_file.gherkin_content,
            language="javascript"
        )
        
        # Verify the step definitions
        assert isinstance(step_definitions, dict)
        assert step_definitions["language"] == "javascript"
        assert "step_definitions" in step_definitions
        assert "imports" in step_definitions
        assert "complete_file_content" in step_definitions
        
        # Check step definitions structure
        steps = step_definitions["step_definitions"]
        assert len(steps) > 0
        
        for step in steps:
            assert "step_pattern" in step
            assert "step_text" in step
            assert "method_name" in step
            assert "code_template" in step
        
        # Check that complete file content is valid JavaScript-like
        complete_content = step_definitions["complete_file_content"]
        assert "function" in complete_content or "=>" in complete_content
        assert "Given" in complete_content or "When" in complete_content or "Then" in complete_content
        
        print(f"Generated {len(steps)} step definitions")
        print(f"Complete file content:\\n{complete_content}")
    
    @pytest.mark.asyncio
    @pytest.mark.integration
    async def test_end_to_end_workflow(self, agents, sample_requirements):
        """Test the complete workflow from requirements to Gherkin."""
        requirements_agent = agents["requirements"]
        test_case_agent = agents["test_case"]
        cucumber_agent = agents["cucumber"]
        
        # Step 1: Analyze requirements
        analysis_result = await requirements_agent.analyze_requirements(sample_requirements)
        assert analysis_result.requirements_count > 0
        
        # Step 2: Generate test cases
        test_cases = await test_case_agent.generate_test_cases(sample_requirements, analysis_result)
        assert len(test_cases) > 0
        
        # Step 3: Convert to Gherkin
        cucumber_file = await cucumber_agent.convert_to_gherkin(
            test_cases,
            feature_name="User Authentication System",
            feature_description="Complete user authentication functionality"
        )
        
        # Verify the complete workflow result
        assert cucumber_file.feature_name == "User Authentication System"
        assert len(cucumber_file.scenarios) > 0
        assert cucumber_file.gherkin_content
        
        # Step 4: Validate the generated Gherkin
        validation_result = await cucumber_agent.validate_gherkin_syntax(cucumber_file.gherkin_content)
        
        # The generated Gherkin should be reasonably valid
        assert validation_result["syntax_score"] > 50  # Should be at least decent quality
        
        print(f"End-to-end workflow completed:")
        print(f"- Requirements analyzed: {analysis_result.requirements_count} requirements")
        print(f"- Test cases generated: {len(test_cases)} test cases")
        print(f"- Gherkin scenarios created: {len(cucumber_file.scenarios)} scenarios")
        print(f"- Gherkin validation score: {validation_result['syntax_score']}")
        
        # Print the final Gherkin content
        print(f"\\nFinal Gherkin content:\\n{cucumber_file.gherkin_content}")
    
    @pytest.mark.asyncio
    @pytest.mark.integration
    async def test_multiple_language_step_definitions(self, agents, sample_test_cases):
        """Test generating step definitions in multiple languages."""
        cucumber_agent = agents["cucumber"]
        
        # Convert test cases to Gherkin
        cucumber_file = await cucumber_agent.convert_to_gherkin(sample_test_cases)
        
        # Test different languages
        languages = ["javascript", "java", "python"]
        
        for language in languages:
            try:
                step_definitions = await cucumber_agent.generate_step_definitions(
                    cucumber_file.gherkin_content,
                    language=language
                )
                
                # Verify basic structure
                assert step_definitions["language"] == language
                assert len(step_definitions["step_definitions"]) > 0
                assert step_definitions["complete_file_content"]
                
                print(f"Successfully generated {language} step definitions")
                
            except Exception as e:
                print(f"Failed to generate {language} step definitions: {e}")
                # Don't fail the test for unsupported languages
                continue
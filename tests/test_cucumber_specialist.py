"""Tests for Cucumber Specialist Agent."""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio

from src.agents.cucumber_specialist import CucumberSpecialistAgent
from src.agents.base import AgentError
from src.agents.error_handling import AgentRetryError
from src.core.models import TestCase, TestStep, CucumberFile, TestSuite


class TestCucumberSpecialistAgent:
    """Test cases for CucumberSpecialistAgent."""
    
    @pytest_asyncio.fixture
    async def agent(self):
        """Create a test agent instance."""
        with patch('src.agents.base.AsyncOpenAI'), \
             patch.dict('os.environ', {'OPENAI_API_KEY': 'sk-test-key-123456789', 'OPENAI_MODEL': 'gpt-4'}):
            agent = CucumberSpecialistAgent()
            yield agent
    
    @pytest.fixture
    def test_cases(self):
        """Create sample test cases for testing."""
        return [
            TestCase(
                id="TC-001",
                title="User Login - Valid Credentials",
                description="Test user login with valid credentials",
                test_type="positive",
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
                        action="Enter valid credentials",
                        expected_outcome="Credentials are accepted",
                        data={"username": "test@example.com", "password": "ValidPass123"}
                    ),
                    TestStep(
                        step_number=3,
                        action="Click login button",
                        expected_outcome="User is logged in successfully",
                        data={}
                    )
                ],
                expected_results=["User is redirected to dashboard"],
                tags=["login", "authentication", "positive"]
            ),
            TestCase(
                id="TC-002",
                title="User Login - Invalid Password",
                description="Test user login with invalid password",
                test_type="negative",
                priority="medium",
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
                        action="Enter invalid password",
                        expected_outcome="Error message is displayed",
                        data={"username": "test@example.com", "password": "WrongPass123"}
                    )
                ],
                expected_results=["Error message indicates invalid credentials"],
                tags=["login", "authentication", "negative"]
            )
        ]
    
    @pytest.fixture
    def test_suite(self):
        """Create a sample test suite."""
        return TestSuite(
            name="Authentication Test Suite",
            description="Test cases for user authentication",
            test_groups=[
                {
                    "name": "Login Tests",
                    "description": "User login functionality tests",
                    "test_case_ids": ["TC-001", "TC-002"],
                    "execution_order": ["TC-001", "TC-002"]
                }
            ],
            execution_strategy="Sequential",
            estimated_execution_time=15,
            dependencies=[],
            setup_requirements=[]
        )
    
    def test_initialization(self, agent):
        """Test agent initialization."""
        assert agent.name == "CucumberSpecialist"
        assert "Cucumber Specialist Agent" in agent.system_message
        assert "Behavior-Driven Development" in agent.system_message
        assert "Gherkin" in agent.system_message
    
    def test_custom_initialization(self):
        """Test agent initialization with custom parameters."""
        with patch('src.agents.base.AsyncOpenAI'), \
             patch.dict('os.environ', {'OPENAI_API_KEY': 'sk-test-key-123456789', 'OPENAI_MODEL': 'gpt-4'}):
            custom_message = "Custom system message"
            agent = CucumberSpecialistAgent(
                name="CustomCucumber",
                system_message=custom_message,
                description="Custom description"
            )
            
            assert agent.name == "CustomCucumber"
            assert agent.system_message == custom_message
            assert agent.description == "Custom description"
    
    @pytest.mark.asyncio
    async def test_convert_to_gherkin_success(self, agent, test_cases):
        """Test successful conversion to Gherkin."""
        # Sample JSON response
        json_response = {
            "feature_name": "User Authentication",
            "feature_description": "Test user authentication functionality",
            "background": "Given the application is running\nAnd the database is accessible",
            "scenarios": [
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
                    "name": "Failed login with invalid password",
                    "tags": ["@login", "@negative"],
                    "steps": [
                        {"keyword": "Given", "text": "I am on the login page"},
                        {"keyword": "When", "text": "I enter invalid credentials"},
                        {"keyword": "Then", "text": "I should see an error message"}
                    ],
                    "examples": []
                }
            ],
            "tags": ["@authentication"],
            "gherkin_content": """@authentication
Feature: User Authentication
  Test user authentication functionality

  Background:
    Given the application is running
    And the database is accessible

  @login @positive
  Scenario: Successful login with valid credentials
    Given I am on the login page
    When I enter valid credentials
    And I click the login button
    Then I should be redirected to the dashboard

  @login @negative
  Scenario: Failed login with invalid password
    Given I am on the login page
    When I enter invalid credentials
    Then I should see an error message"""
        }
        
        # Mock the process_message method
        agent.process_message = AsyncMock(return_value=json.dumps(json_response))
        
        # Call the convert_to_gherkin method
        result = await agent.convert_to_gherkin(test_cases)
        
        # Verify the result
        assert isinstance(result, CucumberFile)
        assert result.feature_name == "User Authentication"
        assert result.feature_description == "Test user authentication functionality"
        assert "Given the application is running" in result.background
        assert len(result.scenarios) == 2
        assert result.scenarios[0]["name"] == "Successful login with valid credentials"
        assert result.scenarios[0]["scenario_type"] == "Scenario"
        assert len(result.scenarios[0]["steps"]) == 4
        assert result.scenarios[0]["steps"][0]["keyword"] == "Given"
        assert "@authentication" in result.tags
        assert "Feature: User Authentication" in result.gherkin_content
        
        # Verify process_message was called with the right prompt
        agent.process_message.assert_called_once()
        call_args = agent.process_message.call_args[0][0]
        assert "TEST CASES:" in call_args
        assert "TC-001" in call_args
        assert "TC-002" in call_args
    
    @pytest.mark.asyncio
    async def test_convert_to_gherkin_with_feature_info(self, agent, test_cases):
        """Test conversion to Gherkin with custom feature info."""
        # Sample JSON response
        json_response = {
            "feature_name": "Custom Feature",
            "feature_description": "Custom description",
            "background": "",
            "scenarios": [
                {
                    "scenario_type": "Scenario",
                    "name": "Test scenario",
                    "tags": ["@test"],
                    "steps": [
                        {"keyword": "Given", "text": "I have a test step"}
                    ],
                    "examples": []
                }
            ],
            "tags": ["@custom"],
            "gherkin_content": "@custom\nFeature: Custom Feature\n  Custom description\n\n  @test\n  Scenario: Test scenario\n    Given I have a test step"
        }
        
        # Mock the process_message method
        agent.process_message = AsyncMock(return_value=json.dumps(json_response))
        
        # Call the convert_to_gherkin method with custom feature info
        result = await agent.convert_to_gherkin(
            test_cases,
            feature_name="Custom Feature",
            feature_description="Custom description"
        )
        
        # Verify the result
        assert isinstance(result, CucumberFile)
        assert result.feature_name == "Custom Feature"
        assert result.feature_description == "Custom description"
        
        # Verify process_message was called with feature context
        agent.process_message.assert_called_once()
        call_args = agent.process_message.call_args[0][0]
        assert "Feature Name: Custom Feature" in call_args
        assert "Feature Description: Custom description" in call_args
    
    @pytest.mark.asyncio
    async def test_convert_to_gherkin_empty_input(self, agent):
        """Test handling of empty input."""
        with pytest.raises((AgentError, AgentRetryError)):
            await agent.convert_to_gherkin([])
    
    @pytest.mark.asyncio
    async def test_convert_to_gherkin_invalid_json(self, agent, test_cases):
        """Test handling of invalid JSON in response."""
        # Response with invalid JSON
        response = "I couldn't format the response as JSON. Here's my Gherkin..."
        
        # Mock the process_message method
        agent.process_message = AsyncMock(return_value=response)
        
        # Call the convert_to_gherkin method and expect an error
        with pytest.raises((AgentError, AgentRetryError)):
            await agent.convert_to_gherkin(test_cases)
    
    @pytest.mark.asyncio
    async def test_create_feature_from_suite_success(self, agent, test_suite, test_cases):
        """Test successful feature creation from test suite."""
        # Sample JSON response for the group
        json_response = {
            "feature_name": "Login Tests",
            "feature_description": "User login functionality tests",
            "background": "",
            "scenarios": [
                {
                    "scenario_type": "Scenario",
                    "name": "Login scenario",
                    "tags": ["@login"],
                    "steps": [
                        {"keyword": "Given", "text": "I am on the login page"}
                    ],
                    "examples": []
                }
            ],
            "tags": ["@login"],
            "gherkin_content": "@login\nFeature: Login Tests\n  User login functionality tests\n\n  @login\n  Scenario: Login scenario\n    Given I am on the login page"
        }
        
        # Mock the process_message method
        agent.process_message = AsyncMock(return_value=json.dumps(json_response))
        
        # Call the create_feature_from_suite method
        result = await agent.create_feature_from_suite(test_suite, test_cases)
        
        # Verify the result
        assert isinstance(result, list)
        assert len(result) == 1
        assert isinstance(result[0], CucumberFile)
        assert result[0].feature_name == "Login Tests"
        assert result[0].feature_description == "User login functionality tests"
        
        # Verify process_message was called
        agent.process_message.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_create_feature_from_suite_empty_groups(self, agent, test_cases):
        """Test handling of empty test groups."""
        empty_suite = TestSuite(
            name="Empty Suite",
            description="",
            test_groups=[],
            execution_strategy="",
            estimated_execution_time=0,
            dependencies=[],
            setup_requirements=[]
        )
        
        with pytest.raises((AgentError, AgentRetryError)):
            await agent.create_feature_from_suite(empty_suite, test_cases)
    
    @pytest.mark.asyncio
    async def test_create_feature_from_suite_empty_test_cases(self, agent, test_suite):
        """Test handling of empty test cases."""
        with pytest.raises((AgentError, AgentRetryError)):
            await agent.create_feature_from_suite(test_suite, [])
    
    @pytest.mark.asyncio
    async def test_validate_gherkin_syntax_success(self, agent):
        """Test successful Gherkin syntax validation."""
        gherkin_content = """
        Feature: User Login
          As a user
          I want to log in
          So that I can access my account

          Scenario: Successful login
            Given I am on the login page
            When I enter valid credentials
            Then I should be logged in
        """
        
        # Sample JSON response
        json_response = {
            "is_valid": True,
            "syntax_score": 95,
            "errors": [],
            "suggestions": [
                {
                    "line_number": None,
                    "suggestion_type": "improvement",
                    "message": "Consider adding more specific assertions",
                    "example": "Then I should see the dashboard"
                }
            ],
            "statistics": {
                "feature_count": 1,
                "scenario_count": 1,
                "step_count": 3,
                "tag_count": 0,
                "background_present": False
            },
            "best_practices_score": 90,
            "readability_score": 95
        }
        
        # Mock the process_message method
        agent.process_message = AsyncMock(return_value=json.dumps(json_response))
        
        # Call the validate_gherkin_syntax method
        result = await agent.validate_gherkin_syntax(gherkin_content)
        
        # Verify the result
        assert isinstance(result, dict)
        assert result["is_valid"] is True
        assert result["syntax_score"] == 95
        assert len(result["errors"]) == 0
        assert len(result["suggestions"]) == 1
        assert result["statistics"]["feature_count"] == 1
        assert result["statistics"]["scenario_count"] == 1
        assert result["best_practices_score"] == 90
        assert result["readability_score"] == 95
        
        # Verify process_message was called with the right prompt
        agent.process_message.assert_called_once()
        call_args = agent.process_message.call_args[0][0]
        assert "GHERKIN CONTENT:" in call_args
        assert gherkin_content in call_args
    
    @pytest.mark.asyncio
    async def test_validate_gherkin_syntax_with_errors(self, agent):
        """Test Gherkin syntax validation with errors."""
        gherkin_content = """
        Feature User Login
          Scenario: Login
            Given I am on login page
            When I enter credentials
            Then I should be logged in
        """
        
        # Sample JSON response with errors
        json_response = {
            "is_valid": False,
            "syntax_score": 60,
            "errors": [
                {
                    "line_number": 2,
                    "error_type": "syntax",
                    "message": "Missing colon after Feature name",
                    "severity": "error"
                }
            ],
            "suggestions": [
                {
                    "line_number": 2,
                    "suggestion_type": "improvement",
                    "message": "Add colon after Feature name",
                    "example": "Feature: User Login"
                }
            ],
            "statistics": {
                "feature_count": 1,
                "scenario_count": 1,
                "step_count": 3,
                "tag_count": 0,
                "background_present": False
            },
            "best_practices_score": 70,
            "readability_score": 65
        }
        
        # Mock the process_message method
        agent.process_message = AsyncMock(return_value=json.dumps(json_response))
        
        # Call the validate_gherkin_syntax method
        result = await agent.validate_gherkin_syntax(gherkin_content)
        
        # Verify the result
        assert isinstance(result, dict)
        assert result["is_valid"] is False
        assert result["syntax_score"] == 60
        assert len(result["errors"]) == 1
        assert result["errors"][0]["error_type"] == "syntax"
        assert result["errors"][0]["severity"] == "error"
    
    @pytest.mark.asyncio
    async def test_validate_gherkin_syntax_empty_input(self, agent):
        """Test handling of empty input for validation."""
        with pytest.raises((AgentError, AgentRetryError)):
            await agent.validate_gherkin_syntax("")
        
        with pytest.raises((AgentError, AgentRetryError)):
            await agent.validate_gherkin_syntax(None)
    
    @pytest.mark.asyncio
    async def test_optimize_gherkin_success(self, agent):
        """Test successful Gherkin optimization."""
        gherkin_content = """
        Feature: User Login
          Scenario: Login with valid credentials
            Given I am on the login page
            When I enter username "test@example.com"
            And I enter password "password123"
            And I click login button
            Then I should be logged in

          Scenario: Login with invalid credentials
            Given I am on the login page
            When I enter username "test@example.com"
            And I enter password "wrongpassword"
            And I click login button
            Then I should see error message
        """
        
        optimized_content = """
        Feature: User Login
          As a user
          I want to log in to the system
          So that I can access my account

          Background:
            Given I am on the login page

          Scenario Outline: Login with different credentials
            When I enter username "<username>"
            And I enter password "<password>"
            And I click login button
            Then I should see "<result>"

            Examples:
              | username         | password      | result           |
              | test@example.com | password123   | dashboard        |
              | test@example.com | wrongpassword | error message    |
        """
        
        # Mock the process_message method
        agent.process_message = AsyncMock(return_value=optimized_content)
        
        # Call the optimize_gherkin method
        result = await agent.optimize_gherkin(gherkin_content)
        
        # Verify the result
        assert isinstance(result, str)
        assert "Feature: User Login" in result
        assert "Background:" in result
        assert "Scenario Outline:" in result
        assert "Examples:" in result
        
        # Verify process_message was called with the right prompt
        agent.process_message.assert_called_once()
        call_args = agent.process_message.call_args[0][0]
        assert "GHERKIN CONTENT:" in call_args
        assert gherkin_content in call_args
    
    @pytest.mark.asyncio
    async def test_optimize_gherkin_empty_input(self, agent):
        """Test handling of empty input for optimization."""
        with pytest.raises((AgentError, AgentRetryError)):
            await agent.optimize_gherkin("")
        
        with pytest.raises((AgentError, AgentRetryError)):
            await agent.optimize_gherkin(None)
    
    @pytest.mark.asyncio
    async def test_optimize_gherkin_invalid_response(self, agent):
        """Test handling of invalid response from optimization."""
        gherkin_content = "Feature: Test"
        
        # Mock invalid response (no Feature keyword)
        agent.process_message = AsyncMock(return_value="This is not valid Gherkin content")
        
        with pytest.raises((AgentError, AgentRetryError)):
            await agent.optimize_gherkin(gherkin_content)
    
    @pytest.mark.asyncio
    async def test_generate_step_definitions_javascript(self, agent):
        """Test step definition generation for JavaScript."""
        gherkin_content = """
        Feature: User Login
          Scenario: Successful login
            Given I am on the login page
            When I enter valid credentials
            Then I should be logged in
        """
        
        # Sample JSON response
        json_response = {
            "language": "javascript",
            "step_definitions": [
                {
                    "step_pattern": "^I am on the login page$",
                    "step_text": "I am on the login page",
                    "method_name": "iAmOnTheLoginPage",
                    "parameters": [],
                    "code_template": "await page.goto('/login');",
                    "description": "Navigate to the login page"
                },
                {
                    "step_pattern": "^I enter valid credentials$",
                    "step_text": "I enter valid credentials",
                    "method_name": "iEnterValidCredentials",
                    "parameters": [],
                    "code_template": "await page.fill('#username', 'test@example.com');\nawait page.fill('#password', 'password123');",
                    "description": "Enter valid username and password"
                }
            ],
            "imports": ["const { Given, When, Then } = require('@cucumber/cucumber');"],
            "setup_code": "const { chromium } = require('playwright');",
            "helper_methods": [
                {
                    "name": "setupBrowser",
                    "code": "async function setupBrowser() {\n  const browser = await chromium.launch();\n  const page = await browser.newPage();\n  return { browser, page };\n}",
                    "description": "Set up browser and page for testing"
                }
            ],
            "complete_file_content": "const { Given, When, Then } = require('@cucumber/cucumber');\n\nGiven('I am on the login page', async function() {\n  await page.goto('/login');\n});\n\nWhen('I enter valid credentials', async function() {\n  await page.fill('#username', 'test@example.com');\n  await page.fill('#password', 'password123');\n});"
        }
        
        # Mock the process_message method
        agent.process_message = AsyncMock(return_value=json.dumps(json_response))
        
        # Call the generate_step_definitions method
        result = await agent.generate_step_definitions(gherkin_content, "javascript")
        
        # Verify the result
        assert isinstance(result, dict)
        assert result["language"] == "javascript"
        assert len(result["step_definitions"]) == 2
        assert result["step_definitions"][0]["method_name"] == "iAmOnTheLoginPage"
        assert result["step_definitions"][0]["step_pattern"] == "^I am on the login page$"
        assert len(result["imports"]) == 1
        assert len(result["helper_methods"]) == 1
        assert "complete_file_content" in result
        
        # Verify process_message was called with the right prompt
        agent.process_message.assert_called_once()
        call_args = agent.process_message.call_args[0][0]
        assert "GHERKIN CONTENT:" in call_args
        assert "javascript" in call_args
    
    @pytest.mark.asyncio
    async def test_generate_step_definitions_unsupported_language(self, agent):
        """Test handling of unsupported language."""
        gherkin_content = "Feature: Test"
        
        with pytest.raises((AgentError, AgentRetryError)):
            await agent.generate_step_definitions(gherkin_content, "unsupported")
    
    @pytest.mark.asyncio
    async def test_generate_step_definitions_empty_input(self, agent):
        """Test handling of empty input for step definitions."""
        with pytest.raises((AgentError, AgentRetryError)):
            await agent.generate_step_definitions("", "javascript")
        
        with pytest.raises((AgentError, AgentRetryError)):
            await agent.generate_step_definitions(None, "javascript")
    
    @pytest.mark.asyncio
    async def test_process_response(self, agent):
        """Test process_response method."""
        response = "Test response"
        processed = await agent.process_response(response)
        assert processed == response  # Should return the same response
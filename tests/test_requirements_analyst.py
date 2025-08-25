"""Tests for Requirements Analyst Agent."""

import json
from unittest.mock import AsyncMock, patch

import pytest

from src.agents.requirements_analyst import RequirementsAnalystAgent
from src.core.models import AnalysisResult, LLMConfig, ValidationResult


class TestRequirementsAnalystAgent:
    """Test cases for Requirements Analyst Agent."""
    
    @pytest.fixture
    def llm_config(self):
        """Create test LLM configuration."""
        return LLMConfig(
            model="gpt-4o-mini",
            api_key="sk-test123",
            temperature=0.3,
            max_tokens=2000,
            timeout=30
        )
    
    @pytest.fixture
    def analyst_agent(self, llm_config):
        """Create Requirements Analyst Agent instance."""
        return RequirementsAnalystAgent(llm_config=llm_config)
    
    def test_agent_initialization(self, analyst_agent):
        """Test agent initialization."""
        assert analyst_agent.name == "RequirementsAnalyst"
        assert "Requirements Analyst" in analyst_agent.description
        assert "software requirement" in analyst_agent.system_message
        assert "JSON output" in analyst_agent.system_message
    
    def test_system_message_content(self, analyst_agent):
        """Test system message contains required elements."""
        system_msg = analyst_agent.system_message
        
        # Check for key components
        assert "Requirements Analyst" in system_msg
        assert "CORE RESPONSIBILITIES" in system_msg
        assert "ANALYSIS FRAMEWORK" in system_msg
        assert "OUTPUT REQUIREMENTS" in system_msg
        assert "QUALITY CRITERIA" in system_msg
        
        # Check for specific analysis areas
        assert "Functional Requirements" in system_msg
        assert "Non-Functional Requirements" in system_msg
        assert "Business Rules" in system_msg
        assert "Edge Cases" in system_msg
    
    @pytest.mark.asyncio
    async def test_analyze_requirements_success(self, analyst_agent):
        """Test successful requirements analysis."""
        # Mock response with valid JSON
        mock_response = """
        Here's my analysis of the requirements:
        
        ```json
        {
            "requirements_count": 5,
            "complexity_score": 75,
            "estimated_test_cases": 25,
            "key_features": ["User Authentication", "Data Processing"],
            "risk_areas": ["Security", "Performance"],
            "recommendations": ["Add input validation", "Define error handling"]
        }
        ```
        """
        
        # Mock the OpenAI client with proper async mock
        mock_response_obj = AsyncMock()
        mock_response_obj.choices = [AsyncMock()]
        mock_response_obj.choices[0].message.content = mock_response
        
        with patch.object(analyst_agent.openai_client.chat.completions, 'create', return_value=mock_response_obj):
            requirements = "User should be able to login with username and password"
            result = await analyst_agent.analyze_requirements(requirements)
            
            assert isinstance(result, AnalysisResult)
            assert result.requirements_count == 5
            assert result.complexity_score == 75
            assert result.estimated_test_cases == 25
            assert "User Authentication" in result.key_features
            assert "Security" in result.risk_areas
            assert len(result.recommendations) == 2
    
    @pytest.mark.asyncio
    async def test_analyze_requirements_invalid_json(self, analyst_agent):
        """Test analysis with invalid JSON response."""
        # Mock response with invalid JSON
        mock_response = "This is not a valid JSON response"
        
        mock_response_obj = AsyncMock()
        mock_response_obj.choices = [AsyncMock()]
        mock_response_obj.choices[0].message.content = mock_response
        
        with patch.object(analyst_agent.openai_client.chat.completions, 'create', return_value=mock_response_obj):
            requirements = "User should be able to login"
            result = await analyst_agent.analyze_requirements(requirements)
            
            # Should return default analysis result
            assert isinstance(result, AnalysisResult)
            assert result.requirements_count == 1
            assert result.complexity_score == 50
            assert "analysis failed" in result.key_features[0].lower()
    
    @pytest.mark.asyncio
    async def test_validate_requirements_success(self, analyst_agent):
        """Test successful requirements validation."""
        mock_response = """
        ```json
        {
            "valid": true,
            "errors": [],
            "warnings": ["Consider adding performance requirements"],
            "suggestions": ["Define acceptance criteria", "Add error scenarios"]
        }
        ```
        """
        
        mock_response_obj = AsyncMock()
        mock_response_obj.choices = [AsyncMock()]
        mock_response_obj.choices[0].message.content = mock_response
        
        with patch.object(analyst_agent.openai_client.chat.completions, 'create', return_value=mock_response_obj):
            requirements = "User should be able to login with valid credentials"
            result = await analyst_agent.validate_requirements(requirements)
            
            assert isinstance(result, ValidationResult)
            assert result.valid is True
            assert len(result.errors) == 0
            assert len(result.warnings) == 1
            assert len(result.suggestions) == 2
            assert "performance requirements" in result.warnings[0]
    
    @pytest.mark.asyncio
    async def test_validate_requirements_with_errors(self, analyst_agent):
        """Test validation with errors."""
        mock_response = """
        ```json
        {
            "valid": false,
            "errors": ["Requirements are too vague", "Missing acceptance criteria"],
            "warnings": ["No error handling specified"],
            "suggestions": ["Be more specific", "Add measurable criteria"]
        }
        ```
        """
        
        mock_response_obj = AsyncMock()
        mock_response_obj.choices = [AsyncMock()]
        mock_response_obj.choices[0].message.content = mock_response
        
        with patch.object(analyst_agent.openai_client.chat.completions, 'create', return_value=mock_response_obj):
            requirements = "System should work well"
            result = await analyst_agent.validate_requirements(requirements)
            
            assert isinstance(result, ValidationResult)
            assert result.valid is False
            assert len(result.errors) == 2
            assert "too vague" in result.errors[0]
            assert "acceptance criteria" in result.errors[1]
    
    @pytest.mark.asyncio
    async def test_get_requirement_categories(self, analyst_agent):
        """Test requirement categorization."""
        mock_response = """
        ```json
        {
            "functional": ["User login", "Data processing"],
            "non_functional": ["Response time < 2s", "99.9% uptime"],
            "business_rules": ["Password must be 8+ characters"],
            "user_interface": ["Login form with username/password fields"],
            "integration": ["Connect to user database"],
            "security": ["Encrypt passwords", "Session management"],
            "performance": ["Handle 1000 concurrent users"],
            "data": ["Store user credentials securely"]
        }
        ```
        """
        
        mock_response_obj = AsyncMock()
        mock_response_obj.choices = [AsyncMock()]
        mock_response_obj.choices[0].message.content = mock_response
        
        with patch.object(analyst_agent.openai_client.chat.completions, 'create', return_value=mock_response_obj):
            requirements = "User authentication system with performance requirements"
            result = await analyst_agent.get_requirement_categories(requirements)
            
            assert isinstance(result, dict)
            assert "functional" in result
            assert "non_functional" in result
            assert "security" in result
            assert len(result["functional"]) == 2
            assert "User login" in result["functional"]
            assert "Response time < 2s" in result["non_functional"]
    
    @pytest.mark.asyncio
    async def test_identify_test_scenarios(self, analyst_agent):
        """Test test scenario identification."""
        mock_response = """
        ```json
        {
            "positive_scenarios": ["Valid login with correct credentials", "Successful data processing"],
            "negative_scenarios": ["Login with invalid credentials", "Login with empty fields"],
            "edge_cases": ["Login with special characters", "Very long password"],
            "integration_scenarios": ["Database connection test", "API integration test"],
            "performance_scenarios": ["Load test with 1000 users", "Response time test"],
            "security_scenarios": ["SQL injection test", "Password encryption test"]
        }
        ```
        """
        
        mock_response_obj = AsyncMock()
        mock_response_obj.choices = [AsyncMock()]
        mock_response_obj.choices[0].message.content = mock_response
        
        with patch.object(analyst_agent.openai_client.chat.completions, 'create', return_value=mock_response_obj):
            requirements = "User authentication with security and performance requirements"
            result = await analyst_agent.identify_test_scenarios(requirements)
            
            assert isinstance(result, list)
            assert len(result) > 0
            
            # Check that scenarios from different categories are included
            result_str = " ".join(result)
            assert "Valid login" in result_str
            assert "invalid credentials" in result_str
            assert "special characters" in result_str
            assert "Load test" in result_str
            assert "SQL injection" in result_str
    
    def test_extract_json_from_response_with_code_blocks(self, analyst_agent):
        """Test JSON extraction from response with code blocks."""
        response = """
        Here's the analysis:
        
        ```json
        {
            "test": "value",
            "number": 42
        }
        ```
        
        That's the result.
        """
        
        result = analyst_agent._extract_json_from_response(response)
        assert result["test"] == "value"
        assert result["number"] == 42
    
    def test_extract_json_from_response_without_code_blocks(self, analyst_agent):
        """Test JSON extraction from response without code blocks."""
        response = """
        Here's the result: {"test": "value", "number": 42}
        """
        
        result = analyst_agent._extract_json_from_response(response)
        assert result["test"] == "value"
        assert result["number"] == 42
    
    def test_extract_json_from_response_no_json(self, analyst_agent):
        """Test JSON extraction when no JSON is present."""
        response = "This response contains no JSON data at all."
        
        with pytest.raises(ValueError, match="No JSON found"):
            analyst_agent._extract_json_from_response(response)
    
    def test_extract_json_from_response_invalid_json(self, analyst_agent):
        """Test JSON extraction with invalid JSON."""
        response = """
        ```json
        {
            "invalid": json,
            "missing": quotes
        }
        ```
        """
        
        with pytest.raises(ValueError, match="Invalid JSON"):
            analyst_agent._extract_json_from_response(response)
    
    def test_clean_response(self, analyst_agent):
        """Test response cleaning functionality."""
        messy_response = """
        
        
        Here's the analysis:
        
        
        ```json
        {"test": "value"}
        ```
        
        
        """
        
        cleaned = analyst_agent._clean_response(messy_response)
        
        # Should remove extra whitespace
        assert not cleaned.startswith("\n")
        assert not cleaned.endswith("\n\n\n")
        
        # Should contain the JSON
        assert "```json" in cleaned
        assert '"test": "value"' in cleaned
    
    def test_is_valid_analysis_response_valid(self, analyst_agent):
        """Test validation of valid analysis response."""
        valid_response = """
        ```json
        {
            "requirements_count": 5,
            "complexity_score": 75,
            "estimated_test_cases": 25,
            "key_features": ["feature1"],
            "risk_areas": ["risk1"]
        }
        ```
        """
        
        assert analyst_agent._is_valid_analysis_response(valid_response) is True
    
    def test_is_valid_analysis_response_invalid(self, analyst_agent):
        """Test validation of invalid analysis response."""
        invalid_response = """
        ```json
        {
            "some_field": "value",
            "missing_required_fields": true
        }
        ```
        """
        
        assert analyst_agent._is_valid_analysis_response(invalid_response) is False
    
    def test_create_analysis_prompt(self, analyst_agent):
        """Test analysis prompt creation."""
        requirements = "User should be able to login"
        prompt = analyst_agent._create_analysis_prompt(requirements)
        
        assert requirements in prompt
        assert "JSON format" in prompt
        assert "requirements_count" in prompt
        assert "complexity_score" in prompt
        assert "key_features" in prompt
        assert "risk_areas" in prompt
    
    def test_create_validation_prompt(self, analyst_agent):
        """Test validation prompt creation."""
        requirements = "User should be able to login"
        prompt = analyst_agent._create_validation_prompt(requirements)
        
        assert requirements in prompt
        assert "JSON format" in prompt
        assert "valid" in prompt
        assert "errors" in prompt
        assert "warnings" in prompt
        assert "suggestions" in prompt
    
    @pytest.mark.asyncio
    async def test_input_validation_empty_string(self, analyst_agent):
        """Test input validation with empty string."""
        from src.agents.error_handling import AgentRetryError
        
        # The retry decorator will wrap the validation error
        with pytest.raises(AgentRetryError):
            await analyst_agent.analyze_requirements("")
    
    @pytest.mark.asyncio
    async def test_input_validation_short_string(self, analyst_agent):
        """Test input validation with too short string."""
        from src.agents.error_handling import AgentRetryError
        
        # The retry decorator will wrap the validation error
        with pytest.raises(AgentRetryError):
            await analyst_agent.analyze_requirements("short")
    
    @pytest.mark.asyncio
    async def test_process_response_formatting(self, analyst_agent):
        """Test response processing and formatting."""
        raw_response = """
        Here's my analysis:
        
        {"test": "value", "formatted": true}
        
        End of analysis.
        """
        
        processed = await analyst_agent.process_response(raw_response)
        
        # Should contain formatted JSON
        assert "```json" in processed
        assert '"test": "value"' in processed
        assert '"formatted": true' in processed
    
    @pytest.mark.asyncio
    async def test_error_handling_in_categorization(self, analyst_agent):
        """Test error handling in requirement categorization."""
        # Mock an exception during processing
        with patch.object(analyst_agent.openai_client.chat.completions, 'create') as mock_create:
            mock_create.side_effect = Exception("API Error")
            
            requirements = "Test requirements"
            result = await analyst_agent.get_requirement_categories(requirements)
            
            # Should return default categorization
            assert isinstance(result, dict)
            assert "functional" in result
            assert "Categorization failed" in result["functional"]
    
    @pytest.mark.asyncio
    async def test_error_handling_in_scenario_identification(self, analyst_agent):
        """Test error handling in test scenario identification."""
        # Mock an exception during processing
        with patch.object(analyst_agent.openai_client.chat.completions, 'create') as mock_create:
            mock_create.side_effect = Exception("API Error")
            
            requirements = "Test requirements"
            result = await analyst_agent.identify_test_scenarios(requirements)
            
            # Should return default scenario list
            assert isinstance(result, list)
            assert len(result) == 1
            assert "identification failed" in result[0].lower()


class TestRequirementsAnalystIntegration:
    """Integration tests for Requirements Analyst Agent."""
    
    @pytest.fixture
    def analyst_agent(self):
        """Create agent with default configuration."""
        return RequirementsAnalystAgent()
    
    def test_agent_registration(self, analyst_agent):
        """Test that agent can be registered with factory."""
        from src.agents.base import get_agent_factory, AgentConfig
        
        factory = get_agent_factory()
        factory.register_agent_type("requirements_analyst", RequirementsAnalystAgent)
        
        config = AgentConfig(
            name="TestAnalyst",
            system_message="Test system message",
            llm_config=LLMConfig(model="gpt-4o-mini", api_key="sk-test")
        )
        
        agent = factory.create_agent("requirements_analyst", config)
        assert isinstance(agent, RequirementsAnalystAgent)
        assert agent.name == "TestAnalyst"
    
    @pytest.mark.asyncio
    async def test_full_analysis_workflow(self, analyst_agent):
        """Test complete analysis workflow."""
        # Mock successful responses for all operations
        analysis_response = """
        ```json
        {
            "requirements_count": 3,
            "complexity_score": 60,
            "estimated_test_cases": 15,
            "key_features": ["Authentication", "Authorization"],
            "risk_areas": ["Security"],
            "recommendations": ["Add input validation"]
        }
        ```
        """
        
        validation_response = """
        ```json
        {
            "valid": true,
            "errors": [],
            "warnings": ["Consider edge cases"],
            "suggestions": ["Add performance criteria"]
        }
        ```
        """
        
        with patch.object(analyst_agent.openai_client.chat.completions, 'create') as mock_create:
            mock_create.return_value = AsyncMock()
            mock_create.return_value.choices = [AsyncMock()]
            
            # First call returns analysis, second returns validation
            mock_create.return_value.choices[0].message.content = analysis_response
            
            requirements = "User authentication system with role-based access control"
            
            # Test analysis
            analysis = await analyst_agent.analyze_requirements(requirements)
            assert isinstance(analysis, AnalysisResult)
            assert analysis.requirements_count == 3
            assert "Authentication" in analysis.key_features
            
            # Update mock for validation call
            mock_create.return_value.choices[0].message.content = validation_response
            
            # Test validation
            validation = await analyst_agent.validate_requirements(requirements)
            assert isinstance(validation, ValidationResult)
            assert validation.valid is True
            assert "edge cases" in validation.warnings[0]
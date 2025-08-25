"""Tests for File Download Service."""

import pytest
import json
import zipfile
import tempfile
import shutil
from pathlib import Path
from datetime import datetime, timedelta
from unittest.mock import Mock, patch

from src.services.file_download_service import (
    FileDownloadService, DownloadPackage, FileArtifact
)
from src.core.models import (
    PipelineStage, TestCase, CucumberFile, JavaScriptFile, 
    TestExecutionResult, AnalysisResult, ExecutionMode
)


class TestFileArtifact:
    """Test cases for FileArtifact class."""
    
    def test_file_artifact_creation(self):
        """Test FileArtifact creation."""
        content = "test content"
        artifact = FileArtifact(
            name="test.txt",
            type="text_file",
            content=content,
            stage=PipelineStage.TEST_CASES
        )
        
        assert artifact.name == "test.txt"
        assert artifact.type == "text_file"
        assert artifact.content == content
        assert artifact.stage == PipelineStage.TEST_CASES
        assert artifact.size == len(content)
        assert artifact.timestamp is not None
        assert artifact.metadata == {}
    
    def test_file_artifact_with_metadata(self):
        """Test FileArtifact creation with metadata."""
        metadata = {"author": "test", "version": "1.0"}
        artifact = FileArtifact(
            name="test.txt",
            type="text_file",
            content="content",
            stage=PipelineStage.TEST_CASES,
            metadata=metadata
        )
        
        assert artifact.metadata == metadata
    
    def test_file_artifact_to_dict(self):
        """Test FileArtifact serialization to dictionary."""
        artifact = FileArtifact(
            name="test.txt",
            type="text_file",
            content="content",
            stage=PipelineStage.TEST_CASES
        )
        
        artifact_dict = artifact.to_dict()
        
        assert isinstance(artifact_dict, dict)
        assert artifact_dict["name"] == "test.txt"
        assert artifact_dict["type"] == "text_file"
        assert artifact_dict["stage"] == PipelineStage.TEST_CASES.value
        assert artifact_dict["size"] == 7
        assert "timestamp" in artifact_dict
        assert "metadata" in artifact_dict


class TestDownloadPackage:
    """Test cases for DownloadPackage class."""
    
    def test_download_package_creation(self):
        """Test DownloadPackage creation."""
        files = [{"name": "test.txt", "content": "test"}]
        package = DownloadPackage(
            filename="test.zip",
            format="zip",
            size=1024,
            files=files,
            checksum="abc123"
        )
        
        assert package.filename == "test.zip"
        assert package.format == "zip"
        assert package.size == 1024
        assert package.files == files
        assert package.checksum == "abc123"
        assert package.download_count == 0
        assert package.created_at is not None
    
    def test_download_package_to_dict(self):
        """Test DownloadPackage serialization to dictionary."""
        files = [{"name": "test.txt", "content": "test"}]
        package = DownloadPackage(
            filename="test.zip",
            format="zip",
            size=1024,
            files=files,
            checksum="abc123"
        )
        
        package_dict = package.to_dict()
        
        assert isinstance(package_dict, dict)
        assert package_dict["filename"] == "test.zip"
        assert package_dict["format"] == "zip"
        assert package_dict["size"] == 1024
        assert package_dict["files"] == files
        assert package_dict["checksum"] == "abc123"
        assert package_dict["download_count"] == 0
        assert "created_at" in package_dict


class TestFileDownloadService:
    """Test cases for FileDownloadService."""
    
    @pytest.fixture
    def temp_dir(self):
        """Create a temporary directory for testing."""
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir)
    
    @pytest.fixture
    def service(self, temp_dir):
        """Create a FileDownloadService instance for testing."""
        return FileDownloadService(download_directory=temp_dir)
    
    @pytest.fixture
    def sample_test_cases(self):
        """Create sample test cases for testing."""
        from src.core.models import TestStep
        return [
            TestCase(
                id="TC001",
                title="Login test",
                description="Test login functionality",
                test_type="positive",
                priority="high",
                steps=[
                    TestStep(
                        step_number=1,
                        action="navigate to login page",
                        expected_outcome="Login page is displayed"
                    ),
                    TestStep(
                        step_number=2,
                        action="enter valid credentials",
                        expected_outcome="Credentials are accepted"
                    )
                ],
                expected_results=["User logged in successfully"]
            ),
            TestCase(
                id="TC002",
                title="Invalid login test",
                description="Test invalid login",
                test_type="negative",
                priority="medium",
                steps=[
                    TestStep(
                        step_number=1,
                        action="navigate to login page",
                        expected_outcome="Login page is displayed"
                    ),
                    TestStep(
                        step_number=2,
                        action="enter invalid credentials",
                        expected_outcome="Error message is shown"
                    )
                ],
                expected_results=["Error message displayed"]
            )
        ]
    
    @pytest.fixture
    def sample_cucumber_files(self):
        """Create sample Cucumber files for testing."""
        return [
            CucumberFile(
                feature_name="User Login",
                feature_description="Test user authentication functionality",
                gherkin_content="""Feature: User Login
                
                Scenario: Successful login
                    Given I am on the login page
                    When I enter valid credentials
                    Then I should be logged in
                """,
                scenarios=[
                    {
                        "name": "Successful login",
                        "steps": [
                            "Given I am on the login page",
                            "When I enter valid credentials",
                            "Then I should be logged in"
                        ]
                    }
                ]
            )
        ]
    
    @pytest.fixture
    def sample_js_files(self):
        """Create sample JavaScript files for testing."""
        return [
            JavaScriptFile(
                filename="login.spec.js",
                code="""const { test, expect } = require('@playwright/test');

test('Login test', async ({ page }) => {
    await page.goto('/login');
    await page.fill('#username', 'testuser');
    await page.click('#login-btn');
    await expect(page).toHaveURL('/dashboard');
});""",
                page_objects=[],
                helpers={},
                explanation="Login test implementation"
            )
        ]
    
    def test_service_initialization(self, temp_dir):
        """Test service initialization."""
        service = FileDownloadService(download_directory=temp_dir)
        
        assert service.download_directory == Path(temp_dir)
        assert service.download_directory.exists()
        assert service.packages == {}
    
    @pytest.mark.asyncio
    async def test_convert_test_cases_to_artifacts(self, service, sample_test_cases):
        """Test converting test cases to artifacts."""
        artifacts = await service._convert_to_artifacts(sample_test_cases, PipelineStage.TEST_CASES)
        
        assert len(artifacts) == 2
        assert artifacts[0].name == "test_case_1.json"
        assert artifacts[0].type == "test_case"
        assert artifacts[0].stage == PipelineStage.TEST_CASES
        assert "priority" in artifacts[0].metadata
        assert "test_type" in artifacts[0].metadata
    
    @pytest.mark.asyncio
    async def test_convert_cucumber_files_to_artifacts(self, service, sample_cucumber_files):
        """Test converting Cucumber files to artifacts."""
        artifacts = await service._convert_to_artifacts(sample_cucumber_files, PipelineStage.CUCUMBER_FILES)
        
        assert len(artifacts) == 1
        assert artifacts[0].name == "user_login.feature"
        assert artifacts[0].type == "cucumber_feature"
        assert artifacts[0].stage == PipelineStage.CUCUMBER_FILES
        assert "feature_name" in artifacts[0].metadata
        assert "scenarios_count" in artifacts[0].metadata
    
    @pytest.mark.asyncio
    async def test_convert_js_files_to_artifacts(self, service, sample_js_files):
        """Test converting JavaScript files to artifacts."""
        artifacts = await service._convert_to_artifacts(sample_js_files, PipelineStage.JAVASCRIPT_FILES)
        
        assert len(artifacts) == 1
        assert artifacts[0].name == "login.spec.js"
        assert artifacts[0].type == "javascript_test"
        assert artifacts[0].stage == PipelineStage.JAVASCRIPT_FILES
        assert "page_objects_count" in artifacts[0].metadata
        assert "helpers_count" in artifacts[0].metadata
    
    @pytest.mark.asyncio
    async def test_convert_execution_result_to_artifact(self, service):
        """Test converting execution result to artifact."""
        execution_result = TestExecutionResult(
            success=True,
            total_tests=5,
            passed_tests=4,
            failed_tests=1,
            skipped_tests=0,
            execution_time=30.5,
            test_results=[],
            failed_test_details=[],
            execution_mode=ExecutionMode.DIRECT,
            executed_at=datetime.now()
        )
        
        artifacts = await service._convert_to_artifacts([execution_result], PipelineStage.EXECUTION)
        
        assert len(artifacts) == 1
        assert artifacts[0].name == "execution_results.json"
        assert artifacts[0].type == "execution_result"
        assert artifacts[0].stage == PipelineStage.EXECUTION
        assert artifacts[0].metadata["success"] is True
        assert artifacts[0].metadata["total_tests"] == 5
    
    @pytest.mark.asyncio
    async def test_convert_analysis_result_to_artifact(self, service):
        """Test converting analysis result to artifact."""
        analysis_result = AnalysisResult(
            requirements_count=3,
            complexity_score=0.7,
            estimated_test_cases=10,
            requirements=["req1", "req2", "req3"],
            gaps=[],
            suggestions=["suggestion1"]
        )
        
        artifacts = await service._convert_to_artifacts([analysis_result], PipelineStage.REQUIREMENTS_ANALYSIS)
        
        assert len(artifacts) == 1
        assert artifacts[0].name == "requirements_analysis.json"
        assert artifacts[0].type == "analysis_result"
        assert artifacts[0].stage == PipelineStage.REQUIREMENTS_ANALYSIS
        assert artifacts[0].metadata["requirements_count"] == 3
        assert artifacts[0].metadata["complexity_score"] == 0.7
    
    @pytest.mark.asyncio
    async def test_create_zip_package(self, service, sample_test_cases):
        """Test creating ZIP package."""
        package = await service.package_files(
            stage=PipelineStage.TEST_CASES,
            files=sample_test_cases,
            format="zip"
        )
        
        assert package.format == "zip"
        assert package.filename.endswith(".zip")
        assert package.size > 0
        assert len(package.files) == 2
        assert package.checksum is not None
        
        # Verify ZIP file exists and is valid
        zip_path = service.download_directory / package.filename
        assert zip_path.exists()
        
        with zipfile.ZipFile(zip_path, 'r') as zipf:
            file_list = zipf.namelist()
            assert "test_case_1.json" in file_list
            assert "test_case_2.json" in file_list
            assert "metadata.json" in file_list
    
    @pytest.mark.asyncio
    async def test_create_json_package(self, service, sample_test_cases):
        """Test creating JSON package."""
        package = await service.package_files(
            stage=PipelineStage.TEST_CASES,
            files=sample_test_cases,
            format="json"
        )
        
        assert package.format == "json"
        assert package.filename.endswith(".json")
        assert package.size > 0
        assert len(package.files) == 2
        
        # Verify JSON file exists and is valid
        json_path = service.download_directory / package.filename
        assert json_path.exists()
        
        with open(json_path, 'r') as f:
            data = json.load(f)
            assert data["stage"] == PipelineStage.TEST_CASES.value
            assert len(data["files"]) == 2
            assert "created_at" in data
    
    @pytest.mark.asyncio
    async def test_create_txt_package(self, service, sample_test_cases):
        """Test creating text package."""
        package = await service.package_files(
            stage=PipelineStage.TEST_CASES,
            files=sample_test_cases,
            format="txt"
        )
        
        assert package.format == "txt"
        assert package.filename.endswith(".txt")
        assert package.size > 0
        assert len(package.files) == 2
        
        # Verify text file exists and contains expected content
        txt_path = service.download_directory / package.filename
        assert txt_path.exists()
        
        with open(txt_path, 'r') as f:
            content = f.read()
            assert "E2E Testing Pipeline - Test-Cases Stage" in content
            assert "File 1:" in content
            assert "File 2:" in content
    
    @pytest.mark.asyncio
    async def test_create_html_package(self, service, sample_test_cases):
        """Test creating HTML package."""
        package = await service.package_files(
            stage=PipelineStage.TEST_CASES,
            files=sample_test_cases,
            format="html"
        )
        
        assert package.format == "html"
        assert package.filename.endswith(".html")
        assert package.size > 0
        assert len(package.files) == 2
        
        # Verify HTML file exists and contains expected content
        html_path = service.download_directory / package.filename
        assert html_path.exists()
        
        with open(html_path, 'r') as f:
            content = f.read()
            assert "<!DOCTYPE html>" in content
            assert "E2E Testing Pipeline - Test-Cases Stage" in content
            assert "File 1:" in content
            assert "File 2:" in content
    
    @pytest.mark.asyncio
    async def test_unsupported_format(self, service, sample_test_cases):
        """Test handling of unsupported format."""
        with pytest.raises(ValueError, match="Unsupported format: xml"):
            await service.package_files(
                stage=PipelineStage.TEST_CASES,
                files=sample_test_cases,
                format="xml"
            )
    
    def test_generate_download_link(self, service):
        """Test download link generation."""
        package = DownloadPackage(
            filename="test.zip",
            format="zip",
            size=1024,
            files=[],
            checksum="abc123"
        )
        
        link = service.generate_download_link(package)
        
        assert link == "/downloads/test.zip"
    
    def test_validate_file_integrity_valid_files(self, service, sample_test_cases):
        """Test file integrity validation with valid files."""
        is_valid = service.validate_file_integrity(sample_test_cases)
        
        assert is_valid is True
    
    def test_validate_file_integrity_large_file(self, service):
        """Test file integrity validation with large file."""
        large_content = "x" * (101 * 1024 * 1024)  # 101MB
        large_file = {"content": large_content}
        
        is_valid = service.validate_file_integrity([large_file])
        
        assert is_valid is False
    
    def test_validate_file_integrity_malicious_content(self, service):
        """Test file integrity validation with malicious content."""
        malicious_file = {"content": "<script>alert('xss')</script>"}
        
        is_valid = service.validate_file_integrity([malicious_file])
        
        assert is_valid is False
    
    def test_contains_malicious_content(self, service):
        """Test malicious content detection."""
        # Test malicious patterns
        assert service._contains_malicious_content("<script>alert('test')</script>") is True
        assert service._contains_malicious_content("javascript:void(0)") is True
        assert service._contains_malicious_content("eval('malicious code')") is True
        assert service._contains_malicious_content("system('rm -rf /')") is True
        
        # Test safe content
        assert service._contains_malicious_content("This is safe content") is False
        assert service._contains_malicious_content("function test() { return true; }") is False
    
    @pytest.mark.asyncio
    async def test_get_package(self, service, sample_test_cases):
        """Test getting a package by filename."""
        package = await service.package_files(
            stage=PipelineStage.TEST_CASES,
            files=sample_test_cases,
            format="zip"
        )
        
        retrieved_package = service.get_package(package.filename)
        
        assert retrieved_package is not None
        assert retrieved_package.filename == package.filename
        assert retrieved_package.format == package.format
    
    def test_get_package_not_found(self, service):
        """Test getting a non-existent package."""
        package = service.get_package("nonexistent.zip")
        
        assert package is None
    
    @pytest.mark.asyncio
    async def test_list_packages(self, service, sample_test_cases):
        """Test listing all packages."""
        # Initially empty
        packages = service.list_packages()
        assert len(packages) == 0
        
        # Create some packages
        await service.package_files(
            stage=PipelineStage.TEST_CASES,
            files=sample_test_cases,
            format="zip"
        )
        await service.package_files(
            stage=PipelineStage.TEST_CASES,
            files=sample_test_cases,
            format="json"
        )
        
        packages = service.list_packages()
        assert len(packages) == 2
    
    def test_get_mime_type(self, service):
        """Test MIME type detection."""
        # Note: Different systems may return different MIME types for ZIP files
        zip_mime = service.get_mime_type("test.zip")
        assert zip_mime in ["application/zip", "application/x-zip-compressed"]
        
        assert service.get_mime_type("test.json") == "application/json"
        assert service.get_mime_type("test.txt") == "text/plain"
        assert service.get_mime_type("test.html") == "text/html"
        assert service.get_mime_type("test.unknown") == "application/octet-stream"
    
    @pytest.mark.asyncio
    async def test_cleanup_old_packages(self, service, sample_test_cases):
        """Test cleanup of old packages."""
        # Create a package
        package = await service.package_files(
            stage=PipelineStage.TEST_CASES,
            files=sample_test_cases,
            format="zip"
        )
        
        # Manually set old timestamp
        old_time = datetime.now() - timedelta(hours=25)
        service.packages[package.filename].created_at = old_time
        
        # Cleanup packages older than 24 hours
        cleaned_count = service.cleanup_old_packages(max_age_hours=24)
        
        assert cleaned_count == 1
        assert len(service.packages) == 0
    
    @pytest.mark.asyncio
    async def test_get_download_stats(self, service, sample_test_cases):
        """Test getting download statistics."""
        # Initially empty stats
        stats = service.get_download_stats()
        assert stats["total_packages"] == 0
        assert stats["total_size_bytes"] == 0
        assert stats["total_downloads"] == 0
        assert stats["formats"] == {}
        assert stats["average_package_size"] == 0
        
        # Create some packages
        await service.package_files(
            stage=PipelineStage.TEST_CASES,
            files=sample_test_cases,
            format="zip"
        )
        await service.package_files(
            stage=PipelineStage.TEST_CASES,
            files=sample_test_cases,
            format="json"
        )
        
        stats = service.get_download_stats()
        assert stats["total_packages"] == 2
        assert stats["total_size_bytes"] > 0
        assert stats["formats"]["zip"] == 1
        assert stats["formats"]["json"] == 1
        assert stats["average_package_size"] > 0
    
    def test_escape_html(self, service):
        """Test HTML escaping."""
        html_text = '<script>alert("test")</script>'
        escaped = service._escape_html(html_text)
        
        assert "&lt;script&gt;" in escaped
        assert "&quot;test&quot;" in escaped
        assert "<script>" not in escaped
    
    @pytest.mark.asyncio
    async def test_calculate_checksum(self, service, temp_dir):
        """Test checksum calculation."""
        # Create a test file
        test_file = Path(temp_dir) / "test.txt"
        test_content = "test content for checksum"
        
        with open(test_file, 'w') as f:
            f.write(test_content)
        
        checksum = await service._calculate_checksum(test_file)
        
        assert isinstance(checksum, str)
        assert len(checksum) == 64  # SHA-256 produces 64-character hex string
    
    @pytest.mark.asyncio
    async def test_package_files_stores_in_memory(self, service, sample_test_cases):
        """Test that package_files stores packages in memory."""
        package = await service.package_files(
            stage=PipelineStage.TEST_CASES,
            files=sample_test_cases,
            format="zip"
        )
        
        assert package.filename in service.packages
        assert service.packages[package.filename] == package


if __name__ == "__main__":
    pytest.main([__file__])
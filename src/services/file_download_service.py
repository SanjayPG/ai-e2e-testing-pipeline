"""File Download Service with comprehensive format support."""

import os
import json
import zipfile
import hashlib
import mimetypes
from typing import Any, Dict, List, Optional, Union, BinaryIO
from datetime import datetime
from pathlib import Path
from io import BytesIO, StringIO

from ..core.models import (
    PipelineStage, TestCase, CucumberFile, JavaScriptFile, 
    TestExecutionResult, AnalysisResult
)
from ..agents.logging_config import log_agent_operation


class DownloadPackage:
    """Represents a downloadable package of files."""
    
    def __init__(
        self,
        filename: str,
        format: str,
        size: int,
        files: List[Dict[str, Any]],
        checksum: str,
        created_at: Optional[datetime] = None
    ):
        self.filename = filename
        self.format = format
        self.size = size
        self.files = files
        self.checksum = checksum
        self.created_at = created_at or datetime.now()
        self.download_count = 0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "filename": self.filename,
            "format": self.format,
            "size": self.size,
            "files": self.files,
            "checksum": self.checksum,
            "created_at": self.created_at.isoformat(),
            "download_count": self.download_count
        }


class FileArtifact:
    """Represents a file artifact from the pipeline."""
    
    def __init__(
        self,
        name: str,
        type: str,
        content: Union[str, bytes],
        stage: PipelineStage,
        timestamp: Optional[datetime] = None,
        metadata: Optional[Dict[str, Any]] = None
    ):
        self.name = name
        self.type = type
        self.content = content
        self.stage = stage
        self.timestamp = timestamp or datetime.now()
        self.metadata = metadata or {}
        self.size = len(content) if isinstance(content, (str, bytes)) else 0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "name": self.name,
            "type": self.type,
            "stage": self.stage.value if isinstance(self.stage, PipelineStage) else self.stage,
            "size": self.size,
            "timestamp": self.timestamp.isoformat(),
            "metadata": self.metadata
        }


class FileDownloadService:
    """Service for managing file operations and packaging with comprehensive format support."""
    
    def __init__(self, download_directory: str = "downloads"):
        """Initialize the File Download Service.
        
        Args:
            download_directory: Directory to store download packages
        """
        self.download_directory = Path(download_directory)
        self.download_directory.mkdir(exist_ok=True)
        self.packages = {}  # Store created packages
        
        # Initialize MIME types
        mimetypes.init()
        
        log_agent_operation(
            "FileDownloadService",
            "initialize",
            f"Initialized with download directory: {self.download_directory}"
        )
    
    async def package_files(
        self,
        stage: PipelineStage,
        files: List[Any],
        format: str = "zip"
    ) -> DownloadPackage:
        """Package files for download with specified format.
        
        Args:
            stage: Pipeline stage the files are from
            files: List of files/artifacts to package
            format: Output format (zip, json, txt, html)
            
        Returns:
            DownloadPackage with download information
        """
        log_agent_operation(
            "FileDownloadService",
            "package_files",
            f"Packaging {len(files)} files from {stage} stage in {format} format"
        )
        
        try:
            # Convert files to FileArtifacts
            artifacts = await self._convert_to_artifacts(files, stage)
            
            # Generate package based on format
            if format.lower() == "zip":
                package = await self._create_zip_package(stage, artifacts)
            elif format.lower() == "json":
                package = await self._create_json_package(stage, artifacts)
            elif format.lower() == "txt":
                package = await self._create_txt_package(stage, artifacts)
            elif format.lower() == "html":
                package = await self._create_html_package(stage, artifacts)
            else:
                raise ValueError(f"Unsupported format: {format}")
            
            # Store package for later retrieval
            self.packages[package.filename] = package
            
            log_agent_operation(
                "FileDownloadService",
                "package_files",
                f"Successfully created package: {package.filename} ({package.size} bytes)"
            )
            
            return package
            
        except Exception as e:
            log_agent_operation(
                "FileDownloadService",
                "package_files",
                f"Error packaging files: {str(e)}"
            )
            raise
    
    async def _convert_to_artifacts(
        self,
        files: List[Any],
        stage: PipelineStage
    ) -> List[FileArtifact]:
        """Convert various file types to FileArtifacts."""
        artifacts = []
        
        for i, file_obj in enumerate(files):
            if isinstance(file_obj, TestCase):
                artifact = FileArtifact(
                    name=f"test_case_{i+1}.json",
                    type="test_case",
                    content=json.dumps(file_obj.model_dump(), indent=2, default=str),
                    stage=stage,
                    metadata={"priority": file_obj.priority, "test_type": file_obj.test_type}
                )
            elif isinstance(file_obj, CucumberFile):
                artifact = FileArtifact(
                    name=f"{file_obj.feature_name.lower().replace(' ', '_')}.feature",
                    type="cucumber_feature",
                    content=file_obj.gherkin_content,
                    stage=stage,
                    metadata={"feature_name": file_obj.feature_name, "scenarios_count": len(file_obj.scenarios)}
                )
            elif isinstance(file_obj, JavaScriptFile):
                artifact = FileArtifact(
                    name=file_obj.filename,
                    type="javascript_test",
                    content=file_obj.code,
                    stage=stage,
                    metadata={"page_objects_count": len(file_obj.page_objects), "helpers_count": len(file_obj.helpers)}
                )
            elif isinstance(file_obj, TestExecutionResult):
                artifact = FileArtifact(
                    name="execution_results.json",
                    type="execution_result",
                    content=json.dumps(file_obj.model_dump(), indent=2, default=str),
                    stage=stage,
                    metadata={
                        "success": file_obj.success,
                        "total_tests": file_obj.total_tests,
                        "passed_tests": file_obj.passed_tests,
                        "failed_tests": file_obj.failed_tests
                    }
                )
            elif isinstance(file_obj, AnalysisResult):
                artifact = FileArtifact(
                    name="requirements_analysis.json",
                    type="analysis_result",
                    content=json.dumps(file_obj.model_dump(), indent=2, default=str),
                    stage=stage,
                    metadata={
                        "requirements_count": file_obj.requirements_count,
                        "complexity_score": file_obj.complexity_score,
                        "estimated_test_cases": file_obj.estimated_test_cases
                    }
                )
            elif isinstance(file_obj, dict):
                # Handle generic dictionary objects
                artifact = FileArtifact(
                    name=f"data_{i+1}.json",
                    type="generic_data",
                    content=json.dumps(file_obj, indent=2, default=str),
                    stage=stage
                )
            else:
                # Handle string content or other types
                artifact = FileArtifact(
                    name=f"file_{i+1}.txt",
                    type="generic_file",
                    content=str(file_obj),
                    stage=stage
                )
            
            artifacts.append(artifact)
        
        return artifacts
    
    async def _create_zip_package(
        self,
        stage: PipelineStage,
        artifacts: List[FileArtifact]
    ) -> DownloadPackage:
        """Create a ZIP package containing all artifacts."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{stage.value}_{timestamp}.zip"
        filepath = self.download_directory / filename
        
        # Create ZIP file
        with zipfile.ZipFile(filepath, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for artifact in artifacts:
                if isinstance(artifact.content, str):
                    zipf.writestr(artifact.name, artifact.content.encode('utf-8'))
                else:
                    zipf.writestr(artifact.name, artifact.content)
            
            # Add metadata file
            metadata = {
                "stage": stage.value,
                "created_at": datetime.now().isoformat(),
                "files": [artifact.to_dict() for artifact in artifacts]
            }
            zipf.writestr("metadata.json", json.dumps(metadata, indent=2))
        
        # Calculate checksum
        checksum = await self._calculate_checksum(filepath)
        
        return DownloadPackage(
            filename=filename,
            format="zip",
            size=filepath.stat().st_size,
            files=[artifact.to_dict() for artifact in artifacts],
            checksum=checksum
        )
    
    async def _create_json_package(
        self,
        stage: PipelineStage,
        artifacts: List[FileArtifact]
    ) -> DownloadPackage:
        """Create a JSON package containing all artifacts."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{stage.value}_{timestamp}.json"
        filepath = self.download_directory / filename
        
        # Create JSON structure
        package_data = {
            "stage": stage.value,
            "created_at": datetime.now().isoformat(),
            "files": []
        }
        
        for artifact in artifacts:
            file_data = artifact.to_dict()
            file_data["content"] = artifact.content
            package_data["files"].append(file_data)
        
        # Write JSON file
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(package_data, f, indent=2, default=str)
        
        # Calculate checksum
        checksum = await self._calculate_checksum(filepath)
        
        return DownloadPackage(
            filename=filename,
            format="json",
            size=filepath.stat().st_size,
            files=[artifact.to_dict() for artifact in artifacts],
            checksum=checksum
        )
    
    async def _create_txt_package(
        self,
        stage: PipelineStage,
        artifacts: List[FileArtifact]
    ) -> DownloadPackage:
        """Create a text package containing all artifacts."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{stage.value}_{timestamp}.txt"
        filepath = self.download_directory / filename
        
        # Create text content
        content_lines = [
            f"E2E Testing Pipeline - {stage.value.title()} Stage",
            f"Generated on: {datetime.now().isoformat()}",
            "=" * 60,
            ""
        ]
        
        for i, artifact in enumerate(artifacts, 1):
            content_lines.extend([
                f"File {i}: {artifact.name}",
                f"Type: {artifact.type}",
                f"Size: {artifact.size} bytes",
                f"Created: {artifact.timestamp.isoformat()}",
                "-" * 40,
                str(artifact.content),
                "",
                "=" * 60,
                ""
            ])
        
        # Write text file
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write('\n'.join(content_lines))
        
        # Calculate checksum
        checksum = await self._calculate_checksum(filepath)
        
        return DownloadPackage(
            filename=filename,
            format="txt",
            size=filepath.stat().st_size,
            files=[artifact.to_dict() for artifact in artifacts],
            checksum=checksum
        )
    
    async def _create_html_package(
        self,
        stage: PipelineStage,
        artifacts: List[FileArtifact]
    ) -> DownloadPackage:
        """Create an HTML package containing all artifacts."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{stage.value}_{timestamp}.html"
        filepath = self.download_directory / filename
        
        # Create HTML content
        html_content = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>E2E Testing Pipeline - {stage.value.title()} Stage</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; background-color: #f5f5f5; }}
        .container {{ max-width: 1200px; margin: 0 auto; background-color: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
        .header {{ background-color: #2c3e50; color: white; padding: 20px; border-radius: 8px; margin-bottom: 20px; }}
        .file-card {{ border: 1px solid #ddd; border-radius: 8px; margin-bottom: 20px; overflow: hidden; }}
        .file-header {{ background-color: #3498db; color: white; padding: 15px; }}
        .file-content {{ padding: 15px; background-color: #f8f9fa; }}
        .metadata {{ background-color: #e9ecef; padding: 10px; font-size: 0.9em; }}
        pre {{ background-color: #f4f4f4; padding: 15px; border-radius: 4px; overflow-x: auto; }}
        .stats {{ display: flex; justify-content: space-around; margin: 20px 0; }}
        .stat {{ text-align: center; }}
        .stat-value {{ font-size: 2em; font-weight: bold; color: #2c3e50; }}
        .stat-label {{ color: #7f8c8d; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>E2E Testing Pipeline - {stage.value.title()} Stage</h1>
            <p>Generated on: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</p>
        </div>
        
        <div class="stats">
            <div class="stat">
                <div class="stat-value">{len(artifacts)}</div>
                <div class="stat-label">Files</div>
            </div>
            <div class="stat">
                <div class="stat-value">{sum(artifact.size for artifact in artifacts)}</div>
                <div class="stat-label">Total Size (bytes)</div>
            </div>
            <div class="stat">
                <div class="stat-value">{len(set(artifact.type for artifact in artifacts))}</div>
                <div class="stat-label">File Types</div>
            </div>
        </div>
"""
        
        # Add file cards
        for i, artifact in enumerate(artifacts, 1):
            html_content += f"""
        <div class="file-card">
            <div class="file-header">
                <h3>File {i}: {artifact.name}</h3>
            </div>
            <div class="metadata">
                <strong>Type:</strong> {artifact.type} | 
                <strong>Size:</strong> {artifact.size} bytes | 
                <strong>Created:</strong> {artifact.timestamp.strftime("%Y-%m-%d %H:%M:%S")}
            </div>
            <div class="file-content">
                <pre>{self._escape_html(str(artifact.content))}</pre>
            </div>
        </div>
"""
        
        html_content += """
    </div>
</body>
</html>
"""
        
        # Write HTML file
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        # Calculate checksum
        checksum = await self._calculate_checksum(filepath)
        
        return DownloadPackage(
            filename=filename,
            format="html",
            size=filepath.stat().st_size,
            files=[artifact.to_dict() for artifact in artifacts],
            checksum=checksum
        )
    
    def _escape_html(self, text: str) -> str:
        """Escape HTML special characters."""
        return (text.replace("&", "&amp;")
                   .replace("<", "&lt;")
                   .replace(">", "&gt;")
                   .replace('"', "&quot;")
                   .replace("'", "&#x27;"))
    
    async def _calculate_checksum(self, filepath: Path) -> str:
        """Calculate SHA-256 checksum of a file."""
        sha256_hash = hashlib.sha256()
        with open(filepath, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                sha256_hash.update(chunk)
        return sha256_hash.hexdigest()
    
    def generate_download_link(self, package: DownloadPackage) -> str:
        """Generate download link for a package.
        
        Args:
            package: DownloadPackage to generate link for
            
        Returns:
            Download URL/path
        """
        log_agent_operation(
            "FileDownloadService",
            "generate_download_link",
            f"Generated download link for {package.filename}"
        )
        
        # In a real implementation, this would generate a proper URL
        # For now, return the file path
        return f"/downloads/{package.filename}"
    
    def validate_file_integrity(self, files: List[Any]) -> bool:
        """Validate file integrity and security checks.
        
        Args:
            files: List of files to validate
            
        Returns:
            True if all files are valid and safe
        """
        log_agent_operation(
            "FileDownloadService",
            "validate_file_integrity",
            f"Validating integrity of {len(files)} files"
        )
        
        try:
            for file_obj in files:
                # Check file size (max 100MB per file)
                if hasattr(file_obj, 'content'):
                    content = file_obj.content
                elif isinstance(file_obj, str):
                    content = file_obj
                else:
                    content = str(file_obj)
                
                if len(content) > 100 * 1024 * 1024:  # 100MB
                    log_agent_operation(
                        "FileDownloadService",
                        "validate_file_integrity",
                        f"File too large: {len(content)} bytes"
                    )
                    return False
                
                # Check for potentially malicious content
                if self._contains_malicious_content(content):
                    log_agent_operation(
                        "FileDownloadService",
                        "validate_file_integrity",
                        "Potentially malicious content detected"
                    )
                    return False
            
            return True
            
        except Exception as e:
            log_agent_operation(
                "FileDownloadService",
                "validate_file_integrity",
                f"Validation error: {str(e)}"
            )
            return False
    
    def _contains_malicious_content(self, content: str) -> bool:
        """Check for potentially malicious content."""
        # Simple checks for common malicious patterns
        malicious_patterns = [
            "<script",
            "javascript:",
            "eval(",
            "exec(",
            "system(",
            "shell_exec(",
            "passthru(",
            "file_get_contents(",
            "file_put_contents(",
            "fopen(",
            "fwrite("
        ]
        
        content_lower = content.lower()
        return any(pattern in content_lower for pattern in malicious_patterns)
    
    def get_package(self, filename: str) -> Optional[DownloadPackage]:
        """Get a package by filename.
        
        Args:
            filename: Name of the package file
            
        Returns:
            DownloadPackage if found, None otherwise
        """
        return self.packages.get(filename)
    
    def list_packages(self) -> List[DownloadPackage]:
        """List all available packages.
        
        Returns:
            List of all DownloadPackage objects
        """
        return list(self.packages.values())
    
    def get_mime_type(self, filename: str) -> str:
        """Get MIME type for a filename.
        
        Args:
            filename: Name of the file
            
        Returns:
            MIME type string
        """
        mime_type, _ = mimetypes.guess_type(filename)
        return mime_type or "application/octet-stream"
    
    def cleanup_old_packages(self, max_age_hours: int = 24) -> int:
        """Clean up old packages.
        
        Args:
            max_age_hours: Maximum age in hours before cleanup
            
        Returns:
            Number of packages cleaned up
        """
        current_time = datetime.now()
        cleaned_count = 0
        
        packages_to_remove = []
        for filename, package in self.packages.items():
            age_hours = (current_time - package.created_at).total_seconds() / 3600
            if age_hours > max_age_hours:
                packages_to_remove.append(filename)
                # Remove file from disk
                filepath = self.download_directory / filename
                if filepath.exists():
                    filepath.unlink()
                cleaned_count += 1
        
        # Remove from memory
        for filename in packages_to_remove:
            del self.packages[filename]
        
        log_agent_operation(
            "FileDownloadService",
            "cleanup_old_packages",
            f"Cleaned up {cleaned_count} old packages"
        )
        
        return cleaned_count
    
    def get_download_stats(self) -> Dict[str, Any]:
        """Get download statistics.
        
        Returns:
            Dictionary with download statistics
        """
        total_packages = len(self.packages)
        total_size = sum(package.size for package in self.packages.values())
        total_downloads = sum(package.download_count for package in self.packages.values())
        
        formats = {}
        for package in self.packages.values():
            formats[package.format] = formats.get(package.format, 0) + 1
        
        return {
            "total_packages": total_packages,
            "total_size_bytes": total_size,
            "total_downloads": total_downloads,
            "formats": formats,
            "average_package_size": total_size / total_packages if total_packages > 0 else 0
        }

    async def get_stage_file(self, execution_id: str, stage: str) -> Optional[str]:
        """Get a specific stage file for download.
        
        Args:
            execution_id: The pipeline execution ID
            stage: The stage name (requirements, test_cases, gherkin, javascript, results)
            
        Returns:
            Path to the generated file or None if not found
        """
        try:
            # Import here to avoid circular imports
            from ..api.routers.pipeline import pipeline_executions
            
            if execution_id not in pipeline_executions:
                log_agent_operation(
                    "FileDownloadService",
                    "get_stage_file",
                    f"Execution {execution_id} not found"
                )
                return None
            
            execution = pipeline_executions[execution_id]
            if not execution.get("result"):
                log_agent_operation(
                    "FileDownloadService",
                    "get_stage_file",
                    f"No results found for execution {execution_id}"
                )
                return None
            
            # Create stage-specific file
            stage_filename = f"{stage}_{execution_id}"
            
            if stage == "requirements":
                stage_filename += ".txt"
                file_path = self.download_directory / stage_filename
                
                # Find requirements stage result or use original requirements
                content = None
                for stage_result in execution["result"].stages:
                    stage_name = stage_result.stage.value if hasattr(stage_result.stage, 'value') else str(stage_result.stage)
                    if stage_name in ["requirements-analysis", "user_input"]:
                        content = getattr(stage_result.output, 'analysis_text', str(stage_result.output))
                        break
                
                # If no stage result found, use original requirements
                if not content:
                    content = execution.get("requirements", "No requirements available")
                    content = f"# Requirements Analysis\n\n{content}"
                
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(content)
                log_agent_operation(
                    "FileDownloadService",
                    "get_stage_file",
                    f"Created requirements file: {file_path}"
                )
                return str(file_path)
            
            elif stage == "test_cases":
                stage_filename += ".txt"
                file_path = self.download_directory / stage_filename
                
                # Find test cases stage result or current stage data
                test_cases_found = False
                
                # First try to find completed stage result
                if execution.get("result") and hasattr(execution["result"], 'stages'):
                    for stage_result in execution["result"].stages:
                        stage_name = stage_result.stage.value if hasattr(stage_result.stage, 'value') else str(stage_result.stage)
                        if stage_name == "test-cases":
                            content = self._format_test_cases_as_text(stage_result.output)
                            with open(file_path, 'w', encoding='utf-8') as f:
                                f.write(content)
                            log_agent_operation(
                                "FileDownloadService",
                                "get_stage_file",
                                f"Created test cases file from completed stage: {file_path}"
                            )
                            test_cases_found = True
                            return str(file_path)
                
                # If not found in completed stages, check current stage data (for human-in-the-loop)
                if not test_cases_found and execution.get("current_stage_data"):
                    current_data = execution["current_stage_data"]
                    log_agent_operation(
                        "FileDownloadService",
                        "get_stage_file",
                        f"Checking current stage data for test_cases. Available keys: {list(current_data.keys())}"
                    )
                    if "test_cases" in current_data:
                        test_cases_data = current_data["test_cases"]
                        if "test_cases" in test_cases_data:
                            content = self._format_test_cases_as_text(test_cases_data["test_cases"])
                        else:
                            content = self._format_test_cases_as_text(test_cases_data)
                        with open(file_path, 'w', encoding='utf-8') as f:
                            f.write(content)
                        log_agent_operation(
                            "FileDownloadService",
                            "get_stage_file",
                            f"Created test cases file from current stage data: {file_path}"
                        )
                        return str(file_path)
                
                # If still not found, create a placeholder
                if not test_cases_found:
                    content = "# Test Cases\n\nTest cases are being generated. Please wait for the stage to complete."
                    with open(file_path, 'w', encoding='utf-8') as f:
                        f.write(content)
                    log_agent_operation(
                        "FileDownloadService",
                        "get_stage_file",
                        f"Created placeholder test cases file: {file_path}"
                    )
                    return str(file_path)
            
            elif stage == "gherkin":
                stage_filename += ".feature"
                file_path = self.download_directory / stage_filename
                
                # Find gherkin stage result
                for stage_result in execution["result"].stages:
                    stage_name = stage_result.stage.value if hasattr(stage_result.stage, 'value') else str(stage_result.stage)
                    if stage_name == "cucumber-files":
                        if isinstance(stage_result.output, list) and stage_result.output:
                            content = getattr(stage_result.output[0], 'gherkin_content', str(stage_result.output[0]))
                        else:
                            content = getattr(stage_result.output, 'gherkin_content', str(stage_result.output))
                        with open(file_path, 'w', encoding='utf-8') as f:
                            f.write(content)
                        log_agent_operation(
                            "FileDownloadService",
                            "get_stage_file",
                            f"Created gherkin file: {file_path}"
                        )
                        return str(file_path)
            
            elif stage == "javascript":
                stage_filename += ".zip"
                file_path = self.download_directory / stage_filename
                
                # Find javascript stage result
                for stage_result in execution["result"].stages:
                    stage_name = stage_result.stage.value if hasattr(stage_result.stage, 'value') else str(stage_result.stage)
                    if stage_name == "javascript-files":
                        with zipfile.ZipFile(file_path, 'w', zipfile.ZIP_DEFLATED) as zip_file:
                            # Add package.json
                            package_json = {
                                "name": "playwright-tests",
                                "version": "1.0.0",
                                "scripts": {"test": "npx playwright test"},
                                "devDependencies": {"@playwright/test": "^1.40.0"}
                            }
                            zip_file.writestr("package.json", json.dumps(package_json, indent=2))
                            
                            # Add JavaScript files
                            if isinstance(stage_result.output, list):
                                for js_file in stage_result.output:
                                    filename = getattr(js_file, 'filename', 'test.spec.js')
                                    content = getattr(js_file, 'code', str(js_file))
                                    zip_file.writestr(filename, content)
                            else:
                                filename = getattr(stage_result.output, 'filename', 'test.spec.js')
                                content = getattr(stage_result.output, 'code', str(stage_result.output))
                                zip_file.writestr(filename, content)
                        log_agent_operation(
                            "FileDownloadService",
                            "get_stage_file",
                            f"Created javascript zip: {file_path}"
                        )
                        return str(file_path)
            
            elif stage == "results":
                stage_filename += ".zip"
                file_path = self.download_directory / stage_filename
                
                # Find results stage result
                for stage_result in execution["result"].stages:
                    stage_name = stage_result.stage.value if hasattr(stage_result.stage, 'value') else str(stage_result.stage)
                    if stage_name == "execution":
                        with zipfile.ZipFile(file_path, 'w', zipfile.ZIP_DEFLATED) as zip_file:
                            # Add results JSON
                            results_data = stage_result.output.__dict__ if hasattr(stage_result.output, '__dict__') else stage_result.output
                            zip_file.writestr("test-results.json", json.dumps(results_data, indent=2, default=str))
                            
                            # Add HTML report
                            html_report = self._generate_html_report(stage_result.output)
                            zip_file.writestr("test-results.html", html_report)
                        log_agent_operation(
                            "FileDownloadService",
                            "get_stage_file",
                            f"Created results zip: {file_path}"
                        )
                        return str(file_path)
            
            log_agent_operation(
                "FileDownloadService",
                "get_stage_file",
                f"No matching stage found for {stage} in execution {execution_id}"
            )
            return None
            
        except Exception as e:
            log_agent_operation(
                "FileDownloadService",
                "get_stage_file",
                f"Error creating stage file: {str(e)}"
            )
            return None

    def _format_test_cases_as_text(self, test_cases) -> str:
        """Format test cases as human-readable text."""
        content = "# Test Cases\n\n"
        
        if isinstance(test_cases, list):
            for i, tc in enumerate(test_cases, 1):
                content += f"## Test Case {i}: {getattr(tc, 'title', f'Test Case {i}')}\n"
                content += f"**Description:** {getattr(tc, 'description', 'N/A')}\n"
                content += f"**Priority:** {getattr(tc, 'priority', 'medium')}\n"
                content += f"**Type:** {getattr(tc, 'test_type', 'positive')}\n\n"
                
                steps = getattr(tc, 'steps', [])
                if steps:
                    content += "**Steps:**\n"
                    for j, step in enumerate(steps, 1):
                        if isinstance(step, dict):
                            content += f"{j}. {step.get('action', step.get('description', str(step)))}\n"
                        else:
                            content += f"{j}. {getattr(step, 'action', getattr(step, 'description', str(step)))}\n"
                
                expected = getattr(tc, 'expected_results', getattr(tc, 'expected_result', []))
                if expected:
                    content += f"\n**Expected Result:** {expected if isinstance(expected, str) else expected[0] if expected else 'N/A'}\n"
                
                content += "\n" + "-"*50 + "\n\n"
        else:
            content += str(test_cases)
        
        return content

    def _get_enhanced_css(self) -> str:
        """Get enhanced CSS styling for Playwright-style report."""
        return """
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: #f8fafc;
            color: #1e293b;
            line-height: 1.6;
        }
        
        .container {
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
        }
        
        .header {
            text-align: center;
            margin-bottom: 30px;
            padding: 20px;
            background: white;
            border-radius: 12px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }
        
        .header h1 {
            font-size: 2.5rem;
            margin-bottom: 10px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }
        
        .execution-info {
            display: flex;
            justify-content: center;
            gap: 20px;
            font-size: 0.9rem;
            color: #64748b;
        }
        
        .summary-dashboard {
            margin-bottom: 30px;
        }
        
        .summary-card {
            background: white;
            border-radius: 12px;
            padding: 25px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
            border-left: 4px solid #10b981;
        }
        
        .summary-card.failure {
            border-left-color: #ef4444;
        }
        
        .summary-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 20px;
        }
        
        .status-badge {
            padding: 8px 16px;
            border-radius: 20px;
            font-weight: 600;
            font-size: 0.9rem;
        }
        
        .status-badge.passed {
            background: #dcfce7;
            color: #166534;
        }
        
        .status-badge.failed {
            background: #fecaca;
            color: #991b1b;
        }
        
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
            gap: 20px;
            margin-bottom: 20px;
        }
        
        .stat-item {
            text-align: center;
            padding: 15px;
            border-radius: 8px;
            background: #f8fafc;
        }
        
        .stat-item.passed {
            background: #f0fdf4;
            color: #166534;
        }
        
        .stat-item.failed {
            background: #fef2f2;
            color: #991b1b;
        }
        
        .stat-item.skipped {
            background: #fffbeb;
            color: #92400e;
        }
        
        .stat-number {
            font-size: 2rem;
            font-weight: 700;
            margin-bottom: 5px;
        }
        
        .stat-label {
            font-size: 0.9rem;
            opacity: 0.8;
        }
        
        .progress-bar {
            position: relative;
            height: 8px;
            background: #e2e8f0;
            border-radius: 4px;
            overflow: hidden;
        }
        
        .progress-fill {
            height: 100%;
            background: linear-gradient(90deg, #10b981, #059669);
            transition: width 0.3s ease;
        }
        
        .progress-text {
            position: absolute;
            top: -25px;
            right: 0;
            font-size: 0.9rem;
            font-weight: 600;
            color: #374151;
        }
        
        .filters {
            display: flex;
            gap: 10px;
            margin-bottom: 20px;
            flex-wrap: wrap;
        }
        
        .filter-btn {
            padding: 8px 16px;
            border: 2px solid #e2e8f0;
            background: white;
            border-radius: 6px;
            cursor: pointer;
            font-weight: 500;
            transition: all 0.2s;
        }
        
        .filter-btn:hover {
            border-color: #667eea;
            color: #667eea;
        }
        
        .filter-btn.active {
            background: #667eea;
            border-color: #667eea;
            color: white;
        }
        
        .test-item {
            background: white;
            border-radius: 8px;
            margin-bottom: 15px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
            overflow: hidden;
        }
        
        .test-header {
            padding: 15px 20px;
            cursor: pointer;
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-left: 4px solid #10b981;
        }
        
        .test-header.failed {
            border-left-color: #ef4444;
        }
        
        .test-header.skipped {
            border-left-color: #f59e0b;
        }
        
        .test-title {
            font-weight: 600;
            font-size: 1.1rem;
        }
        
        .test-status {
            display: flex;
            align-items: center;
            gap: 10px;
        }
        
        .status-icon {
            font-size: 1.2rem;
        }
        
        .test-duration {
            font-size: 0.9rem;
            color: #64748b;
        }
        
        .test-details {
            padding: 20px;
            border-top: 1px solid #e2e8f0;
            background: #f8fafc;
            display: none;
        }
        
        .test-details.expanded {
            display: block;
        }
        
        .error-section {
            background: #fef2f2;
            border: 1px solid #fecaca;
            border-radius: 6px;
            padding: 15px;
            margin-bottom: 15px;
        }
        
        .error-title {
            font-weight: 600;
            color: #991b1b;
            margin-bottom: 10px;
        }
        
        .error-message {
            font-family: 'Monaco', 'Menlo', monospace;
            font-size: 0.9rem;
            white-space: pre-wrap;
            color: #7f1d1d;
        }
        
        .screenshot-gallery {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
            gap: 15px;
            margin-top: 15px;
        }
        
        .screenshot-item {
            border: 1px solid #e2e8f0;
            border-radius: 6px;
            overflow: hidden;
        }
        
        .screenshot-item img {
            width: 100%;
            height: auto;
            display: block;
        }
        
        .screenshot-caption {
            padding: 10px;
            background: #f8fafc;
            font-size: 0.9rem;
            color: #64748b;
        }
        
        .console-section {
            margin-top: 30px;
            background: white;
            border-radius: 8px;
            overflow: hidden;
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
        }
        
        .console-header {
            padding: 15px 20px;
            background: #1e293b;
            color: white;
            font-weight: 600;
        }
        
        .console-content {
            padding: 20px;
            background: #0f172a;
            color: #e2e8f0;
            font-family: 'Monaco', 'Menlo', monospace;
            font-size: 0.9rem;
            max-height: 400px;
            overflow-y: auto;
            white-space: pre-wrap;
        }
        
        .steps-section, .video-section, .screenshot-section {
            margin-top: 20px;
        }
        
        .steps-section h4, .video-section h4, .screenshot-section h4 {
            margin-bottom: 15px;
            color: #374151;
            font-size: 1.1rem;
        }
        
        .steps-list {
            background: white;
            border-radius: 6px;
            padding: 15px;
            border: 1px solid #e2e8f0;
        }
        
        .step-item {
            display: flex;
            align-items: center;
            gap: 10px;
            padding: 8px 0;
            border-bottom: 1px solid #f1f5f9;
        }
        
        .step-item:last-child {
            border-bottom: none;
        }
        
        .step-item.failed {
            background: #fef2f2;
            margin: 0 -10px;
            padding: 8px 10px;
            border-radius: 4px;
        }
        
        .step-icon {
            font-size: 1rem;
        }
        
        .step-text {
            flex: 1;
            font-size: 0.95rem;
        }
        
        .video-gallery {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(400px, 1fr));
            gap: 20px;
            margin-top: 15px;
        }
        
        .video-item {
            border: 1px solid #e2e8f0;
            border-radius: 6px;
            overflow: hidden;
        }
        
        .video-caption {
            padding: 10px;
            background: #f8fafc;
            font-size: 0.9rem;
            color: #64748b;
        }
        
        .no-tests {
            text-align: center;
            padding: 40px;
            color: #64748b;
            font-style: italic;
        }
        
        .test-summary-section {
            background: white;
            border-radius: 8px;
            padding: 30px;
            margin-bottom: 20px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
            border-left: 4px solid #3b82f6;
        }
        
        .summary-message h3 {
            color: #1e293b;
            margin-bottom: 15px;
            font-size: 1.3rem;
        }
        
        .summary-message p {
            color: #475569;
            margin-bottom: 15px;
            line-height: 1.6;
        }
        
        .summary-message ul {
            color: #64748b;
            margin: 15px 0;
            padding-left: 20px;
        }
        
        .summary-message li {
            margin-bottom: 8px;
            line-height: 1.5;
        }
        
        .summary-message strong {
            color: #1e293b;
        }
        
        .execution-detail-section {
            background: white;
            border-radius: 8px;
            padding: 20px;
            margin-bottom: 15px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
            border-left: 4px solid #10b981;
        }
        
        .execution-detail-section h4 {
            color: #1e293b;
            margin-bottom: 15px;
            font-size: 1.1rem;
        }
        
        .test-files-list, .config-list {
            margin: 0;
            padding-left: 20px;
            color: #475569;
        }
        
        .test-files-list li, .config-list li {
            margin-bottom: 8px;
            line-height: 1.5;
            font-family: 'Monaco', 'Menlo', monospace;
            font-size: 0.9rem;
        }
        
        .config-list li {
            font-family: inherit;
            font-size: 1rem;
        }
        
        .footer {
            text-align: center;
            margin-top: 40px;
            padding: 20px;
            color: #64748b;
            font-size: 0.9rem;
        }
        
        @media (max-width: 768px) {
            .container {
                padding: 10px;
            }
            
            .header h1 {
                font-size: 2rem;
            }
            
            .execution-info {
                flex-direction: column;
                gap: 5px;
            }
            
            .stats-grid {
                grid-template-columns: repeat(2, 1fr);
            }
        }
        """

    def _get_interactive_javascript(self) -> str:
        """Get interactive JavaScript for the report."""
        return """
        function filterTests(type) {
            const testItems = document.querySelectorAll('.test-item');
            const filterBtns = document.querySelectorAll('.filter-btn');
            
            // Update active filter button
            filterBtns.forEach(btn => btn.classList.remove('active'));
            event.target.classList.add('active');
            
            // Filter test items
            testItems.forEach(item => {
                const status = item.dataset.status;
                if (type === 'all' || status === type) {
                    item.style.display = 'block';
                } else {
                    item.style.display = 'none';
                }
            });
        }
        
        function toggleTestDetails(element) {
            const details = element.nextElementSibling;
            const isExpanded = details.classList.contains('expanded');
            
            if (isExpanded) {
                details.classList.remove('expanded');
                element.querySelector('.expand-icon').textContent = '▶';
            } else {
                details.classList.add('expanded');
                element.querySelector('.expand-icon').textContent = '▼';
            }
        }
        
        // Auto-expand failed tests
        document.addEventListener('DOMContentLoaded', function() {
            const failedTests = document.querySelectorAll('.test-header.failed');
            failedTests.forEach(header => {
                toggleTestDetails(header);
            });
        });
        
        // Add click handlers to test headers
        document.querySelectorAll('.test-header').forEach(header => {
            header.addEventListener('click', () => toggleTestDetails(header));
        });
        """

    def _generate_test_sections(self, test_results, failed_test_details) -> str:
        """Generate individual test result sections."""
        sections = []
        
        # If we have basic execution data but no detailed test results, create summary sections
        if not test_results and not failed_test_details:
            # Try to extract basic info from stdout/stderr or create generic sections
            return self._generate_generic_test_sections()
        
        # Process regular test results
        for i, test in enumerate(test_results):
            status = test.get('status', 'unknown')
            title = test.get('title', f'Test {i+1}')
            duration = test.get('duration', 0)
            error = test.get('error', '')
            
            status_icon = {
                'passed': '✅',
                'failed': '❌',
                'skipped': '⏭️'
            }.get(status, '❓')
            
            sections.append(f"""
            <div class="test-item" data-status="{status}">
                <div class="test-header {status}" onclick="toggleTestDetails(this)">
                    <div class="test-title">{title}</div>
                    <div class="test-status">
                        <span class="status-icon">{status_icon}</span>
                        <span class="test-duration">{duration:.2f}s</span>
                        <span class="expand-icon">▶</span>
                    </div>
                </div>
                <div class="test-details">
                    {self._generate_test_detail_content(test, error)}
                </div>
            </div>
            """)
        
        # Process failed test details
        for i, failed_test in enumerate(failed_test_details):
            title = failed_test.get('title', f'Failed Test {i+1}')
            error = failed_test.get('error', 'Unknown error')
            
            sections.append(f"""
            <div class="test-item" data-status="failed">
                <div class="test-header failed" onclick="toggleTestDetails(this)">
                    <div class="test-title">{title}</div>
                    <div class="test-status">
                        <span class="status-icon">❌</span>
                        <span class="expand-icon">▶</span>
                    </div>
                </div>
                <div class="test-details">
                    {self._generate_test_detail_content(failed_test, error)}
                </div>
            </div>
            """)
        
        return ''.join(sections) if sections else self._generate_generic_test_sections()

    def _generate_generic_test_sections(self) -> str:
        """Generate generic test sections when detailed results aren't available."""
        return """
        <div class="test-summary-section">
            <div class="summary-message">
                <h3>📊 Test Execution Summary</h3>
                <p>Detailed individual test results are not available, but you can see the overall execution summary above and console output below.</p>
                <p>This typically happens when:</p>
                <ul>
                    <li>Tests were executed but detailed reporting wasn't enabled</li>
                    <li>The test framework didn't provide individual test breakdowns</li>
                    <li>Tests completed successfully but without detailed step information</li>
                </ul>
                <p><strong>Tip:</strong> Check the console output section below for detailed execution logs and any error messages.</p>
            </div>
        </div>
        """

    def _generate_test_detail_content(self, test_data, error_message) -> str:
        """Generate detailed content for a test result."""
        content = []
        
        # Add error section if there's an error
        if error_message:
            content.append(f"""
            <div class="error-section">
                <div class="error-title">❌ Error Details</div>
                <div class="error-message">{error_message}</div>
            </div>
            """)
        
        # Add screenshot gallery with actual screenshot data
        screenshots = test_data.get('screenshots', [])
        if screenshots:
            screenshot_items = []
            for i, screenshot in enumerate(screenshots):
                # Try to load screenshot data if path is provided
                screenshot_data = self._load_screenshot_data(screenshot)
                if screenshot_data:
                    screenshot_items.append(f"""
                    <div class="screenshot-item">
                        <img src="data:{screenshot.get('contentType', 'image/png')};base64,{screenshot_data}" alt="Screenshot {i+1}" />
                        <div class="screenshot-caption">{screenshot.get('name', f'Screenshot {i+1}')}</div>
                    </div>
                    """)
                else:
                    # Fallback for when screenshot file is not accessible
                    screenshot_items.append(f"""
                    <div class="screenshot-item">
                        <div class="screenshot-placeholder">
                            <div class="placeholder-icon">📷</div>
                            <div class="placeholder-text">Screenshot not available</div>
                            <div class="placeholder-path">{screenshot.get('path', 'Unknown path')}</div>
                        </div>
                        <div class="screenshot-caption">{screenshot.get('name', f'Screenshot {i+1}')}</div>
                    </div>
                    """)
            
            content.append(f"""
            <div class="screenshot-section">
                <h4>📸 Screenshots ({len(screenshots)})</h4>
                <div class="screenshot-gallery">
                    {''.join(screenshot_items)}
                </div>
            </div>
            """)
        
        # Add video section with actual video files
        videos = test_data.get('videos', [])
        if videos:
            video_items = []
            for i, video in enumerate(videos):
                video_path = video.get('path', '')
                if video_path and os.path.exists(video_path):
                    video_items.append(f"""
                    <div class="video-item">
                        <video controls width="100%" preload="metadata">
                            <source src="file://{video_path}" type="{video.get('contentType', 'video/webm')}">
                            Your browser does not support the video tag.
                        </video>
                        <div class="video-caption">{video.get('name', f'Video {i+1}')}</div>
                    </div>
                    """)
                else:
                    # Fallback for when video file is not accessible
                    video_items.append(f"""
                    <div class="video-item">
                        <div class="video-placeholder">
                            <div class="placeholder-icon">🎥</div>
                            <div class="placeholder-text">Video not available</div>
                            <div class="placeholder-path">{video_path}</div>
                        </div>
                        <div class="video-caption">{video.get('name', f'Video {i+1}')}</div>
                    </div>
                    """)
            
            content.append(f"""
            <div class="video-section">
                <h4>🎥 Videos ({len(videos)})</h4>
                <div class="video-gallery">
                    {''.join(video_items)}
                </div>
            </div>
            """)
        
        # Add test steps if available
        steps = test_data.get('steps', [])
        if steps:
            step_items = []
            for i, step in enumerate(steps):
                step_status = step.get('status', 'unknown')
                step_icon = '✅' if step_status == 'passed' else '❌' if step_status == 'failed' else '⏭️'
                step_items.append(f"""
                <div class="step-item {step_status}">
                    <span class="step-icon">{step_icon}</span>
                    <span class="step-text">{step.get('title', f'Step {i+1}')}</span>
                </div>
                """)
            
            content.append(f"""
            <div class="steps-section">
                <h4>📋 Test Steps</h4>
                <div class="steps-list">
                    {''.join(step_items)}
                </div>
            </div>
            """)
        
        return ''.join(content) if content else '<p>No additional details available.</p>'

    def _generate_console_output_section(self, stdout, stderr) -> str:
        """Generate console output section."""
        if not stdout and not stderr:
            return ''
        
        console_content = []
        
        if stdout:
            # Try to extract useful information from stdout
            formatted_stdout = self._format_console_output(stdout, "STDOUT")
            console_content.append(formatted_stdout)
            
        if stderr:
            # Format stderr with error highlighting
            formatted_stderr = self._format_console_output(stderr, "STDERR")
            console_content.append(formatted_stderr)
        
        return f"""
        <div class="console-section">
            <div class="console-header">
                🖥️ Console Output & Execution Logs
            </div>
            <div class="console-content">{chr(10).join(console_content)}</div>
        </div>
        """

    def _format_console_output(self, output, output_type) -> str:
        """Format console output for better readability."""
        if not output:
            return ""
        
        # Add section header
        formatted = f"=== {output_type} ===\n"
        
        # Clean up the output
        lines = output.strip().split('\n')
        formatted_lines = []
        
        for line in lines:
            line = line.strip()
            if line:
                # Highlight important information
                if any(keyword in line.lower() for keyword in ['error', 'failed', 'exception']):
                    formatted_lines.append(f"❌ {line}")
                elif any(keyword in line.lower() for keyword in ['passed', 'success', 'ok']):
                    formatted_lines.append(f"✅ {line}")
                elif any(keyword in line.lower() for keyword in ['warning', 'warn']):
                    formatted_lines.append(f"⚠️  {line}")
                elif line.startswith('{') or line.startswith('['):
                    # Format JSON-like content
                    formatted_lines.append(f"📄 {line}")
                else:
                    formatted_lines.append(f"   {line}")
        
        formatted += '\n'.join(formatted_lines)
        return formatted

    def _extract_execution_details(self, stdout, stderr) -> str:
        """Extract and format execution details from console output."""
        if not stdout and not stderr:
            return ""
        
        details = []
        
        # Try to extract test file information
        if stdout:
            lines = stdout.split('\n')
            test_files = []
            for line in lines:
                if '.spec.js' in line or '.test.js' in line:
                    test_files.append(line.strip())
            
            if test_files:
                details.append(f"""
                <div class="execution-detail-section">
                    <h4>📁 Test Files Executed</h4>
                    <ul class="test-files-list">
                        {''.join([f'<li>{file}</li>' for file in test_files[:10]])}
                        {f'<li><em>... and {len(test_files) - 10} more files</em></li>' if len(test_files) > 10 else ''}
                    </ul>
                </div>
                """)
        
        # Extract configuration information
        config_info = self._extract_config_info(stdout)
        if config_info:
            details.append(config_info)
        
        return ''.join(details)

    def _extract_config_info(self, stdout) -> str:
        """Extract configuration information from stdout."""
        if not stdout:
            return ""
        
        config_details = []
        
        # Look for configuration patterns in stdout
        if 'headless' in stdout.lower():
            config_details.append("🖥️ Headless mode detected")
        if 'chromium' in stdout.lower():
            config_details.append("🌐 Browser: Chromium")
        if 'firefox' in stdout.lower():
            config_details.append("🦊 Browser: Firefox")
        if 'webkit' in stdout.lower():
            config_details.append("🍎 Browser: WebKit")
        
        if config_details:
            return f"""
            <div class="execution-detail-section">
                <h4>⚙️ Execution Configuration</h4>
                <ul class="config-list">
                    {''.join([f'<li>{detail}</li>' for detail in config_details])}
                </ul>
            </div>
            """
        
        return ""

    def _generate_html_report(self, execution_result) -> str:
        """Generate enhanced Playwright-style HTML report with screenshots and videos."""
        
        # Extract data safely
        success = getattr(execution_result, 'success', False)
        total_tests = getattr(execution_result, 'total_tests', 0)
        passed_tests = getattr(execution_result, 'passed_tests', 0)
        failed_tests = getattr(execution_result, 'failed_tests', 0)
        skipped_tests = getattr(execution_result, 'skipped_tests', 0)
        execution_time = getattr(execution_result, 'execution_time', 0)
        test_results = getattr(execution_result, 'test_results', [])
        failed_test_details = getattr(execution_result, 'failed_test_details', [])
        stdout = getattr(execution_result, 'stdout', '')
        stderr = getattr(execution_result, 'stderr', '')
        executed_at = getattr(execution_result, 'executed_at', 'Unknown')
        
        # Calculate pass rate
        pass_rate = (passed_tests / total_tests * 100) if total_tests > 0 else 0
        
        # Generate individual test sections
        test_sections = self._generate_test_sections(test_results, failed_test_details)
        
        # Try to extract additional info from stdout if available
        execution_details = self._extract_execution_details(stdout, stderr)
        
        return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Playwright Test Results</title>
    <style>
        {self._get_enhanced_css()}
    </style>
</head>
<body>
    <div class="container">
        <header class="header">
            <h1>🎭 Playwright Test Results</h1>
            <div class="execution-info">
                <span class="timestamp">Executed: {executed_at}</span>
                <span class="duration">Duration: {execution_time:.2f}s</span>
            </div>
        </header>

        <div class="summary-dashboard">
            <div class="summary-card {'success' if success else 'failure'}">
                <div class="summary-header">
                    <h2>Test Summary</h2>
                    <div class="status-badge {'passed' if success else 'failed'}">
                        {'✅ PASSED' if success else '❌ FAILED'}
                    </div>
                </div>
                
                <div class="stats-grid">
                    <div class="stat-item">
                        <div class="stat-number">{total_tests}</div>
                        <div class="stat-label">Total Tests</div>
                    </div>
                    <div class="stat-item passed">
                        <div class="stat-number">{passed_tests}</div>
                        <div class="stat-label">Passed</div>
                    </div>
                    <div class="stat-item failed">
                        <div class="stat-number">{failed_tests}</div>
                        <div class="stat-label">Failed</div>
                    </div>
                    <div class="stat-item skipped">
                        <div class="stat-number">{skipped_tests}</div>
                        <div class="stat-label">Skipped</div>
                    </div>
                </div>
                
                <div class="progress-bar">
                    <div class="progress-fill" style="width: {pass_rate}%"></div>
                    <span class="progress-text">{pass_rate:.1f}% Pass Rate</span>
                </div>
            </div>
        </div>

        <div class="filters">
            <button class="filter-btn active" onclick="filterTests('all')">All Tests</button>
            <button class="filter-btn" onclick="filterTests('passed')">Passed ({passed_tests})</button>
            <button class="filter-btn" onclick="filterTests('failed')">Failed ({failed_tests})</button>
            {f'<button class="filter-btn" onclick="filterTests(\'skipped\')">Skipped ({skipped_tests})</button>' if skipped_tests > 0 else ''}
        </div>

        <div class="test-results">
            {test_sections}
        </div>
        
        {execution_details}

        {self._generate_console_output_section(stdout, stderr)}
        
        <footer class="footer">
            <p>Generated by E2E Testing Pipeline • Powered by Playwright</p>
        </footer>
    </div>

    <script>
        {self._get_interactive_javascript()}
    </script>
</body>
</html>"""
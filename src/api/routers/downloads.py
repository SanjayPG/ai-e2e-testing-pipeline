"""File download endpoints."""

import os
from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, HTTPException, Query, Depends, UploadFile, File, Form
from fastapi.responses import FileResponse, StreamingResponse, Response
from pydantic import BaseModel
from pathlib import Path
import json
import zipfile
from io import BytesIO

from ...core.models import PipelineStage
from ...services.file_download_service import FileDownloadService, DownloadPackage
from ...agents.logging_config import log_agent_operation

router = APIRouter()


class DownloadRequest(BaseModel):
    """Request model for file downloads."""
    execution_id: str
    stage: PipelineStage
    format: str = "zip"  # zip, json, txt, html


class DownloadResponse(BaseModel):
    """Response model for download operations."""
    download_url: str
    filename: str
    format: str
    size: int
    checksum: str
    created_at: str


class DownloadStatsResponse(BaseModel):
    """Response model for download statistics."""
    total_packages: int
    total_size_bytes: int
    total_downloads: int
    formats: dict
    average_package_size: float


async def get_file_download_service() -> FileDownloadService:
    """Dependency to get file download service instance."""
    return FileDownloadService()


def _generate_enhanced_html_report(output, execution_id: str) -> str:
    """Generate a professional HTML report using comprehensive script approach."""
    import json
    import os
    from datetime import datetime
    import base64
    from pathlib import Path
    
    def load_json_from_output(output_data):
        """Extract JSON data from output object or try to find JSON files."""
        # First try to get data from the output object
        if hasattr(output_data, '__dict__'):
            # Try to find JSON data in the output
            stdout = getattr(output_data, 'stdout', '')
            if stdout and '{' in stdout:
                try:
                    # Try to extract JSON from stdout
                    json_start = stdout.find('{')
                    json_end = stdout.rfind('}') + 1
                    if json_start >= 0 and json_end > json_start:
                        return json.loads(stdout[json_start:json_end])
                except:
                    pass
        
        # Try to find JSON files in playwright-results directory
        playwright_results_dir = Path("playwright-results") / execution_id
        if playwright_results_dir.exists():
            for json_file in playwright_results_dir.glob("**/*.json"):
                if json_file.name in ['results.json', 'test-results.json', 'api-results.json']:
                    try:
                        with open(json_file, 'r', encoding='utf-8') as f:
                            return json.load(f)
                    except:
                        continue
        
        return None
    
    def convert_image_to_base64(image_path):
        """Convert image to base64 for embedding in HTML."""
        try:
            with open(image_path, 'rb') as img_file:
                img_data = img_file.read()
                img_base64 = base64.b64encode(img_data).decode('utf-8')
                file_ext = os.path.splitext(image_path)[1].lower()
                mime_type = {
                    '.png': 'image/png',
                    '.jpg': 'image/jpeg', 
                    '.jpeg': 'image/jpeg',
                    '.gif': 'image/gif',
                    '.webp': 'image/webp'
                }.get(file_ext, 'image/png')
                return f"data:{mime_type};base64,{img_base64}"
        except FileNotFoundError:
            return ""
    
    def parse_test_results(api_results, output_data):
        """Parse test results from API results JSON or output data."""
        tests = []
        test_counter = 1
        
        # Try to get from API results first
        if api_results and 'suites' in api_results:
            for suite in api_results['suites']:
                if 'suites' in suite:
                    for inner_suite in suite['suites']:
                        if 'specs' in inner_suite:
                            for spec in inner_suite['specs']:
                                if 'tests' in spec:
                                    for test in spec['tests']:
                                        test_data = {
                                            'id': test_counter,
                                            'title': spec['title'],
                                            'status': 'passed' if spec['ok'] else 'failed',
                                            'duration': 0,
                                            'error_message': '',
                                            'error_stack': '',
                                            'attachments': []
                                        }
                                        
                                        if 'results' in test and test['results']:
                                            result = test['results'][0]
                                            test_data['duration'] = result.get('duration', 0)
                                            if result.get('status') == 'timedOut' or not spec['ok']:
                                                test_data['status'] = 'failed'
                                            
                                            if 'errors' in result and result['errors']:
                                                error_messages = []
                                                for error in result['errors']:
                                                    if 'message' in error:
                                                        error_messages.append(error['message'])
                                                test_data['error_message'] = '\n'.join(error_messages)
                                            
                                            if 'attachments' in result:
                                                test_data['attachments'] = result['attachments']
                                        
                                        tests.append(test_data)
                                        test_counter += 1
        else:
            # Fallback to output data
            test_results = getattr(output_data, 'test_results', [])
            for i, test in enumerate(test_results, 1):
                test_data = {
                    'id': i,
                    'title': test.get('title', f'Test {i}'),
                    'status': test.get('status', 'unknown').lower(),
                    'duration': test.get('duration', 0),
                    'error_message': test.get('error', ''),
                    'error_stack': '',
                    'attachments': []
                }
                tests.append(test_data)
        
        return tests
    
    def format_error_context_yaml(error_context_content):
        """Format the error context YAML for HTML display."""
        if not error_context_content:
            return ""
        
        lines = error_context_content.split('\n')
        formatted_lines = []
        for line in lines:
            if line.strip().startswith('- '):
                if line.count('  ') > 2:
                    formatted_lines.append(f"&nbsp;&nbsp;&nbsp;&nbsp;{line.strip()}<br>")
                elif line.count('  ') > 0:
                    formatted_lines.append(f"&nbsp;&nbsp;{line.strip()}<br>")
                else:
                    formatted_lines.append(f"{line.strip()}<br>")
            elif line.strip():
                formatted_lines.append(f"{line.strip()}<br>")
        return ''.join(formatted_lines)
    
    def find_test_artifacts(execution_id, test_title):
        """Find screenshots, videos, and error context for a test."""
        artifacts = {
            'screenshots': [],
            'videos': [],
            'error_context': ''
        }
        
        playwright_results_dir = Path("playwright-results") / execution_id / "test-results"
        if playwright_results_dir.exists():
            test_title_patterns = [
                test_title.lower().replace(' ', '_'),
                test_title.lower().replace(' ', '-'),
                test_title.lower().replace(' ', ''),
            ]
            
            for test_folder in playwright_results_dir.iterdir():
                if test_folder.is_dir():
                    folder_name = test_folder.name.lower()
                    
                    for pattern in test_title_patterns:
                        if pattern in folder_name:
                            for file_path in test_folder.iterdir():
                                if file_path.is_file():
                                    if file_path.suffix.lower() in ['.png', '.jpg', '.jpeg']:
                                        artifacts['screenshots'].append(str(file_path))
                                    elif file_path.suffix.lower() in ['.webm', '.mp4']:
                                        artifacts['videos'].append(str(file_path))
                                    elif file_path.name == 'error-context.md':
                                        try:
                                            with open(file_path, 'r', encoding='utf-8') as f:
                                                artifacts['error_context'] = f.read()
                                        except Exception:
                                            pass
                            break
        
        return artifacts
    
    # Load and parse test data
    api_results = load_json_from_output(output)
    tests = parse_test_results(api_results, output)
    
    # Calculate statistics
    total_tests = len(tests)
    passed_tests = sum(1 for test in tests if test['status'] == 'passed')
    failed_tests = sum(1 for test in tests if test['status'] == 'failed')
    skipped_tests = 0
    
    # Calculate pass percentage
    pass_percentage = (passed_tests / total_tests * 100) if total_tests > 0 else 0
    success_rate = pass_percentage  # Alias for HTML template
    
    # Get execution info
    execution_time = getattr(output, 'execution_time', 0)
    executed_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    # Generate test rows HTML
    test_rows_html = ""
    for test in tests:
        status_class = test['status']
        status_pill = test['status'].capitalize()
        error_details_html = ""
        
        if test['status'] == 'failed':
            # Find artifacts for this test
            artifacts = find_test_artifacts(execution_id, test['title'])
            
            # Format error context
            formatted_error_context = format_error_context_yaml(artifacts['error_context'])
            
            # Convert screenshots to base64
            screenshot_html = ""
            if artifacts['screenshots']:
                screenshot_src = convert_image_to_base64(artifacts['screenshots'][0])
                if screenshot_src:
                    screenshot_html = f'<img src="{screenshot_src}" alt="Failure Screenshot {test["id"]}" style="max-width:400px;height:auto;cursor:pointer;" onclick="this.style.maxWidth = this.style.maxWidth === \'100%\' ? \'400px\' : \'100%\'">'
                else:
                    screenshot_html = '<em>Screenshot not available</em>'
            else:
                screenshot_html = '<em>Screenshot not available</em>'
            
            # Convert videos to base64 (if any)
            video_html = ""
            if artifacts['videos']:
                try:
                    with open(artifacts['videos'][0], 'rb') as video_file:
                        video_data = video_file.read()
                        video_base64 = base64.b64encode(video_data).decode('utf-8')
                        video_html = f'''
                        <div style="margin-top:10px;"><strong>Video Evidence:</strong></div>
                        <video controls style="max-width: 400px; height: auto;">
                            <source src="data:video/webm;base64,{video_base64}" type="video/webm">
                            Your browser does not support the video tag.
                        </video>'''
                except Exception:
                    video_html = '<div style="margin-top:10px;"><strong>Video Evidence:</strong><br><em>Video not available</em></div>'
            
            error_details_html = f'''
            <button class="collapsible" onclick="toggleCollapse('faildetail{test['id']}')">Show Details</button>
            <div class="collapse-content" id="faildetail{test['id']}">
                <strong>Error:</strong>
                <pre>{test['error_message']}</pre>
                <div><strong>Page Snapshot (YAML):</strong></div>
                <div class="yaml-section">{formatted_error_context}</div>
                <div style="margin-top:10px;"><strong>Screenshot Evidence:</strong></div>
                <div class="media-list">{screenshot_html}</div>
                {video_html}
            </div>'''
        
        test_rows_html += f'''
        <tr class="{status_class}" data-status="{status_class}">
            <td>{test['id']}</td>
            <td>{test['title']}</td>
            <td><span class="status-pill">{status_pill}</span></td>
            <td>{test['duration']}</td>
            <td>{error_details_html}</td>
        </tr>'''
    
    # Generate HTML
    html_content = f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Comprehensive Playwright Test Report</title>
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>
        body {{ font-family: 'Segoe UI', Arial, sans-serif; background: #f4f6fb; margin: 0; padding: 0; }}
        .container {{ max-width: 1100px; margin: 40px auto; background: #fff; border-radius: 12px; box-shadow: 0 8px 32px 0 #0001; padding: 32px; }}
        .header {{ text-align: center; background: linear-gradient(135deg, #6366f1 0%, #7c3aed 100%); color: #fff; border-radius: 12px 12px 0 0; padding: 36px 0 18px; }}
        .header h1 {{ font-size: 2.5rem; margin: 0 0 8px 0; }}
        .header .meta {{ opacity: 0.88; font-size: 1.1rem; }}
        .summary-grid {{ display: flex; justify-content: space-evenly; margin: 32px 0 24px 0; }}
        .summary-card {{ background: #f8fafc; border-radius: 8px; padding: 20px 28px; text-align: center; box-shadow: 0 2px 8px #0001; min-width: 110px; }}
        .summary-card.total {{ border-left: 4px solid #6366f1; }}
        .summary-card.passed {{ border-left: 4px solid #10b981; }}
        .summary-card.failed {{ border-left: 4px solid #ef4444; }}
        .summary-card.skipped {{ border-left: 4px solid #f59e0b; }}
        .summary-stat {{ font-weight: bold; font-size: 2.2rem; padding-bottom: 5px; }}
        .summary-label {{ font-size: 1.1rem; color: #475569; }}
        .progress-bar {{ background: #e0e7ef; border-radius: 8px; margin: 20px 0 0 0; height: 18px; overflow: hidden; }}
        .progress {{ height: 100%; background: linear-gradient(90deg, #10b981 0, #6366f1 100%); transition: width 0.4s; }}
        .table-section {{ margin-top: 36px; }}
        .filter-buttons {{ margin-bottom: 18px; }}
        .filter-btn {{ padding: 7px 24px; margin-right: 9px; border-radius: 6px; border: none; background: #f1f5f9; color: #6366f1; font-weight: 600; cursor: pointer; font-size: 1rem; transition: background 0.2s, color 0.2s; }}
        .filter-btn.active, .filter-btn:hover {{ background: #6366f1; color: #fff; }}
        table {{ width: 100%; border-collapse: collapse; margin-bottom: 32px; }}
        th, td {{ padding: 14px 10px; text-align: left; }}
        th {{ background: #f3f4f6; font-weight: 600; color: #374151; border-bottom: 2px solid #e5e7eb; }}
        tr {{ background: #fff; border-bottom: 1px solid #e5e7eb; }}
        tr.failed {{ background: #fef2f2; }}
        tr.passed {{ background: #f0fdf4; }}
        tr.skipped {{ background: #fef9c3; }}
        .status-pill {{ padding: 5px 14px; border-radius: 16px; font-size: 0.98rem; display: inline-block; font-weight: 600; }}
        .passed .status-pill {{ background: #dcfce7; color: #15803d; }}
        .failed .status-pill {{ background: #fecaca; color: #b91c1c; }}
        .skipped .status-pill {{ background: #fef08a; color: #92400e; }}
        .collapsible {{ cursor: pointer; color: #6366f1; text-decoration: underline; background: none; border: none; padding: 0; font: inherit; }}
        .collapse-content {{ display: none; padding: 12px 0 0 0; }}
        .collapse-content pre {{ background: #f3f4f6; color: #991b1b; border-radius: 6px; padding: 14px; font-size: 0.98em; overflow-x: auto; }}
        .media-list {{ margin: 8px 0 0 0; display: flex; flex-wrap: wrap; gap: 18px; }}
        .media-list img, .media-list video {{ max-width: 240px; max-height: 150px; border-radius: 6px; border: 1px solid #e5e7eb; }}
        .yaml-section {{ background: #f8fafc; font-family: monospace; font-size: 1em; color: #334155; border-radius: 8px; padding: 10px 18px; margin: 10px 0 0 0; }}
        @media (max-width: 800px) {{ .summary-grid {{ flex-direction: column; gap: 14px; }} .summary-card {{ min-width: unset; }} table, th, td {{ font-size: 0.97em; }} }}
    </style>
    <script>
        function toggleCollapse(id) {{
            const el = document.getElementById(id);
            el.style.display = (el.style.display === 'block') ? 'none' : 'block';
        }}
        function filterTests(status) {{
            document.querySelectorAll('.filter-btn').forEach(btn => btn.classList.remove('active'));
            document.getElementById('btn-' + status).classList.add('active');
            document.querySelectorAll('#test-table tbody tr').forEach(row => {{
                if (status === 'all' || row.getAttribute('data-status') === status)
                    row.style.display = '';
                else
                    row.style.display = 'none';
            }});
        }}
    </script>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🎭 Playwright Professional Test Report</h1>
            <div class="meta">Executed: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} &nbsp;|&nbsp; Duration: {execution_time:.2f}s</div>
        </div>
        <div class="summary-grid">
            <div class="summary-card total">
                <div class="summary-stat">{total_tests}</div>
                <div class="summary-label">Total Tests</div>
            </div>
            <div class="summary-card passed">
                <div class="summary-stat">{passed_tests}</div>
                <div class="summary-label">Passed</div>
            </div>
            <div class="summary-card failed">
                <div class="summary-stat">{failed_tests}</div>
                <div class="summary-label">Failed</div>
            </div>
            <div class="summary-card skipped">
                <div class="summary-stat">{skipped_tests}</div>
                <div class="summary-label">Skipped</div>
            </div>
        </div>
        <div class="progress-bar">
            <div class="progress" style="width: {success_rate:.0f}%"></div>
        </div>
        <div class="table-section">
            <div class="filter-buttons">
                <button onclick="filterTests('all')" class="filter-btn active" id="btn-all">All</button>
                <button onclick="filterTests('passed')" class="filter-btn" id="btn-passed">Passed</button>
                <button onclick="filterTests('failed')" class="filter-btn" id="btn-failed">Failed</button>
            </div>
            <table id="test-table">
                <thead>
                    <tr>
                        <th>#</th>
                        <th>Test Case</th>
                        <th>Status</th>
                        <th>Duration (ms)</th>
                        <th>Error Details (if any)</th>
                    </tr>
                </thead>
                <tbody>
                    {test_rows_html}
                </tbody>
            </table>
            <div style="color:#64748b; font-size:1.05em;">
                <em>Note: Screenshots and page structure were captured at the moment of each failed test for direct debugging reference.</em>
            </div>
        </div>
    </div>
</body>
</html>'''
    
    return html_content




@router.post("/create", response_model=DownloadResponse)
async def create_download_package(
    request: DownloadRequest,
    service: FileDownloadService = Depends(get_file_download_service)
):
    """
    Create a download package for files from a specific pipeline stage.
    """
    try:
        # Import here to avoid circular imports
        from .pipeline import pipeline_executions
        
        # Check if execution exists
        if request.execution_id not in pipeline_executions:
            raise HTTPException(
                status_code=404,
                detail=f"Pipeline execution {request.execution_id} not found"
            )
        
        execution = pipeline_executions[request.execution_id]
        
        # Check if execution has results
        if not execution.get("result"):
            raise HTTPException(
                status_code=400,
                detail="Pipeline execution has no results to download"
            )
        
        # Get files for the requested stage
        pipeline_result = execution["result"]
        stage_files = []
        
        for stage_result in pipeline_result.stages:
            if stage_result.stage == request.stage:
                if stage_result.output:
                    if isinstance(stage_result.output, list):
                        stage_files.extend(stage_result.output)
                    else:
                        stage_files.append(stage_result.output)
                break
        
        if not stage_files:
            raise HTTPException(
                status_code=404,
                detail=f"No files found for stage {request.stage}"
            )
        
        # Create download package
        package = await service.package_files(
            stage=request.stage,
            files=stage_files,
            format=request.format
        )
        
        log_agent_operation(
            "DownloadAPI",
            "create_package",
            f"Created download package {package.filename} for execution {request.execution_id}"
        )
        
        return DownloadResponse(
            download_url=f"/api/v1/downloads/file/{package.filename}",
            filename=package.filename,
            format=package.format,
            size=package.size,
            checksum=package.checksum,
            created_at=package.created_at.isoformat()
        )
        
    except Exception as e:
        log_agent_operation(
            "DownloadAPI",
            "create_package",
            f"Failed to create download package: {str(e)}"
        )
        raise HTTPException(
            status_code=500,
            detail=f"Failed to create download package: {str(e)}"
        )


@router.get("/file/{filename}")
async def download_file(
    filename: str,
    service: FileDownloadService = Depends(get_file_download_service)
):
    """
    Download a file by filename.
    """
    try:
        # Get package info
        package = service.get_package(filename)
        if not package:
            raise HTTPException(
                status_code=404,
                detail=f"File {filename} not found"
            )
        
        # Get file path
        file_path = service.download_directory / filename
        if not file_path.exists():
            raise HTTPException(
                status_code=404,
                detail=f"File {filename} not found on disk"
            )
        
        # Increment download count
        package.download_count += 1
        
        # Get MIME type
        mime_type = service.get_mime_type(filename)
        
        log_agent_operation(
            "DownloadAPI",
            "download_file",
            f"Serving file {filename} (download #{package.download_count})"
        )
        
        return FileResponse(
            path=str(file_path),
            filename=filename,
            media_type=mime_type,
            headers={
                "Content-Disposition": f"attachment; filename={filename}",
                "X-Checksum": package.checksum
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        log_agent_operation(
            "DownloadAPI",
            "download_file",
            f"Failed to serve file {filename}: {str(e)}"
        )
        raise HTTPException(
            status_code=500,
            detail=f"Failed to serve file: {str(e)}"
        )


@router.get("/packages")
async def list_download_packages(
    service: FileDownloadService = Depends(get_file_download_service)
):
    """
    List all available download packages.
    """
    try:
        packages = service.list_packages()
        
        package_list = []
        for package in packages:
            package_list.append({
                "filename": package.filename,
                "format": package.format,
                "size": package.size,
                "download_count": package.download_count,
                "created_at": package.created_at.isoformat(),
                "download_url": f"/api/v1/downloads/file/{package.filename}"
            })
        
        return {
            "packages": package_list,
            "total": len(package_list)
        }
        
    except Exception as e:
        log_agent_operation(
            "DownloadAPI",
            "list_packages",
            f"Failed to list packages: {str(e)}"
        )
        raise HTTPException(
            status_code=500,
            detail=f"Failed to list packages: {str(e)}"
        )


@router.get("/stats", response_model=DownloadStatsResponse)
async def get_download_stats(
    service: FileDownloadService = Depends(get_file_download_service)
):
    """
    Get download statistics.
    """
    try:
        stats = service.get_download_stats()
        
        return DownloadStatsResponse(
            total_packages=stats["total_packages"],
            total_size_bytes=stats["total_size_bytes"],
            total_downloads=stats["total_downloads"],
            formats=stats["formats"],
            average_package_size=stats["average_package_size"]
        )
        
    except Exception as e:
        log_agent_operation(
            "DownloadAPI",
            "get_stats",
            f"Failed to get download stats: {str(e)}"
        )
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get download stats: {str(e)}"
        )


@router.get("/results/{execution_id}/{filename}")
async def download_results_file(execution_id: str, filename: str):
    """
    Download a specific results file for an execution.
    This handles URLs like /api/v1/downloads/results/{execution_id}/test-results.zip
    """
    try:
        # Import here to avoid circular imports
        from .pipeline import pipeline_executions
        
        # Check if execution exists in memory or on disk
        execution = None
        if execution_id in pipeline_executions:
            execution = pipeline_executions[execution_id]
        else:
            # Check if results exist on disk even if not in memory
            from pathlib import Path
            playwright_results_dir = Path("playwright-results") / execution_id
            if playwright_results_dir.exists():
                # Create a minimal execution object for disk-based results
                execution = {
                    "result": None,
                    "current_stage_data": None,
                    "status": "completed"
                }
                log_agent_operation(
                    "DownloadAPI",
                    "download_results_file",
                    f"Found disk-based results for execution {execution_id}"
                )
            else:
                log_agent_operation(
                    "DownloadAPI",
                    "download_results_file",
                    f"Pipeline execution {execution_id} not found in memory or disk"
                )
                raise HTTPException(status_code=404, detail="Pipeline execution not found")
        
        log_agent_operation(
            "DownloadAPI", 
            "download_results_file",
            f"Attempting to download results file '{filename}' for execution {execution_id}"
        )
        
        # Determine stage from filename
        stage = "results"  # Default to results stage
        if "test-results" in filename:
            stage = "results"
        elif "test-cases" in filename:
            stage = "test_cases"
        elif "features" in filename:
            stage = "gherkin"
        elif "playwright" in filename:
            stage = "javascript"
        elif "requirements" in filename:
            stage = "requirements"
        
        # Delegate to the existing stage download function
        return await download_stage_file_simple(execution_id, stage)
        
    except HTTPException:
        raise
    except Exception as e:
        log_agent_operation(
            "DownloadAPI",
            "download_results_file",
            f"Failed to download results file {filename}: {str(e)}"
        )
        raise HTTPException(
            status_code=500,
            detail=f"Failed to download results file: {str(e)}"
        )


@router.get("/stage/{execution_id}/{stage}")
async def download_stage_file_simple(execution_id: str, stage: str):
    """
    Download simplified format files for a specific pipeline stage.
    
    Stage formats:
    - requirements: requirements-analysis.txt
    - test_cases: test-cases.txt  
    - gherkin: features.feature
    - javascript: playwright-tests.zip
    - results: test-results.zip
    """
    try:
        # Import here to avoid circular imports
        from .pipeline import pipeline_executions
        from pathlib import Path
        # Ensure Response is available in this scope
        from fastapi.responses import Response as FastAPIResponse
        
        # Check if execution exists in memory or on disk
        execution = None
        if execution_id in pipeline_executions:
            execution = pipeline_executions[execution_id]
        else:
            # Check if results exist on disk even if not in memory
            from pathlib import Path
            playwright_results_dir = Path("playwright-results") / execution_id
            if playwright_results_dir.exists():
                # Create a minimal execution object for disk-based results
                execution = {
                    "result": None,
                    "current_stage_data": None,
                    "status": "completed"
                }
                log_agent_operation(
                    "DownloadAPI",
                    "download_stage_file",
                    f"Found disk-based results for execution {execution_id}"
                )
            else:
                log_agent_operation(
                    "DownloadAPI",
                    "download_stage_file",
                    f"Pipeline execution {execution_id} not found in memory or disk"
                )
                raise HTTPException(status_code=404, detail="Pipeline execution not found")
        
        log_agent_operation(
            "DownloadAPI", 
            "download_stage_file",
            f"Attempting to download stage '{stage}' for execution {execution_id}. "
            f"Execution has result: {execution.get('result') is not None}, "
            f"current_stage_data: {execution.get('current_stage_data') is not None}"
        )
        
        # Find the stage result - check both completed stages and current stage data
        stage_result = None
        
        # Stage name mapping for consistency
        stage_mapping = {
            "requirements-analysis": "requirements",
            "user_input": "requirements",  # Handle user_input stage from pipeline
            "test-cases": "test_cases", 
            "test_cases": "test_cases",    # Handle direct test_cases stage
            "cucumber-files": "gherkin",
            "gherkin": "gherkin",          # Handle direct gherkin stage
            "javascript-files": "javascript",
            "javascript": "javascript",    # Handle direct javascript stage
            "execution": "results",
            "results": "results"           # Handle direct results stage
        }
        
        # First check completed stages in execution result
        if execution.get("result") and hasattr(execution["result"], 'stages'):
            for result in execution["result"].stages:
                stage_name = result.stage
                if isinstance(stage_name, str):
                    stage_key = stage_name
                else:
                    stage_key = stage_name.value if hasattr(stage_name, 'value') else str(stage_name)
                
                if stage_mapping.get(stage_key) == stage or stage_key == stage:
                    stage_result = {
                        "stage": stage_key,
                        "output": result.output,
                        "success": result.success
                    }
                    break
        
        # If not found in completed stages, check current stage data (for human-in-the-loop)
        if not stage_result and execution.get("current_stage_data"):
            current_data = execution["current_stage_data"]
            
            # Check if the requested stage data is available in current stage data
            # Handle both direct stage matches and stage data key matches
            stage_data = None
            
            if stage in current_data:
                stage_data = current_data[stage]
            elif stage == "gherkin" and "gherkin_features" in current_data:
                stage_data = current_data["gherkin_features"]
            elif stage == "javascript" and "javascript_code" in current_data:
                stage_data = current_data["javascript_code"]
            elif stage == "results" and "test_results" in current_data:
                stage_data = current_data["test_results"]
            
            if stage_data:
                # Extract the appropriate data based on stage
                if stage == "test_cases":
                    # Try to get test_cases data, fallback to test_cases_text
                    if "test_cases" in stage_data:
                        stage_result = {
                            "stage": "test-cases",
                            "output": stage_data["test_cases"],
                            "success": True
                        }
                    elif "test_cases_text" in stage_data:
                        # Use the text version directly
                        stage_result = {
                            "stage": "test-cases",
                            "output": stage_data["test_cases_text"],
                            "success": True,
                            "is_text": True  # Flag to indicate this is already formatted text
                        }
                elif stage == "requirements" and "analysis_result" in stage_data:
                    stage_result = {
                        "stage": "requirements-analysis", 
                        "output": stage_data["analysis_result"],
                        "success": True
                    }
                elif stage == "gherkin" and "cucumber_files" in stage_data:
                    stage_result = {
                        "stage": "cucumber-files",
                        "output": stage_data["cucumber_files"], 
                        "success": True
                    }
                elif stage == "javascript" and "js_files" in stage_data:
                    stage_result = {
                        "stage": "javascript-files",
                        "output": stage_data["js_files"],
                        "success": True
                    }
                elif stage == "results" and "execution_result" in stage_data:
                    stage_result = {
                        "stage": "execution",
                        "output": stage_data["execution_result"],
                        "success": True
                    }
        
        # If not found in completed stages, check if this is the current stage being reviewed
        if not stage_result and stage == "requirements":
            # For requirements stage, we can use the original input
            stage_result = {
                "stage": "user_input",
                "output": execution.get("requirements", "No requirements available"),
                "success": True
            }
        
        if not stage_result:
            # Special handling for disk-based executions
            if stage == "results" and execution.get("status") == "completed":
                # For disk-based results, create a mock output object and generate HTML directly
                from pathlib import Path
                import re
                playwright_results_dir = Path("playwright-results") / execution_id
                if playwright_results_dir.exists():
                    # Parse actual test data from disk
                    class MockOutput:
                        def __init__(self):
                            self.total_tests = 0
                            self.passed_tests = 0
                            self.failed_tests = 0
                            self.skipped_tests = 0
                            self.execution_time = 0
                            self.test_results = []
                    
                    mock_output = MockOutput()
                    
                    # Parse test results from test-results folders
                    test_results_dir = playwright_results_dir / "test-results"
                    if test_results_dir.exists():
                        test_counter = 1
                        for test_folder in test_results_dir.iterdir():
                            if test_folder.is_dir() and not test_folder.name.startswith('.'):
                                # Extract test name from folder name
                                folder_name = test_folder.name
                                # Remove the hash and browser suffix
                                test_name = re.sub(r'-[a-f0-9]{5,}-.*-chromium$', '', folder_name)
                                test_name = test_name.replace('user_authentication_and_sh', 'User Authentication and Shopping')
                                test_name = test_name.replace('-', ' ').replace('_', ' ').title()
                                
                                # Check if test failed (has error-context.md or test-failed-*.png)
                                has_error = (test_folder / "error-context.md").exists()
                                has_failure_screenshot = any(f.name.startswith("test-failed-") for f in test_folder.iterdir())
                                
                                status = "failed" if (has_error or has_failure_screenshot) else "passed"
                                
                                # Read error context if available
                                error_message = ""
                                if has_error:
                                    try:
                                        with open(test_folder / "error-context.md", 'r', encoding='utf-8') as f:
                                            error_message = f.read()
                                    except:
                                        pass
                                
                                test_result = {
                                    'title': test_name,
                                    'status': status,
                                    'duration': 30000,  # Default duration in ms
                                    'error': error_message,
                                    'screenshots': [],
                                    'videos': [],
                                    'page_snapshot': ''
                                }
                                
                                mock_output.test_results.append(test_result)
                                mock_output.total_tests += 1
                                if status == "passed":
                                    mock_output.passed_tests += 1
                                else:
                                    mock_output.failed_tests += 1
                                
                                test_counter += 1
                        
                        # Set execution time based on number of tests
                        mock_output.execution_time = mock_output.total_tests * 30  # 30 seconds per test average
                    
                    # Generate HTML report directly from disk artifacts
                    html_content = _generate_enhanced_html_report(mock_output, execution_id)
                    
                    # Return as streaming response
                    return FastAPIResponse(
                        content=html_content,
                        media_type="text/html",
                        headers={
                            "Content-Disposition": f"attachment; filename=test-results.html"
                        }
                    )
            
            log_agent_operation(
                "DownloadAPI",
                "download_stage_file", 
                f"Stage '{stage}' not found for execution {execution_id}. "
                f"Available completed stages: {[getattr(s.stage, 'value', str(s.stage)) for s in execution.get('result', type('obj', (), {'stages': []})).stages] if execution.get('result') else 'None'}, "
                f"Available current stage data: {list((execution.get('current_stage_data') or {}).keys())}"
            )
            raise HTTPException(status_code=404, detail=f"Stage '{stage}' not found")
        
        if not stage_result.get("success"):
            raise HTTPException(status_code=400, detail=f"Stage '{stage}' was not successful")
        
        output = stage_result["output"]
        
        # Generate simplified format based on stage
        if stage == "requirements":
            # Generate requirements-analysis.txt
            # Handle both user_input and requirements-analysis stages
            if hasattr(output, 'analysis_text'):
                content = output.analysis_text
            elif hasattr(output, 'requirements'):
                content = output.requirements
            elif isinstance(output, str):
                content = output
            else:
                content = str(output)
            
            # Add header for requirements file
            if not content.startswith("# Requirements"):
                content = f"# Requirements Analysis\n\n{content}"
            
            return FastAPIResponse(
                content=content,
                media_type="text/plain",
                headers={"Content-Disposition": "attachment; filename=requirements-analysis.txt"}
            )
            
        elif stage == "test_cases":
            # Generate test-cases.txt in simple format
            
            # Check if this is already formatted text
            if stage_result.get("is_text"):
                content = output if isinstance(output, str) else str(output)
                # Ensure it has a proper header
                if not content.startswith("# Test Cases"):
                    content = f"# Test Cases\n\n{content}"
            else:
                content = "# Test Cases\n\n"
                
                if isinstance(output, list):
                    for i, tc in enumerate(output, 1):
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
                    content += str(output)
            
            return FastAPIResponse(
                content=content,
                media_type="text/plain",
                headers={"Content-Disposition": "attachment; filename=test-cases.txt"}
            )
            
        elif stage == "gherkin":
            # Generate features.feature file
            if isinstance(output, list) and output:
                # Use the first feature file
                cucumber_file = output[0]
                content = getattr(cucumber_file, 'gherkin_content', str(cucumber_file))
            else:
                content = getattr(output, 'gherkin_content', str(output))
            
            return FastAPIResponse(
                content=content,
                media_type="text/plain",
                headers={"Content-Disposition": "attachment; filename=features.feature"}
            )
            
        elif stage == "javascript":
            # Generate playwright-tests.zip
            zip_buffer = BytesIO()
            
            with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
                # Add package.json
                package_json = {
                    "name": "playwright-tests",
                    "version": "1.0.0",
                    "description": "Generated Playwright tests",
                    "scripts": {
                        "test": "npx playwright test",
                        "test:headed": "npx playwright test --headed",
                        "test:debug": "npx playwright test --debug"
                    },
                    "devDependencies": {
                        "@playwright/test": "^1.40.0"
                    }
                }
                zip_file.writestr("package.json", json.dumps(package_json, indent=2))
                
                # Add JavaScript test files
                if isinstance(output, list):
                    for js_file in output:
                        filename = getattr(js_file, 'filename', 'test.spec.js')
                        content = getattr(js_file, 'code', str(js_file))
                        zip_file.writestr(filename, content)
                else:
                    filename = getattr(output, 'filename', 'test.spec.js')
                    content = getattr(output, 'code', str(output))
                    zip_file.writestr(filename, content)
                
                # Add README
                readme_content = """# Playwright Tests

## Setup
1. Install dependencies: `npm install`
2. Install Playwright browsers: `npx playwright install`

## Running Tests
- Run all tests: `npm test`
- Run tests in headed mode: `npm run test:headed`
- Debug tests: `npm run test:debug`

## Generated Files
- Test files: *.spec.js
- Configuration: playwright.config.js (if needed)
"""
                zip_file.writestr("README.md", readme_content)
            
            zip_buffer.seek(0)
            
            return StreamingResponse(
                BytesIO(zip_buffer.read()),
                media_type="application/zip",
                headers={"Content-Disposition": "attachment; filename=playwright-tests.zip"}
            )
            
        elif stage == "results":
            # Generate enhanced test-results.zip with rich HTML report
            zip_buffer = BytesIO()
            
            with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
                # Add results JSON for API compatibility
                results_data = output.__dict__ if hasattr(output, '__dict__') else output
                zip_file.writestr("api-results.json", json.dumps(results_data, indent=2, default=str))
                
                # Look for native Playwright HTML report first
                playwright_html_found = False
                
                # Check for playwright-report in the execution directory
                playwright_report_dir = Path("playwright-results") / execution_id / "playwright-report"
                if playwright_report_dir.exists():
                    # Add the entire Playwright HTML report directory
                    for file_path in playwright_report_dir.rglob("*"):
                        if file_path.is_file():
                            relative_path = file_path.relative_to(playwright_report_dir)
                            zip_file.write(file_path, f"playwright-report/{relative_path}")
                    playwright_html_found = True
                    log_agent_operation(
                        "DownloadAPI",
                        "download_stage_file_simple",
                        f"Added native Playwright HTML report from {playwright_report_dir}"
                    )
                
                # Check for playwright-report in current directory
                if not playwright_html_found:
                    current_playwright_report = Path("playwright-report")
                    if current_playwright_report.exists():
                        for file_path in current_playwright_report.rglob("*"):
                            if file_path.is_file():
                                relative_path = file_path.relative_to(current_playwright_report)
                                zip_file.write(file_path, f"playwright-report/{relative_path}")
                        playwright_html_found = True
                        log_agent_operation(
                            "DownloadAPI",
                            "download_stage_file_simple",
                            f"Added native Playwright HTML report from {current_playwright_report}"
                        )
                
                # Generate professional report using ReportGeneratorAgent
                try:
                    from ...agents.report_generator import ReportGeneratorAgent

                    
                    log_agent_operation(
                        "DownloadAPI",
                        "download_stage_file_simple",
                        f"Starting professional report generation for execution {execution_id}"
                    )
                    
                    report_generator = ReportGeneratorAgent()
                    
                    # Create temporary directory for report generation
                    import tempfile
                    with tempfile.TemporaryDirectory() as temp_dir:
                        temp_path = Path(temp_dir)
                        
                        # Generate professional report
                        try:
                            professional_report_path = report_generator.generate_professional_report(
                                execution_id=execution_id,
                                playwright_results_dir=Path("playwright-results") / execution_id,
                                output_path=temp_path
                            )
                            
                            # Add professional report to ZIP
                            report_file = Path(professional_report_path)
                            log_agent_operation(
                                "DownloadAPI",
                                "download_stage_file_simple",
                                f"Checking professional report at: {report_file.absolute()}"
                            )
                            
                            if report_file.exists():
                                # Read the file content and add it directly to ZIP
                                with open(report_file, 'r', encoding='utf-8') as f:
                                    report_content = f.read()
                                zip_file.writestr("professional-test-report.html", report_content)
                                
                                log_agent_operation(
                                    "DownloadAPI",
                                    "download_stage_file_simple",
                                    f"Successfully added professional test report to ZIP (size: {len(report_content)} chars)"
                                )
                            else:
                                log_agent_operation(
                                    "DownloadAPI",
                                    "download_stage_file_simple",
                                    f"Professional report file not found at: {report_file.absolute()}"
                                )
                                # List files in temp directory for debugging
                                temp_files = list(Path(temp_dir).iterdir())
                                log_agent_operation(
                                    "DownloadAPI",
                                    "download_stage_file_simple",
                                    f"Files in temp directory: {[str(f) for f in temp_files]}"
                                )
                                raise Exception("Professional report file not created")
                                
                        except Exception as async_error:
                            log_agent_operation(
                                "DownloadAPI",
                                "download_stage_file_simple",
                                f"Async report generation failed: {str(async_error)}"
                            )
                            raise async_error
                            
                except Exception as e:
                    log_agent_operation(
                        "DownloadAPI",
                        "download_stage_file_simple",
                        f"Professional report generation failed: {str(e)}, using fallback HTML report"
                    )
                    # Fallback to basic HTML report
                    html_report = _generate_enhanced_html_report(output, execution_id)
                    zip_file.writestr("test-results.html", html_report)
                
                # Try to find and include actual Playwright results directory
                playwright_results_added = False
                
                # First check the preserved results directory (primary location)
                playwright_results_dir = Path("playwright-results") / execution_id
                
                log_agent_operation(
                    "DownloadAPI",
                    "download_stage_file_simple",
                    f"Looking for Playwright results at: {playwright_results_dir.absolute()}"
                )
                
                if playwright_results_dir.exists():
                    log_agent_operation(
                        "DownloadAPI",
                        "download_stage_file_simple",
                        f"Found preserved Playwright results directory: {playwright_results_dir}"
                    )
                    
                    # Add all files from the preserved Playwright results directory
                    for file_path in playwright_results_dir.rglob("*"):
                        if file_path.is_file():
                            # Create relative path for zip (preserve directory structure)
                            relative_path = file_path.relative_to(playwright_results_dir)
                            try:
                                with open(file_path, 'rb') as f:
                                    zip_file.writestr(str(relative_path), f.read())
                                log_agent_operation(
                                    "DownloadAPI",
                                    "download_stage_file_simple",
                                    f"Added Playwright file: {relative_path}"
                                )
                            except Exception as e:
                                log_agent_operation(
                                    "DownloadAPI",
                                    "download_stage_file_simple",
                                    f"Failed to add file {file_path}: {str(e)}"
                                )
                    
                    playwright_results_added = True
                else:
                    # Fallback: Check common Playwright results locations
                    log_agent_operation(
                        "DownloadAPI",
                        "download_stage_file_simple",
                        f"No preserved results found at {playwright_results_dir}, checking fallback locations"
                    )
                    
                    possible_results_dirs = [
                        Path("playwright-report"),  # Native Playwright HTML report
                        Path(f"playwright-results/{execution_id}/playwright-report"),  # Execution-specific report
                        Path("test-results"), 
                        Path("results"),
                        Path(f"playwright-report-{execution_id}"),
                        Path(f"test-results-{execution_id}")
                    ]
                    
                    for results_dir in possible_results_dirs:
                        if results_dir.exists() and results_dir.is_dir():
                            is_native_report = "playwright-report" in str(results_dir)
                            log_message = f"Found {'native Playwright HTML report' if is_native_report else 'fallback Playwright results'} directory: {results_dir}"
                            log_agent_operation(
                                "DownloadAPI",
                                "download_stage_file_simple",
                                log_message
                            )
                            
                            # Add all files from the Playwright results directory
                            for file_path in results_dir.rglob("*"):
                                if file_path.is_file():
                                    # Create relative path for zip
                                    relative_path = file_path.relative_to(results_dir.parent)
                                    try:
                                        with open(file_path, 'rb') as f:
                                            zip_file.writestr(str(relative_path), f.read())
                                    except Exception as e:
                                        log_agent_operation(
                                            "DownloadAPI",
                                            "download_stage_file_simple",
                                            f"Failed to add file {file_path}: {str(e)}"
                                        )
                            
                            playwright_results_added = True
                            break
                
                # If no Playwright results directory found, check if results contain file paths
                if not playwright_results_added and hasattr(output, 'test_results'):
                    log_agent_operation(
                        "DownloadAPI",
                        "download_stage_file_simple",
                        "No Playwright results directory found, checking test results for file paths"
                    )
                    
                    # Try to extract file paths from test results
                    test_results = getattr(output, 'test_results', [])
                    for test_result in test_results:
                        if isinstance(test_result, dict):
                            # Check for screenshots
                            screenshots = test_result.get('screenshots', [])
                            for screenshot in screenshots:
                                if isinstance(screenshot, dict) and 'path' in screenshot:
                                    screenshot_path = Path(screenshot['path'])
                                    if screenshot_path.exists():
                                        try:
                                            with open(screenshot_path, 'rb') as f:
                                                zip_file.writestr(f"screenshots/{screenshot_path.name}", f.read())
                                        except Exception as e:
                                            log_agent_operation(
                                                "DownloadAPI",
                                                "download_stage_file_simple",
                                                f"Failed to add screenshot {screenshot_path}: {str(e)}"
                                            )
                            
                            # Check for videos
                            videos = test_result.get('videos', [])
                            for video in videos:
                                if isinstance(video, dict) and 'path' in video:
                                    video_path = Path(video['path'])
                                    if video_path.exists():
                                        try:
                                            with open(video_path, 'rb') as f:
                                                zip_file.writestr(f"videos/{video_path.name}", f.read())
                                        except Exception as e:
                                            log_agent_operation(
                                                "DownloadAPI",
                                                "download_stage_file_simple",
                                                f"Failed to add video {video_path}: {str(e)}"
                                            )
                
                # Add a simple summary file if no detailed results were found
                if not playwright_results_added:
                    summary = f"""# Test Results Summary

Execution ID: {execution_id}
Total Tests: {getattr(output, 'total_tests', 'N/A')}
Passed: {getattr(output, 'passed_tests', 'N/A')}
Failed: {getattr(output, 'failed_tests', 'N/A')}
Skipped: {getattr(output, 'skipped_tests', 'N/A')}
Execution Time: {getattr(output, 'execution_time', 'N/A')}s

Note: Detailed Playwright results (screenshots, videos, traces) were not found.
This may be because the test execution did not complete successfully or
the results directory was not preserved.
"""
                    zip_file.writestr("README.md", summary)
            
            zip_buffer.seek(0)
            
            return StreamingResponse(
                BytesIO(zip_buffer.read()),
                media_type="application/zip",
                headers={"Content-Disposition": "attachment; filename=test-results.zip"}
            )
        
        else:
            raise HTTPException(status_code=400, detail=f"Unknown stage: {stage}")
            
    except Exception as e:
        log_agent_operation(
            "DownloadAPI",
            "download_stage_file",
            f"Error downloading stage file: {str(e)}"
        )
        raise HTTPException(status_code=500, detail=f"Failed to download stage file: {str(e)}")


@router.delete("/cleanup")
async def cleanup_old_packages(
    days: int = Query(7, description="Delete packages older than this many days"),
    service: FileDownloadService = Depends(get_file_download_service)
):
    """
    Clean up old download packages.
    """
    try:
        deleted_count = service.cleanup_old_packages(days)
        
        log_agent_operation(
            "DownloadAPI",
            "cleanup_packages",
            f"Cleaned up {deleted_count} packages older than {days} days"
        )
        
        return {
            "message": f"Successfully cleaned up {deleted_count} old packages",
            "deleted_count": deleted_count,
            "days_threshold": days
        }
        
    except Exception as e:
        log_agent_operation(
            "DownloadAPI",
            "cleanup_packages",
            f"Failed to cleanup packages: {str(e)}"
        )
        raise HTTPException(
            status_code=500,
            detail=f"Failed to cleanup packages: {str(e)}"
        )


@router.get("/available/{execution_id}")
async def get_available_downloads(execution_id: str):
    """
    Get available downloads for a pipeline execution.
    Returns a mapping of stage names to available files.
    """
    try:
        # Import here to avoid circular imports
        from .pipeline import pipeline_executions
        
        if execution_id not in pipeline_executions:
            raise HTTPException(
                status_code=404,
                detail=f"Pipeline execution {execution_id} not found"
            )
        
        execution = pipeline_executions[execution_id]
        available_downloads = {}
        
        # Check completed stages
        if execution.get("result") and hasattr(execution["result"], 'stages'):
            for stage_result in execution["result"].stages:
                stage_name = stage_result.stage
                if isinstance(stage_name, str):
                    stage_key = stage_name
                else:
                    stage_key = stage_name.value if hasattr(stage_name, 'value') else str(stage_name)
                
                # Map stage names to user-friendly names
                stage_mapping = {
                    "requirements": "requirements",
                    "user_input": "requirements",
                    "test_cases": "test_cases",
                    "gherkin": "gherkin",
                    "cucumber-files": "gherkin",
                    "javascript": "javascript",
                    "javascript-files": "javascript",
                    "execution": "results",
                    "results": "results"
                }
                
                mapped_stage = stage_mapping.get(stage_key, stage_key)
                
                if stage_result.output and stage_result.success:
                    # Determine available file types for this stage
                    if mapped_stage == "requirements":
                        available_downloads[mapped_stage] = ["requirements-analysis.txt"]
                    elif mapped_stage == "test_cases":
                        available_downloads[mapped_stage] = ["test-cases.txt"]
                    elif mapped_stage == "gherkin":
                        available_downloads[mapped_stage] = ["features.feature"]
                    elif mapped_stage == "javascript":
                        available_downloads[mapped_stage] = ["playwright-tests.zip"]
                    elif mapped_stage == "results":
                        available_downloads[mapped_stage] = ["test-results.zip"]
        
        # Check current stage data (for human-in-the-loop scenarios)
        if execution.get("current_stage_data"):
            current_data = execution["current_stage_data"]
            
            # Check for test cases
            if "test_cases" in current_data and current_data["test_cases"]:
                available_downloads["test_cases"] = ["test-cases.txt"]
            
            # Check for gherkin features
            if "gherkin_features" in current_data and current_data["gherkin_features"]:
                available_downloads["gherkin"] = ["features.feature"]
            
            # Check for javascript code
            if "javascript_code" in current_data and current_data["javascript_code"]:
                available_downloads["javascript"] = ["playwright-tests.zip"]
            
            # Check for test results
            if "test_results" in current_data and current_data["test_results"]:
                available_downloads["results"] = ["test-results.zip"]
        
        log_agent_operation(
            "DownloadAPI",
            "get_available_downloads",
            f"Found {len(available_downloads)} download categories for execution {execution_id}"
        )
        
        return {
            "success": True,
            "data": available_downloads
        }
        
    except HTTPException:
        raise
    except Exception as e:
        log_agent_operation(
            "DownloadAPI",
            "get_available_downloads",
            f"Failed to get available downloads: {str(e)}"
        )
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get available downloads: {str(e)}"
        )


@router.get("/zip/{execution_id}")
async def download_all_as_zip(execution_id: str):
    """
    Download all available files for a pipeline execution as a ZIP archive.
    """
    try:
        # Import here to avoid circular imports
        from .pipeline import pipeline_executions
        
        if execution_id not in pipeline_executions:
            raise HTTPException(
                status_code=404,
                detail=f"Pipeline execution {execution_id} not found"
            )
        
        execution = pipeline_executions[execution_id]
        
        # Create ZIP buffer
        zip_buffer = BytesIO()
        
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            # Add files from completed stages
            if execution.get("result") and hasattr(execution["result"], 'stages'):
                for stage_result in execution["result"].stages:
                    if not stage_result.success or not stage_result.output:
                        continue
                    
                    stage_name = stage_result.stage
                    if isinstance(stage_name, str):
                        stage_key = stage_name
                    else:
                        stage_key = stage_name.value if hasattr(stage_name, 'value') else str(stage_name)
                    
                    # Add stage-specific files
                    try:
                        if stage_key in ["requirements", "user_input"]:
                            content = str(stage_result.output)
                            zip_file.writestr("requirements-analysis.txt", content)
                        
                        elif stage_key == "test_cases":
                            if hasattr(stage_result.output, '__iter__') and not isinstance(stage_result.output, str):
                                # Handle list of test cases
                                content = "\n\n".join([str(tc) for tc in stage_result.output])
                            else:
                                content = str(stage_result.output)
                            zip_file.writestr("test-cases.txt", content)
                        
                        elif stage_key in ["gherkin", "cucumber-files"]:
                            if hasattr(stage_result.output, '__iter__') and not isinstance(stage_result.output, str):
                                # Handle list of feature files
                                for i, feature in enumerate(stage_result.output):
                                    filename = f"feature_{i+1}.feature"
                                    if hasattr(feature, 'filename'):
                                        filename = feature.filename
                                    content = getattr(feature, 'content', str(feature))
                                    zip_file.writestr(f"features/{filename}", content)
                            else:
                                zip_file.writestr("features/test.feature", str(stage_result.output))
                        
                        elif stage_key in ["javascript", "javascript-files"]:
                            if hasattr(stage_result.output, '__iter__') and not isinstance(stage_result.output, str):
                                # Handle list of JS files
                                for js_file in stage_result.output:
                                    filename = getattr(js_file, 'filename', 'test.spec.js')
                                    content = getattr(js_file, 'code', str(js_file))
                                    zip_file.writestr(f"tests/{filename}", content)
                            else:
                                filename = getattr(stage_result.output, 'filename', 'test.spec.js')
                                content = getattr(stage_result.output, 'code', str(stage_result.output))
                                zip_file.writestr(f"tests/{filename}", content)
                        
                        elif stage_key in ["execution", "results"]:
                            # Add test results
                            results_data = stage_result.output.__dict__ if hasattr(stage_result.output, '__dict__') else stage_result.output
                            zip_file.writestr("test-results.json", json.dumps(results_data, indent=2, default=str))
                            
                            # Generate HTML report
                            html_report = _generate_enhanced_html_report(stage_result.output, execution_id)
                            zip_file.writestr("test-results.html", html_report)
                    
                    except Exception as e:
                        log_agent_operation(
                            "DownloadAPI",
                            "download_all_as_zip",
                            f"Failed to add {stage_key} files to ZIP: {str(e)}"
                        )
                        # Continue with other stages
                        continue
            
            # Add files from current stage data (for human-in-the-loop scenarios)
            if execution.get("current_stage_data"):
                current_data = execution["current_stage_data"]
                
                try:
                    # Add test cases if available
                    if "test_cases" in current_data and current_data["test_cases"]:
                        test_cases_data = current_data["test_cases"]
                        if "test_cases_text" in test_cases_data:
                            zip_file.writestr("test-cases.txt", test_cases_data["test_cases_text"])
                        elif "test_cases" in test_cases_data:
                            content = "\n\n".join([str(tc) for tc in test_cases_data["test_cases"]])
                            zip_file.writestr("test-cases.txt", content)
                    
                    # Add gherkin features if available
                    if "gherkin_features" in current_data and current_data["gherkin_features"]:
                        gherkin_data = current_data["gherkin_features"]
                        if "features" in gherkin_data:
                            for i, feature in enumerate(gherkin_data["features"]):
                                filename = getattr(feature, 'filename', f'feature_{i+1}.feature')
                                content = getattr(feature, 'content', str(feature))
                                zip_file.writestr(f"features/{filename}", content)
                    
                    # Add javascript code if available
                    if "javascript_code" in current_data and current_data["javascript_code"]:
                        js_data = current_data["javascript_code"]
                        if "javascript_files" in js_data:
                            for js_file in js_data["javascript_files"]:
                                filename = getattr(js_file, 'filename', 'test.spec.js')
                                content = getattr(js_file, 'code', str(js_file))
                                zip_file.writestr(f"tests/{filename}", content)
                    
                    # Add test results if available
                    if "test_results" in current_data and current_data["test_results"]:
                        results_data = current_data["test_results"]
                        zip_file.writestr("test-results.json", json.dumps(results_data, indent=2, default=str))
                        
                        # Generate HTML report if possible
                        try:
                            html_report = _generate_enhanced_html_report(results_data, execution_id)
                            zip_file.writestr("test-results.html", html_report)
                        except Exception:
                            pass  # Skip HTML report if generation fails
                
                except Exception as e:
                    log_agent_operation(
                        "DownloadAPI",
                        "download_all_as_zip",
                        f"Failed to add current stage data to ZIP: {str(e)}"
                    )
            
            # Add a README file
            readme_content = f"""# Pipeline Execution Results

Execution ID: {execution_id}
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

This ZIP archive contains all generated files from the E2E testing pipeline execution.

## Contents:
- requirements-analysis.txt: Requirements analysis results
- test-cases.txt: Generated test cases
- features/: Gherkin feature files
- tests/: JavaScript test files
- test-results.json: Test execution results (JSON format)
- test-results.html: Test execution results (HTML report)

## Usage:
1. Extract the ZIP archive
2. Review the generated files
3. Use the test files in your testing framework
4. Open test-results.html in a browser for detailed test results
"""
            zip_file.writestr("README.md", readme_content)
        
        zip_buffer.seek(0)
        
        log_agent_operation(
            "DownloadAPI",
            "download_all_as_zip",
            f"Generated complete ZIP archive for execution {execution_id}"
        )
        
        return StreamingResponse(
            BytesIO(zip_buffer.read()),
            media_type="application/zip",
            headers={"Content-Disposition": f"attachment; filename=pipeline-results-{execution_id}.zip"}
        )
        
    except HTTPException:
        raise
    except Exception as e:
        log_agent_operation(
            "DownloadAPI",
            "download_all_as_zip",
            f"Failed to generate ZIP archive: {str(e)}"
        )
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate ZIP archive: {str(e)}"
        )

@router.get("/{file_type}/{execution_id}/{filename}")
async def download_file_by_type(file_type: str, execution_id: str, filename: str):
    """
    Download a specific file by type, execution ID, and filename.
    This endpoint matches the frontend's expected URL pattern.
    """
    try:
        # Map file types to stage names
        file_type_to_stage = {
            "requirements": "requirements",
            "test_cases": "test_cases", 
            "gherkin": "gherkin",
            "javascript": "javascript",
            "results": "results"
        }
        
        stage = file_type_to_stage.get(file_type)
        if not stage:
            raise HTTPException(
                status_code=400,
                detail=f"Unknown file type: {file_type}"
            )
        
        # Redirect to the stage-specific download endpoint
        return await download_stage_file_simple(execution_id, stage)
        
    except HTTPException:
        raise
    except Exception as e:
        log_agent_operation(
            "DownloadAPI",
            "download_file_by_type",
            f"Failed to download file {filename}: {str(e)}"
        )
        raise HTTPException(
            status_code=500,
            detail=f"Failed to download file: {str(e)}"
        )
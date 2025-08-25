"""Report Generator Agent for creating professional Playwright test reports."""

import json
import os
import base64
from pathlib import Path
from typing import Dict, List, Any, Optional
from datetime import datetime
import mimetypes

from .base import BaseAgent, AgentError
from .logging_config import log_agent_operation


class ReportGeneratorAgent(BaseAgent):
    """Agent responsible for generating professional test reports from Playwright results."""
    
    def __init__(
        self,
        name: str = "ReportGenerator",
        system_message: Optional[str] = None,
        **kwargs
    ):
        super().__init__(name=name, system_message=system_message, **kwargs)
        self.logger.info(f"Initialized {self.name} agent")
    
    async def process_response(self, response: str) -> str:
        """Process response from the agent (required by BaseAgent)."""
        return response
    
    def generate_professional_report(
        self,
        execution_id: str,
        playwright_results_dir: Path,
        output_path: Path
    ) -> str:
        """
        Generate a comprehensive, professional-grade test report from Playwright results.
        
        Args:
            execution_id: Unique execution identifier
            playwright_results_dir: Path to Playwright results directory
            output_path: Path where the report should be saved
            
        Returns:
            Path to the generated HTML report
        """
        try:
            log_agent_operation(
                self.name,
                "generate_professional_report",
                f"Starting report generation for execution {execution_id}"
            )
            
            # Parse Playwright results
            log_agent_operation(
                self.name,
                "generate_professional_report",
                f"Parsing results from: {playwright_results_dir.absolute()}"
            )
            
            report_data = self._parse_playwright_results(playwright_results_dir)
            
            log_agent_operation(
                self.name,
                "generate_professional_report",
                f"Parsed {report_data['summary']['total']} tests: {report_data['summary']['passed']} passed, {report_data['summary']['failed']} failed"
            )
            
            # Generate professional HTML report
            html_content = self._generate_html_report(report_data, execution_id)
            
            log_agent_operation(
                self.name,
                "generate_professional_report",
                f"Generated HTML report with {len(html_content)} characters"
            )
            
            # Save the report
            report_path = output_path / "professional-test-report.html"
            
            log_agent_operation(
                self.name,
                "generate_professional_report",
                f"Writing report to: {report_path.absolute()}"
            )
            
            report_path.write_text(html_content, encoding='utf-8')
            
            # Verify the file was created
            if report_path.exists():
                file_size = report_path.stat().st_size
                log_agent_operation(
                    self.name,
                    "generate_professional_report",
                    f"Professional report generated successfully at {report_path.absolute()} (size: {file_size} bytes)"
                )
            else:
                log_agent_operation(
                    self.name,
                    "generate_professional_report",
                    f"ERROR: Report file was not created at {report_path.absolute()}"
                )
                raise Exception("Report file creation failed")
            
            return str(report_path)
            
        except Exception as e:
            log_agent_operation(
                self.name,
                "generate_professional_report",
                f"Failed to generate report: {str(e)}"
            )
            raise AgentError(f"Report generation failed: {str(e)}") from e
    
    def _parse_playwright_results(self, results_dir: Path) -> Dict[str, Any]:
        """Parse Playwright results from directory structure."""
        report_data = {
            "meta": {
                "title": "Playwright Automated Test Report",
                "execution_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "environment": {
                    "browser": "chromium",
                    "os": os.name,
                    "base_url": "https://www.saucedemo.com"
                }
            },
            "summary": {
                "total": 0,
                "passed": 0,
                "failed": 0,
                "skipped": 0,
                "duration": 0
            },
            "tests": []
        }
        
        # Look for JSON results file
        json_files = list(results_dir.glob("**/test-results.json"))
        if json_files:
            try:
                with open(json_files[0], 'r', encoding='utf-8') as f:
                    playwright_data = json.load(f)
                    report_data = self._extract_from_json(playwright_data, results_dir)
            except Exception as e:
                self.logger.warning(f"Failed to parse JSON results: {e}")
        
        # Fallback: Parse from test-results directory structure
        if not report_data["tests"]:
            report_data = self._extract_from_directories(results_dir)
            
        # Final fallback: Create a minimal report if no tests found
        if not report_data["tests"]:
            log_agent_operation(
                self.name,
                "_parse_playwright_results",
                f"No tests found in {results_dir}, creating minimal report"
            )
            report_data["tests"] = [{
                "name": "Sample Test",
                "path": "unknown",
                "status": "failed",
                "duration": 0,
                "error": "No test results found",
                "screenshots": [],
                "videos": [],
                "tags": []
            }]
            report_data["summary"]["total"] = 1
            report_data["summary"]["failed"] = 1
        
        return report_data
    
    def _extract_from_json(self, playwright_data: Dict, results_dir: Path) -> Dict[str, Any]:
        """Extract test data from Playwright JSON results."""
        report_data = {
            "meta": {
                "title": "Playwright Automated Test Report",
                "execution_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "run_id": playwright_data.get("config", {}).get("rootDir", "unknown"),
                "environment": {
                    "browser": "chromium",
                    "os": os.name,
                    "base_url": "https://www.saucedemo.com"
                }
            },
            "summary": {
                "total": 0,
                "passed": 0,
                "failed": 0,
                "skipped": 0,
                "duration": 0
            },
            "tests": []
        }
        
        # Extract test results from suites
        for suite in playwright_data.get("suites", []):
            for spec in suite.get("specs", []):
                for test in spec.get("tests", []):
                    test_data = self._process_test_result(test, spec, results_dir)
                    report_data["tests"].append(test_data)
                    
                    # Update summary
                    report_data["summary"]["total"] += 1
                    if test_data["status"] == "passed":
                        report_data["summary"]["passed"] += 1
                    elif test_data["status"] == "failed":
                        report_data["summary"]["failed"] += 1
                    else:
                        report_data["summary"]["skipped"] += 1
                    
                    report_data["summary"]["duration"] += test_data["duration"]
        
        return report_data
    
    def _extract_from_directories(self, results_dir: Path) -> Dict[str, Any]:
        """Extract test data from directory structure when JSON is not available."""
        report_data = {
            "meta": {
                "title": "Playwright Automated Test Report",
                "execution_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "environment": {
                    "browser": "chromium",
                    "os": os.name,
                    "base_url": "https://www.saucedemo.com"
                }
            },
            "summary": {
                "total": 0,
                "passed": 0,
                "failed": 0,
                "skipped": 0,
                "duration": 0
            },
            "tests": []
        }
        
        # Look for test-results directories
        test_results_dir = results_dir / "test-results"
        if test_results_dir.exists():
            for test_folder in test_results_dir.iterdir():
                if test_folder.is_dir() and not test_folder.name.startswith('.'):
                    test_data = self._process_test_folder(test_folder)
                    report_data["tests"].append(test_data)
                    
                    # Update summary
                    report_data["summary"]["total"] += 1
                    if test_data["status"] == "passed":
                        report_data["summary"]["passed"] += 1
                    elif test_data["status"] == "failed":
                        report_data["summary"]["failed"] += 1
                    else:
                        report_data["summary"]["skipped"] += 1
                    
                    report_data["summary"]["duration"] += test_data["duration"]
        
        return report_data
    
    def _process_test_result(self, test: Dict, spec: Dict, results_dir: Path) -> Dict[str, Any]:
        """Process individual test result from JSON data."""
        test_result = test.get("results", [{}])[0]
        
        test_data = {
            "name": spec.get("title", "Unknown Test"),
            "path": spec.get("file", ""),
            "status": "passed" if spec.get("ok", False) else "failed",
            "duration": test_result.get("duration", 0),
            "error": None,
            "screenshots": [],
            "videos": [],
            "tags": self._extract_tags(spec.get("title", ""))
        }
        
        # Extract error information
        if test_result.get("errors"):
            test_data["error"] = test_result["errors"][0].get("message", "Unknown error")
        
        # Find associated media files
        test_data["screenshots"] = self._find_test_media(test_data["name"], results_dir, "screenshots")
        test_data["videos"] = self._find_test_media(test_data["name"], results_dir, "videos")
        
        return test_data
    
    def _process_test_folder(self, test_folder: Path) -> Dict[str, Any]:
        """Process test folder to extract test information."""
        folder_name = test_folder.name
        
        # Extract test name from folder name
        test_name = folder_name.replace('user_authentication_and_sh', 'User Authentication and Shopping')
        test_name = test_name.split('-')[0].replace('_', ' ').title()
        
        # Determine status based on files present
        has_error = (test_folder / "error-context.md").exists()
        has_failure_screenshot = any(f.name.startswith("test-failed-") for f in test_folder.iterdir())
        status = "failed" if (has_error or has_failure_screenshot) else "passed"
        
        # Read error context if available
        error_message = None
        if has_error:
            try:
                with open(test_folder / "error-context.md", 'r', encoding='utf-8') as f:
                    error_message = f.read()
            except Exception:
                pass
        
        # Find media files
        screenshots = []
        videos = []
        for file_path in test_folder.iterdir():
            if file_path.suffix.lower() in ['.png', '.jpg', '.jpeg']:
                screenshots.append(self._encode_media_file(file_path))
            elif file_path.suffix.lower() in ['.webm', '.mp4']:
                videos.append(self._encode_media_file(file_path))
        
        return {
            "name": test_name,
            "path": str(test_folder),
            "status": status,
            "duration": 30000,  # Default duration
            "error": error_message,
            "screenshots": screenshots,
            "videos": videos,
            "tags": self._extract_tags(test_name)
        }
    
    def _find_test_media(self, test_name: str, results_dir: Path, media_type: str) -> List[Dict]:
        """Find media files associated with a test."""
        media_files = []
        
        # Search in various possible locations
        search_patterns = [
            f"**/*{test_name.lower().replace(' ', '_')}*.{media_type}",
            f"**/*{test_name.lower().replace(' ', '-')}*.{media_type}",
            f"**/test-results/**/*.{media_type[:-1]}",  # Remove 's' from screenshots/videos
        ]
        
        for pattern in search_patterns:
            for file_path in results_dir.glob(pattern):
                if file_path.is_file():
                    media_files.append(self._encode_media_file(file_path))
        
        return media_files
    
    def _encode_media_file(self, file_path: Path) -> Dict[str, str]:
        """Encode media file to base64 for embedding."""
        try:
            with open(file_path, 'rb') as f:
                file_data = f.read()
                encoded_data = base64.b64encode(file_data).decode('utf-8')
                mime_type, _ = mimetypes.guess_type(str(file_path))
                
                return {
                    "name": file_path.name,
                    "data": encoded_data,
                    "mime_type": mime_type or "application/octet-stream",
                    "size": len(file_data)
                }
        except Exception as e:
            self.logger.warning(f"Failed to encode media file {file_path}: {e}")
            return {
                "name": file_path.name,
                "data": "",
                "mime_type": "application/octet-stream",
                "size": 0
            }
    
    def _extract_tags(self, test_name: str) -> List[str]:
        """Extract tags from test name."""
        tags = []
        if "login" in test_name.lower():
            tags.append("authentication")
        if "checkout" in test_name.lower() or "purchase" in test_name.lower():
            tags.append("checkout")
        if "shopping" in test_name.lower():
            tags.append("e-commerce")
        return tags
    
    def _generate_html_report(self, report_data: Dict[str, Any], execution_id: str) -> str:
        """Generate professional HTML report."""
        
        # Calculate percentages for charts
        total = report_data["summary"]["total"]
        passed_pct = (report_data["summary"]["passed"] / total * 100) if total > 0 else 0
        failed_pct = (report_data["summary"]["failed"] / total * 100) if total > 0 else 0
        skipped_pct = (report_data["summary"]["skipped"] / total * 100) if total > 0 else 0
        
        # Generate test case HTML
        test_cases_html = ""
        for i, test in enumerate(report_data["tests"], 1):
            status_icon = "✅" if test["status"] == "passed" else "❌" if test["status"] == "failed" else "⚠️"
            status_class = test["status"]
            
            # Screenshots HTML
            screenshots_html = ""
            if test["screenshots"]:
                screenshots_html = "<div class='screenshots'><h4>Screenshots:</h4>"
                for screenshot in test["screenshots"]:
                    screenshots_html += f"""
                    <img src="data:{screenshot['mime_type']};base64,{screenshot['data']}" 
                         alt="{screenshot['name']}" 
                         class="screenshot" 
                         onclick="this.classList.toggle('expanded')">
                    """
                screenshots_html += "</div>"
            
            # Videos HTML
            videos_html = ""
            if test["videos"]:
                videos_html = "<div class='videos'><h4>Videos:</h4>"
                for video in test["videos"]:
                    videos_html += f"""
                    <video controls class="video">
                        <source src="data:{video['mime_type']};base64,{video['data']}" type="{video['mime_type']}">
                        Your browser does not support the video tag.
                    </video>
                    """
                videos_html += "</div>"
            
            # Error HTML
            error_html = ""
            if test["error"]:
                error_html = f"""
                <div class="error-section">
                    <h4>Error Details:</h4>
                    <pre class="error-log">{test['error']}</pre>
                </div>
                """
            
            # Tags HTML
            tags_html = ""
            if test["tags"]:
                tags_html = f"""
                <div class="tags">
                    {' '.join([f'<span class="tag">{tag}</span>' for tag in test["tags"]])}
                </div>
                """
            
            # Determine if test should be collapsed (passed tests collapsed by default)
            collapsed_class = "collapsed" if test["status"] == "passed" else ""
            
            test_cases_html += f"""
            <div class="test-case {status_class}">
                <div class="test-header" onclick="toggleTest(this)">
                    <div class="test-info">
                        <span class="status-icon">{status_icon}</span>
                        <span class="test-name">{test['name']}</span>
                        <span class="test-duration">{test['duration']}ms</span>
                    </div>
                    <span class="expand-icon">▼</span>
                </div>
                <div class="test-details {collapsed_class}">
                    <p><strong>Path:</strong> {test['path']}</p>
                    <p><strong>Duration:</strong> {test['duration']}ms</p>
                    {tags_html}
                    {error_html}
                    {screenshots_html}
                    {videos_html}
                </div>
            </div>
            """
        
        # Generate the complete HTML report
        html_content = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{report_data['meta']['title']}</title>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        
        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }}
        
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            border-radius: 12px;
            box-shadow: 0 20px 40px rgba(0,0,0,0.1);
            overflow: hidden;
        }}
        
        .header {{
            background: linear-gradient(135deg, #4f46e5 0%, #7c3aed 100%);
            color: white;
            padding: 40px;
            text-align: center;
        }}
        
        .header h1 {{
            font-size: 2.5rem;
            margin-bottom: 10px;
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 15px;
        }}
        
        .header .meta {{
            opacity: 0.9;
            font-size: 1.1rem;
            margin-top: 10px;
        }}
        
        .nav {{
            background: #f8fafc;
            padding: 15px 40px;
            border-bottom: 1px solid #e2e8f0;
        }}
        
        .nav a {{
            color: #4f46e5;
            text-decoration: none;
            margin-right: 20px;
            font-weight: 500;
        }}
        
        .nav a:hover {{
            text-decoration: underline;
        }}
        
        .section {{
            padding: 40px;
        }}
        
        .summary {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin-bottom: 40px;
        }}
        
        .summary-card {{
            background: #f8fafc;
            padding: 30px;
            border-radius: 8px;
            text-align: center;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            border-left: 4px solid;
        }}
        
        .summary-card.total {{ border-left-color: #6366f1; }}
        .summary-card.passed {{ border-left-color: #10b981; }}
        .summary-card.failed {{ border-left-color: #ef4444; }}
        .summary-card.skipped {{ border-left-color: #f59e0b; }}
        
        .summary-card h3 {{
            font-size: 2.5rem;
            font-weight: bold;
            margin-bottom: 10px;
        }}
        
        .summary-card.total h3 {{ color: #6366f1; }}
        .summary-card.passed h3 {{ color: #10b981; }}
        .summary-card.failed h3 {{ color: #ef4444; }}
        .summary-card.skipped h3 {{ color: #f59e0b; }}
        
        .chart-container {{
            display: flex;
            justify-content: center;
            margin: 40px 0;
        }}
        
        .pie-chart {{
            width: 200px;
            height: 200px;
            border-radius: 50%;
            background: conic-gradient(
                #10b981 0deg {passed_pct * 3.6}deg,
                #ef4444 {passed_pct * 3.6}deg {(passed_pct + failed_pct) * 3.6}deg,
                #f59e0b {(passed_pct + failed_pct) * 3.6}deg 360deg
            );
            display: flex;
            align-items: center;
            justify-content: center;
            position: relative;
        }}
        
        .pie-chart::before {{
            content: '';
            width: 120px;
            height: 120px;
            background: white;
            border-radius: 50%;
            position: absolute;
        }}
        
        .pie-chart-label {{
            position: relative;
            z-index: 1;
            font-weight: bold;
            text-align: center;
        }}
        
        .test-case {{
            border: 1px solid #e2e8f0;
            border-radius: 8px;
            margin-bottom: 15px;
            overflow: hidden;
            transition: all 0.3s ease;
        }}
        
        .test-case:hover {{
            box-shadow: 0 4px 12px rgba(0,0,0,0.1);
        }}
        
        .test-case.passed {{
            border-left: 4px solid #10b981;
        }}
        
        .test-case.failed {{
            border-left: 4px solid #ef4444;
        }}
        
        .test-case.skipped {{
            border-left: 4px solid #f59e0b;
        }}
        
        .test-header {{
            padding: 20px;
            cursor: pointer;
            display: flex;
            justify-content: space-between;
            align-items: center;
            background: #f8fafc;
            transition: background 0.2s;
        }}
        
        .test-header:hover {{
            background: #f1f5f9;
        }}
        
        .test-info {{
            display: flex;
            align-items: center;
            gap: 15px;
        }}
        
        .status-icon {{
            font-size: 1.2rem;
        }}
        
        .test-name {{
            font-weight: 600;
            color: #1e293b;
        }}
        
        .test-duration {{
            color: #64748b;
            font-size: 0.9rem;
        }}
        
        .expand-icon {{
            transition: transform 0.3s;
            color: #64748b;
        }}
        
        .test-header.expanded .expand-icon {{
            transform: rotate(180deg);
        }}
        
        .test-details {{
            padding: 20px;
            border-top: 1px solid #e2e8f0;
            background: white;
            max-height: 1000px;
            overflow: hidden;
            transition: max-height 0.3s ease;
        }}
        
        .test-details.collapsed {{
            max-height: 0;
            padding: 0 20px;
        }}
        
        .tags {{
            margin: 10px 0;
        }}
        
        .tag {{
            background: #e0e7ff;
            color: #3730a3;
            padding: 4px 8px;
            border-radius: 4px;
            font-size: 0.8rem;
            margin-right: 5px;
        }}
        
        .error-section {{
            margin: 20px 0;
            padding: 15px;
            background: #fef2f2;
            border-radius: 6px;
            border-left: 4px solid #ef4444;
        }}
        
        .error-log {{
            background: #1f2937;
            color: #f9fafb;
            padding: 15px;
            border-radius: 6px;
            font-size: 0.9rem;
            overflow-x: auto;
            white-space: pre-wrap;
        }}
        
        .screenshots, .videos {{
            margin: 20px 0;
        }}
        
        .screenshot {{
            max-width: 300px;
            max-height: 200px;
            border-radius: 6px;
            border: 1px solid #e2e8f0;
            margin: 10px 10px 10px 0;
            cursor: pointer;
            transition: all 0.3s ease;
        }}
        
        .screenshot:hover {{
            box-shadow: 0 4px 12px rgba(0,0,0,0.2);
        }}
        
        .screenshot.expanded {{
            max-width: 90%;
            max-height: none;
            position: fixed;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            z-index: 1000;
            box-shadow: 0 20px 40px rgba(0,0,0,0.3);
        }}
        
        .video {{
            max-width: 400px;
            border-radius: 6px;
            margin: 10px 10px 10px 0;
        }}
        
        @media (max-width: 768px) {{
            .container {{
                margin: 10px;
                border-radius: 8px;
            }}
            
            .header {{
                padding: 20px;
            }}
            
            .header h1 {{
                font-size: 2rem;
            }}
            
            .section {{
                padding: 20px;
            }}
            
            .summary {{
                grid-template-columns: repeat(2, 1fr);
                gap: 15px;
            }}
            
            .test-info {{
                flex-direction: column;
                align-items: flex-start;
                gap: 5px;
            }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>
                🎭 {report_data['meta']['title']}
            </h1>
            <div class="meta">
                <div>Execution Date: {report_data['meta']['execution_date']}</div>
                <div>Run ID: {execution_id}</div>
                <div>Environment: {report_data['meta']['environment']['browser']} on {report_data['meta']['environment']['os']}</div>
                <div>Base URL: {report_data['meta']['environment']['base_url']}</div>
            </div>
        </div>
        
        <div class="nav">
            <a href="#summary">Summary</a>
            <a href="#insights">Insights</a>
            <a href="#test-cases">Test Cases</a>
        </div>
        
        <div class="section" id="summary">
            <h2>Executive Summary</h2>
            
            <div class="summary">
                <div class="summary-card total">
                    <h3>{report_data['summary']['total']}</h3>
                    <p>Total Tests</p>
                </div>
                <div class="summary-card passed">
                    <h3>{report_data['summary']['passed']}</h3>
                    <p>Passed</p>
                </div>
                <div class="summary-card failed">
                    <h3>{report_data['summary']['failed']}</h3>
                    <p>Failed</p>
                </div>
                <div class="summary-card skipped">
                    <h3>{report_data['summary']['skipped']}</h3>
                    <p>Skipped</p>
                </div>
            </div>
            
            <div class="chart-container">
                <div class="pie-chart">
                    <div class="pie-chart-label">
                        <div>{passed_pct:.1f}%</div>
                        <div>Pass Rate</div>
                    </div>
                </div>
            </div>
            
            <p><strong>Total Duration:</strong> {report_data['summary']['duration'] / 1000:.1f} seconds</p>
        </div>
        
        <div class="section" id="test-cases">
            <h2>Test Case Breakdown</h2>
            <p style="margin-bottom: 20px; color: #64748b;">
                <em>Passed tests are collapsed by default. Click to expand details.</em>
            </p>
            
            {test_cases_html}
        </div>
    </div>
    
    <script>
        function toggleTest(header) {{
            const details = header.nextElementSibling;
            const icon = header.querySelector('.expand-icon');
            
            if (details.classList.contains('collapsed')) {{
                details.classList.remove('collapsed');
                header.classList.add('expanded');
            }} else {{
                details.classList.add('collapsed');
                header.classList.remove('expanded');
            }}
        }}
        
        // Close expanded screenshots when clicking outside
        document.addEventListener('click', function(e) {{
            if (e.target.classList.contains('screenshot') && e.target.classList.contains('expanded')) {{
                e.target.classList.remove('expanded');
            }}
        }});
    </script>
</body>
</html>
        """
        
        return html_content
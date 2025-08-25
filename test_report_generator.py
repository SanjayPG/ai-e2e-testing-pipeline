#!/usr/bin/env python3
"""Simple test script to verify ReportGeneratorAgent works."""

import sys
import os
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from agents.report_generator import ReportGeneratorAgent

def test_report_generation():
    """Test the report generator with a simple execution."""
    
    # Create test agent
    agent = ReportGeneratorAgent()
    
    # Test with an existing execution ID
    execution_id = "4130a8d3-5907-434b-85b3-844ed835f2bc"  # From your screenshot
    playwright_results_dir = Path("playwright-results") / execution_id
    output_path = Path("test_output")
    
    # Create output directory
    output_path.mkdir(exist_ok=True)
    
    print(f"Testing report generation for execution: {execution_id}")
    print(f"Looking for results in: {playwright_results_dir.absolute()}")
    print(f"Output will be saved to: {output_path.absolute()}")
    
    # Check if results directory exists
    if not playwright_results_dir.exists():
        print(f"ERROR: Results directory does not exist: {playwright_results_dir.absolute()}")
        return False
    
    try:
        # Generate report
        report_path = agent.generate_professional_report(
            execution_id=execution_id,
            playwright_results_dir=playwright_results_dir,
            output_path=output_path
        )
        
        print(f"Report generated at: {report_path}")
        
        # Check if file exists
        if Path(report_path).exists():
            file_size = Path(report_path).stat().st_size
            print(f"SUCCESS: Report file created with size {file_size} bytes")
            return True
        else:
            print(f"ERROR: Report file not found at {report_path}")
            return False
            
    except Exception as e:
        print(f"ERROR: Report generation failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_report_generation()
    if success:
        print("\n✅ Report generation test PASSED")
    else:
        print("\n❌ Report generation test FAILED")
    
    sys.exit(0 if success else 1)
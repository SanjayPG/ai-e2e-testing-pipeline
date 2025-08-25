"""Example usage of the Test Case Generator Agent."""

import asyncio
import json
from pathlib import Path

from dotenv import load_dotenv

from src.agents.test_case_generator import TestCaseGeneratorAgent
from src.agents.requirements_analyst import RequirementsAnalystAgent
from src.agents.logging_config import setup_agent_logging


# Sample requirements for testing
SAMPLE_REQUIREMENTS = """
E-commerce Website Requirements:

1. User Authentication
   1.1. Users shall be able to register with email and password
   1.2. Users shall be able to log in with email and password
   1.3. Users shall be able to reset their password via email
   1.4. Users shall be able to log out

2. Product Browsing
   2.1. Users shall be able to view a list of products
   2.2. Users shall be able to filter products by category
   2.3. Users shall be able to search for products by name
   2.4. Users shall be able to sort products by price, popularity, and rating

3. Shopping Cart
   3.1. Users shall be able to add products to their cart
   3.2. Users shall be able to view their cart
   3.3. Users shall be able to update product quantities in their cart
   3.4. Users shall be able to remove products from their cart

4. Checkout
   4.1. Users shall be able to enter shipping information
   4.2. Users shall be able to select a shipping method
   4.3. Users shall be able to enter payment information
   4.4. Users shall be able to place an order
   4.5. Users shall receive an email confirmation after placing an order

5. Non-functional Requirements
   5.1. The website shall load within 3 seconds
   5.2. The website shall be accessible on mobile devices
   5.3. The website shall be secure and protect user data
   5.4. The website shall handle at least 1000 concurrent users
"""


async def main():
    """Run the example."""
    # Load environment variables from .env file
    load_dotenv()
    
    # Set up logging
    log_dir = Path("./logs")
    log_dir.mkdir(exist_ok=True)
    setup_agent_logging(log_level="INFO", log_file=log_dir / "test_case_generator.log")
    
    # Create the agents
    requirements_agent = RequirementsAnalystAgent()
    test_case_agent = TestCaseGeneratorAgent()
    
    print("\n=== Test Case Generator Agent Example ===")
    print("\nGenerating test cases for e-commerce website requirements...\n")
    
    # First, analyze the requirements to get context
    print("Step 1: Analyzing requirements...")
    analysis_result = await requirements_agent.analyze_requirements(SAMPLE_REQUIREMENTS)
    
    print(f"✓ Found {analysis_result.requirements_count} requirements")
    print(f"✓ Complexity Score: {analysis_result.complexity_score}")
    print(f"✓ Estimated Test Cases: {analysis_result.estimated_test_cases}")
    
    # Generate comprehensive test cases
    print("\nStep 2: Generating comprehensive test cases...")
    test_cases = await test_case_agent.generate_test_cases(SAMPLE_REQUIREMENTS, analysis_result)
    
    print(f"✓ Generated {len(test_cases)} test cases")
    
    # Display sample test cases
    print("\nSample Generated Test Cases:")
    print("=" * 50)
    
    for i, test_case in enumerate(test_cases[:3]):  # Show first 3 test cases
        print(f"\n{i+1}. {test_case.title}")
        print(f"   ID: {test_case.id}")
        print(f"   Type: {test_case.test_type.title()}")
        print(f"   Priority: {test_case.priority.title()}")
        print(f"   Description: {test_case.description}")
        print(f"   Steps: {len(test_case.steps)} steps")
        print(f"   Tags: {', '.join(test_case.tags)}")
        print(f"   Duration: {test_case.estimated_duration} minutes")
    
    if len(test_cases) > 3:
        print(f"\n... and {len(test_cases) - 3} more test cases")
    
    # Generate specific types of test cases
    print("\n\nStep 3: Generating specific test case types...")
    
    # Generate positive test cases
    print("\nGenerating positive test cases...")
    positive_cases = await test_case_agent.generate_positive_test_cases(SAMPLE_REQUIREMENTS)
    print(f"✓ Generated {len(positive_cases)} positive test cases")
    
    # Generate negative test cases
    print("Generating negative test cases...")
    negative_cases = await test_case_agent.generate_negative_test_cases(SAMPLE_REQUIREMENTS)
    print(f"✓ Generated {len(negative_cases)} negative test cases")
    
    # Generate edge test cases
    print("Generating edge test cases...")
    edge_cases = await test_case_agent.generate_edge_test_cases(SAMPLE_REQUIREMENTS)
    print(f"✓ Generated {len(edge_cases)} edge test cases")
    
    # Prioritize test cases
    print("\nStep 4: Prioritizing test cases...")
    all_test_cases = test_cases + positive_cases + negative_cases + edge_cases
    prioritized_cases = await test_case_agent.prioritize_test_cases(all_test_cases)
    
    print(f"✓ Prioritized {len(prioritized_cases)} test cases")
    
    # Show priority distribution
    priority_counts = {}
    for tc in prioritized_cases:
        priority_counts[tc.priority] = priority_counts.get(tc.priority, 0) + 1
    
    print("\nPriority Distribution:")
    for priority, count in priority_counts.items():
        print(f"  {priority.title()}: {count} test cases")
    
    # Enhance test cases
    print("\nStep 5: Enhancing test cases...")
    enhanced_cases = await test_case_agent.enhance_test_cases(
        prioritized_cases[:5],  # Enhance top 5 test cases
        SAMPLE_REQUIREMENTS
    )
    
    print(f"✓ Enhanced {len(enhanced_cases)} test cases")
    
    # Show detailed view of one enhanced test case
    if enhanced_cases:
        print("\nDetailed View of Enhanced Test Case:")
        print("=" * 50)
        tc = enhanced_cases[0]
        print(f"ID: {tc.id}")
        print(f"Title: {tc.title}")
        print(f"Description: {tc.description}")
        print(f"Type: {tc.test_type.title()}")
        print(f"Priority: {tc.priority.title()}")
        
        if tc.preconditions:
            print(f"Preconditions:")
            for i, precond in enumerate(tc.preconditions, 1):
                print(f"  {i}. {precond}")
        
        print(f"Test Steps:")
        for step in tc.steps:
            print(f"  {step.step_number}. {step.action}")
            print(f"     Expected: {step.expected_outcome}")
        
        print(f"Expected Results:")
        for i, result in enumerate(tc.expected_results, 1):
            print(f"  {i}. {result}")
        
        if tc.tags:
            print(f"Tags: {', '.join(tc.tags)}")
        
        print(f"Estimated Duration: {tc.estimated_duration} minutes")
    
    print("\n=== Example Complete ===")
    print(f"\nTotal test cases generated: {len(all_test_cases)}")
    print("Test cases are ready for execution or conversion to other formats!")


if __name__ == "__main__":
    asyncio.run(main())
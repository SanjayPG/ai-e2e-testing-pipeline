# E2E Testing Flow Examples

This directory contains example scripts demonstrating how to use the E2E Testing Flow components.

## Requirements

Before running the examples, make sure you have:

1. Set up your environment variables in a `.env` file in the project root:
   ```
   OPENAI_API_KEY=your_openai_api_key_here
   OPENAI_MODEL=gpt-4o-mini  # or another suitable model
   ```

2. Installed all required dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Available Examples

### Requirements Analyst Agent

```bash
python -m examples.requirements_analyst_example
```

This example demonstrates how to use the Requirements Analyst Agent to:
- Analyze software requirements
- Validate requirements for completeness and clarity
- Extract structured requirements
- Identify potential test scenarios

The example uses a sample e-commerce website requirements document.

### Test Case Generator Agent

```bash
python -m examples.test_case_generator_example
```

This example demonstrates how to use the Test Case Generator Agent to:
- Generate comprehensive test cases from requirements
- Create positive, negative, and edge test cases
- Prioritize test cases based on risk and business impact
- Enhance test cases with additional details
- Work with Requirements Analyst results for better context

The example shows the complete workflow from requirements analysis to detailed test case generation.

## Adding New Examples

When adding new examples:

1. Create a new Python file in the `examples` directory
2. Import the necessary components from the `src` package
3. Add a description of your example to this README
4. Make sure the example can be run as a standalone script
5. Include sample output or expected results in comments
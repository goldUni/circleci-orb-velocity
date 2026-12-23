#!/bin/bash
set -e

# Run tests using advanced Python test runner

echo "Running tests..."

# Debug: Check if Python scripts directory exists
echo "Debug: Checking for Python scripts directory..."
echo "CIRCLE_WORKING_DIRECTORY: ${CIRCLE_WORKING_DIRECTORY}"
echo "Current directory: $(pwd)"
ls -la ${CIRCLE_WORKING_DIRECTORY}/src/ || echo "src directory not found"
ls -la ${CIRCLE_WORKING_DIRECTORY}/src/python-scripts/ || echo "python-scripts directory not found"

echo "Calling test runner Python script..."

# Detect framework if not specified
FRAMEWORK=${FRAMEWORK:-}
if [ -z "$FRAMEWORK" ] && [ -f "/tmp/detected_framework" ]; then
  FRAMEWORK=$(cat /tmp/detected_framework)
fi

# Call the Python script (extracted by setup_orb_environment)
python3 ${CIRCLE_WORKING_DIRECTORY}/src/python-scripts/test_runner.py \
    ${FRAMEWORK:+--framework "$FRAMEWORK"} \
    ${TEST_COMMAND:+--test-command "$TEST_COMMAND"} \
    ${TEST_DIRECTORY:+--test-directory "$TEST_DIRECTORY"} \
    ${OUTPUT_DIRECTORY:+--output-directory "$OUTPUT_DIRECTORY"} \
    $([ "<< parameters.enable-coverage >>" = "false" ] && echo "--no-coverage") \
    $([ "<< parameters.parallel-execution >>" = "true" ] && echo "--parallel") \
    ${PARALLEL_WORKERS:+--parallel-workers "$PARALLEL_WORKERS"} \
    ${TEST_PATTERN:+--test-pattern "$TEST_PATTERN"} \
    ${EXCLUDE_PATTERN:+--exclude-pattern "$EXCLUDE_PATTERN"} \
    ${TIMEOUT:+--timeout "$TIMEOUT"} \
    --output-format text

TEST_EXIT_CODE=$?

# Set environment variable for subsequent steps
echo "export TEST_EXIT_CODE=$TEST_EXIT_CODE" >> "$BASH_ENV"

exit $TEST_EXIT_CODE
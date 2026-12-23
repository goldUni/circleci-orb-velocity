#!/bin/bash
set -e

# Run tests in parallel across multiple workers

echo "Starting parallel test execution..."
echo "Framework: << parameters.test-framework >>"
echo "Workers: << parameters.parallel-workers >>"
echo "Test Pattern: << parameters.test-pattern >>"

# Create test results directory
mkdir -p parallel-test-results

# Initialize test execution tracking
START_TIME=$(date +%s)

# Get test files for this container
CONTAINER_INDEX=${CIRCLE_NODE_INDEX:-0}
TOTAL_CONTAINERS=${CIRCLE_NODE_TOTAL:-1}

echo "Running tests on container $CONTAINER_INDEX of $TOTAL_CONTAINERS"

# Use the correct path to Python scripts extracted by setup_orb_environment
echo "Calling test splitter Python script..."

# Call the Python script directly to split and run tests
python3 ${CIRCLE_WORKING_DIRECTORY}/src/python-scripts/test_splitter.py \
    --action split_and_run \
    --framework "<< parameters.test-framework >>" \
    --test-pattern "<< parameters.test-pattern >>" \
    --splitting-strategy "<< parameters.split-strategy >>" \
    --results-path "./parallel-test-results"

test_exit_code=$?

# # Call the Python script directly
# python3 "$PYTHON_SCRIPTS_DIR/test_splitter.py" \
#     --action split_and_run \
#     ${FRAMEWORK:+--framework "$FRAMEWORK"} \
#     ${TEST_PATTERN:+--test-pattern "$TEST_PATTERN"} \
#     ${SPLITTING_STRATEGY:+--splitting-strategy "$SPLITTING_STRATEGY"} \
#     ${TEST_COMMAND:+--test-command "$TEST_COMMAND"} \
#     ${STORE_RESULTS:+--store-results} \
#     ${RESULTS_PATH:+--results-path "$RESULTS_PATH"}

# Generate report if requested
if [ "<< parameters.generate-report >>" = "true" ]; then
    cat > parallel-test-results/execution_summary.json << EOF
{
  "execution_time": "$(($(date +%s) - START_TIME)) seconds",
  "framework": "<< parameters.test-framework >>",
  "container_index": $CONTAINER_INDEX,
  "total_containers": $TOTAL_CONTAINERS,
  "test_pattern": "<< parameters.test-pattern >>",
  "split_strategy": "<< parameters.split-strategy >>",
  "test_exit_code": $test_exit_code,
  "timestamp": "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
}
EOF
fi

# Set environment variables for subsequent steps
if [ -n "$BASH_ENV" ]; then
    {
        echo "export PARALLEL_TEST_RESULTS=parallel-test-results"
        echo "export TEST_EXECUTION_TIME=$(($(date +%s) - START_TIME))"
        echo "export CONTAINER_INDEX=$CONTAINER_INDEX"
        echo "export TOTAL_CONTAINERS=$TOTAL_CONTAINERS"
    } >> "$BASH_ENV"
fi

echo "Container test execution completed"
echo "Results saved to parallel-test-results/"

# Exit with test execution result
if [ $test_exit_code -eq 0 ]; then
    echo "Container $CONTAINER_INDEX tests completed successfully"
    exit 0
else
    echo "Container $CONTAINER_INDEX tests failed"
    exit $test_exit_code
fi
#!/bin/bash
set -e

echo "Splitting tests for parallel execution..."

# Use the correct path to Python scripts extracted by setup_orb_environment
echo "Calling test splitter Python script..."

# Call the Python script directly with CircleCI parameter substitution for those variables
python3 ${CIRCLE_WORKING_DIRECTORY}/src/python-scripts/test_splitter.py \
    --action split_and_run \
    --test-pattern "${TEST_PATTERN:-<< parameters.test-pattern >>}" \
    --framework "${FRAMEWORK:-<< parameters.framework >>}" \
    --splitting-strategy "${SPLIT_METHOD:-<< parameters.split-method >>}"

# # Call the Python script directly
# python3 "$PYTHON_SCRIPTS_DIR/test_splitter.py" \
#     --action split_and_run \
#     ${FRAMEWORK:+--framework "$FRAMEWORK"} \
#     ${TEST_PATTERN:+--test-pattern "$TEST_PATTERN"} \
#     ${SPLITTING_STRATEGY:+--splitting-strategy "$SPLITTING_STRATEGY"} \
#     ${TEST_COMMAND:+--test-command "$TEST_COMMAND"} \
#     ${STORE_RESULTS:+--store-results} \
#     ${RESULTS_PATH:+--results-path "$RESULTS_PATH"}

# # Store test splits (if generated)
# if [ -f "test-splits.json" ]; then
#   cp test-splits.json "${CIRCLE_WORKING_DIRECTORY}/test-splits.json"
# fi

echo "Test splitting for parallel execution completed"
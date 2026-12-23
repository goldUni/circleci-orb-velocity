#!/bin/bash
set -e

# Combine test results from parallel test runs

echo "Combining test results..."

# Determine the path to the Python script
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_SCRIPTS_DIR="$SCRIPT_DIR/../../../python-scripts"

echo "Calling test results combiner Python script..."

# Call the Python script directly with CircleCI parameter substitution
python3 "$PYTHON_SCRIPTS_DIR/test_results_combiner.py" \
    --framework "<< parameters.test-framework >>" \
    --parallel-workers "<< parameters.parallel-workers >>" \
    ${RESULT_DIRS_PATTERN:+--result-dirs-pattern "$RESULT_DIRS_PATTERN"} \
    ${OUTPUT_DIR:+--output-dir "$OUTPUT_DIR"} \
    ${CLEANUP_INDIVIDUAL_RESULTS:+--cleanup-individual}

echo "✅ Test results combined successfully in combined-test-results/"
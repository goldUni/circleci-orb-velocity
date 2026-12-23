#!/bin/bash
set -e

echo "Starting advanced security scanning..."

# Create security scanning results directory
mkdir -p security-scan-results

# Debug: Check if Python scripts directory exists
echo "Debug: Checking for Python scripts directory..."
echo "CIRCLE_WORKING_DIRECTORY: ${CIRCLE_WORKING_DIRECTORY}"
echo "Current directory: $(pwd)"
ls -la ${CIRCLE_WORKING_DIRECTORY}/src/ || echo "src directory not found"
ls -la ${CIRCLE_WORKING_DIRECTORY}/src/python-scripts/ || echo "python-scripts directory not found"

echo "Calling security scanner Python script..."

# Call the Python script (extracted by setup_orb_environment)
python3 ${CIRCLE_WORKING_DIRECTORY}/src/python-scripts/security_scanner.py \
    ${FRAMEWORK:+--framework "$FRAMEWORK"} \
    ${ENABLE_SAST:+--enable-sast} \
    ${ENABLE_DEPENDENCY_SCAN:+--enable-dependency-scan} \
    ${ENABLE_SECRETS_SCAN:+--enable-secrets-scan} \
    ${FAIL_ON_HIGH:+--fail-on-high} \
    ${FAIL_ON_MEDIUM:+--fail-on-medium} \
    ${OUTPUT_FORMAT:+--output-format "$OUTPUT_FORMAT"}


# # Call the Python script directly
# python3 "$PYTHON_SCRIPTS_DIR/security_scanner.py" \
#     ${FRAMEWORK:+--framework "$FRAMEWORK"} \
#     ${ENABLE_SAST:+--enable-sast} \
#     ${ENABLE_DEPENDENCY_SCAN:+--enable-dependency-scan} \
#     ${ENABLE_SECRETS_SCAN:+--enable-secrets-scan} \
#     ${OUTPUT_FORMAT:+--output-format "$OUTPUT_FORMAT"}

echo "Advanced security scanning completed"
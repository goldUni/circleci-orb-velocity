#!/bin/bash
set -eo pipefail

# Build application based on detected framework

echo "Building application..."

# Debug: Check if Python scripts directory exists
echo "Debug: Checking for Python scripts directory..."
echo "CIRCLE_WORKING_DIRECTORY: ${CIRCLE_WORKING_DIRECTORY}"
echo "Current directory: $(pwd)"
ls -la ${CIRCLE_WORKING_DIRECTORY}/src/ || echo "src directory not found"
ls -la ${CIRCLE_WORKING_DIRECTORY}/src/python-scripts/ || echo "python-scripts directory not found"

echo "Calling application builder Python script..."

# Call the Python script (extracted by setup_orb_environment)
python3 ${CIRCLE_WORKING_DIRECTORY}/src/python-scripts/application_builder.py \
    ${FRAMEWORK:+--framework "$FRAMEWORK"} \
    ${BUILD_COMMAND:+--build-command "$BUILD_COMMAND"} \
    ${ENABLE_OPTIMIZATION:+--enable-optimization} \
    ${GENERATE_ARTIFACTS:+--generate-artifacts} \
    --output-format text

echo "✓ Build completed successfully"
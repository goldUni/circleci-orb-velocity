#!/bin/bash
set -e

# Install project dependencies using advanced Python dependency installer

echo "Installing project dependencies..."

# Debug: Check if Python scripts directory exists
echo "Debug: Checking for Python scripts directory..."
echo "CIRCLE_WORKING_DIRECTORY: ${CIRCLE_WORKING_DIRECTORY}"
echo "Current directory: $(pwd)"
ls -la ${CIRCLE_WORKING_DIRECTORY}/src/ || echo "src directory not found"
ls -la ${CIRCLE_WORKING_DIRECTORY}/src/python-scripts/ || echo "python-scripts directory not found"

echo "Calling dependency installer Python script..."

# Call the Python script (extracted by setup_orb_environment)
python3 ${CIRCLE_WORKING_DIRECTORY}/src/python-scripts/dependency_installer.py \
    ${DETECTED_FRAMEWORK:+--framework "$DETECTED_FRAMEWORK"} \
    ${GLOBAL_PACKAGES:+--global-packages "$GLOBAL_PACKAGES"} \
    $([ "<< parameters.verify-installation >>" = "true" ] && echo "--verify-installation" || echo "--no-verify") \
    $([ "<< parameters.clean-cache >>" = "true" ] && echo "--clean-cache") \
    $([ "<< parameters.skip-dev-dependencies >>" = "true" ] && echo "--no-dev-dependencies") \
    --output-format text

echo "✅ Dependency installation completed successfully"

# Export environment variable for subsequent steps
echo "export DEPENDENCIES_INSTALLED=true" >> "$BASH_ENV"
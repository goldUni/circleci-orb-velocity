#!/bin/bash
set -eo pipefail

# Restore dependencies cache using advanced Python dependency manager

echo "Restoring dependencies cache..."

# Debug: Check if Python scripts directory exists
echo "Debug: Checking for Python scripts directory..."
echo "CIRCLE_WORKING_DIRECTORY: ${CIRCLE_WORKING_DIRECTORY}"
echo "Current directory: $(pwd)"
ls -la ${CIRCLE_WORKING_DIRECTORY}/src/ || echo "src directory not found"
ls -la ${CIRCLE_WORKING_DIRECTORY}/src/python-scripts/ || echo "python-scripts directory not found"

echo "Calling dependency manager Python script..."

# Call the Python script (extracted by setup_orb_environment)
python3 ${CIRCLE_WORKING_DIRECTORY}/src/python-scripts/dependency_manager.py \
    --action restore_cache \
    --framework "<< parameters.framework >>" \
    --cache-version "<< parameters.cache-version >>" \
    $([ "<< parameters.validate-dependencies >>" = "true" ] && echo "--validate-dependencies")

echo "✓ Dependencies cache restore completed successfully"
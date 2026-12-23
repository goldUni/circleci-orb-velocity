#!/bin/bash
set -e

echo "Starting application health check..."

# Debug: Check if Python scripts directory exists
echo "Debug: Checking for Python scripts directory..."
echo "CIRCLE_WORKING_DIRECTORY: ${CIRCLE_WORKING_DIRECTORY}"
echo "Current directory: $(pwd)"
ls -la ${CIRCLE_WORKING_DIRECTORY}/src/ || echo "src directory not found"
ls -la ${CIRCLE_WORKING_DIRECTORY}/src/python-scripts/ || echo "python-scripts directory not found"

echo "Calling health checker Python script..."

# Call the Python script (extracted by setup_orb_environment)
python3 ${CIRCLE_WORKING_DIRECTORY}/src/python-scripts/health_checker.py \
    --endpoint-url "<< parameters.endpoint-url >>" \
    --timeout-seconds "<< parameters.timeout-seconds >>" \
    --retry-attempts "<< parameters.retry-attempts >>" \
    --retry-delay-seconds "<< parameters.retry-delay-seconds >>" \
    --expected-status-code "<< parameters.expected-status-code >>" \
    ${CHECK_DEPENDENCIES:+--check-dependencies}

echo "✓ Application health check completed"
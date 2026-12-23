#!/bin/bash
set -e

echo "Starting performance monitoring..."

# Debug: Check if Python scripts directory exists
echo "Debug: Checking for Python scripts directory..."
echo "CIRCLE_WORKING_DIRECTORY: ${CIRCLE_WORKING_DIRECTORY}"
echo "Current directory: $(pwd)"
ls -la ${CIRCLE_WORKING_DIRECTORY}/src/ || echo "src directory not found"
ls -la ${CIRCLE_WORKING_DIRECTORY}/src/python-scripts/ || echo "python-scripts directory not found"

echo "Calling performance monitor Python script..."

# Call the Python script (extracted by setup_orb_environment)
python3 ${CIRCLE_WORKING_DIRECTORY}/src/python-scripts/performance_monitor.py \
    --action "<< parameters.action >>" \
    ${PHASE_NAME:+--phase-name "<< parameters.phase-name >>"} \
    ${PARALLEL_JOBS:+--parallel-jobs "$PARALLEL_JOBS"} \
    ${TOTAL_TIME:+--total-time "$TOTAL_TIME"} \
    ${SEQUENTIAL_TIME:+--sequential-time "$SEQUENTIAL_TIME"} \
    ${SEQUENTIAL_TIME:+--sequential-time "$SEQUENTIAL_TIME"} \
    ${CACHE_HIT_RATIO:+--cache-hit-ratio "$CACHE_HIT_RATIO"} \
    ${CACHE_SIZE_MB:+--cache-size-mb "$CACHE_SIZE_MB"} \
    ${DEPLOYMENT_SUCCESS:+--deployment-success} \
    ${DEPLOYMENT_TARGET:+--deployment-target "$DEPLOYMENT_TARGET"}

echo "✓ Performance monitoring completed"
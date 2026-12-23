#!/bin/bash
# Generated from: src/jobs/parallel-testing.yml
# Step: Setup parallel testing environment
set -e

echo "Setting up parallel testing with ${TEST_PARALLELISM} processes"
echo "Framework: ${FRAMEWORK}"
echo "Splitting strategy: ${TEST_SPLITTING_STRATEGY}"

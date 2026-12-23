#!/bin/bash
# Generated from: src/jobs/matrix-testing.yml
# Step: Setup matrix testing configuration
set -e

echo "Setting up matrix testing for ${FRAMEWORK}"
echo "Node versions: ${NODE_VERSIONS}"
echo "Python versions: ${PYTHON_VERSIONS}"
echo "Java versions: ${JAVA_VERSIONS}"
echo "OS matrix: ${OS_MATRIX}"

# Create matrix configuration
mkdir -p matrix-config
echo "Matrix testing configuration created"

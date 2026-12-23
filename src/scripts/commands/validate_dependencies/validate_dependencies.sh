#!/bin/bash
set -e

echo "Validating dependencies..."

# Determine the path to the Python script
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_SCRIPTS_DIR="$SCRIPT_DIR/../../../python-scripts"

echo "Calling dependency manager Python script..."

# Call the Python script directly
python3 "$PYTHON_SCRIPTS_DIR/dependency_manager.py" \
    --action validate \
    --framework "${FRAMEWORK:-<< parameters.framework >>}" \
    ${CHECK_VULNERABILITIES:+--check-security} \
    ${CHECK_OUTDATED:+--check-outdated}

echo "Dependency validation completed"

# # Call the Python script directly
# python3 "$PYTHON_SCRIPTS_DIR/dependency_manager.py" \
#     --action validate \
#     ${FRAMEWORK:+--framework "$FRAMEWORK"} \
#     ${CHECK_SECURITY:+--check-security} \
#     ${CHECK_OUTDATED:+--check-outdated}

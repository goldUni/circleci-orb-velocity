#!/bin/bash
# Generated from: commands/dependency_stats/stats.sh
# Step: Dependency Management - stats
set -e

echo "Getting dependency statistics..."

# Determine the path to the Python script
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_SCRIPTS_DIR="$SCRIPT_DIR/../../../python-scripts"

echo "Calling dependency manager Python script..."

# Call the Python script directly
python3 "$PYTHON_SCRIPTS_DIR/dependency_manager.py" \
    --action stats \
    ${FRAMEWORK:+--framework "$FRAMEWORK"}

echo "✓ Dependency statistics completed"
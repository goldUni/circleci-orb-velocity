#!/bin/bash
set -e

# Detect project framework using advanced Python framework detector

echo "Detecting project framework..."

# Debug: Check if Python scripts directory exists
echo "Debug: Checking for Python scripts directory..."
echo "CIRCLE_WORKING_DIRECTORY: ${CIRCLE_WORKING_DIRECTORY}"
echo "Current directory: $(pwd)"
ls -la ${CIRCLE_WORKING_DIRECTORY}/src/ || echo "src directory not found"
ls -la ${CIRCLE_WORKING_DIRECTORY}/src/python-scripts/ || echo "python-scripts directory not found"

echo "Calling framework detector Python script..."

# Call the Python script (extracted by setup_orb_environment)
python3 ${CIRCLE_WORKING_DIRECTORY}/src/python-scripts/framework_detector.py \
    --project-path . \
    --scan-depth "<< parameters.scan-depth >>" \
    $([ "<< parameters.include-dependencies >>" = "true" ] && echo "--include-dependencies") \
    $([ "<< parameters.cache-results >>" = "true" ] && echo "--cache-results") \
    --output-format "<< parameters.output-format >>" \
    --output-dir framework-detection-results

# Extract results from the generated JSON file for environment variables
if [ -f "framework-detection-results/detection.json" ]; then
    # Parse JSON results using python for reliable extraction
    DETECTION_RESULTS=$(python3 -c "
import json
try:
    with open('framework-detection-results/detection.json', 'r') as f:
        data = json.load(f)
    print(f\"PRIMARY_FRAMEWORK={data.get('primary_framework', '')}\\n\" + 
          f\"BUILD_TOOL={data.get('build_tool', '')}\\n\" + 
          f\"PACKAGE_MANAGER={data.get('package_manager', '')}\\n\" + 
          f\"RUNTIME={data.get('runtime', '')}\")
except:
    print('PRIMARY_FRAMEWORK=\\nBUILD_TOOL=\\nPACKAGE_MANAGER=\\nRUNTIME=')
")

    # Set environment variables for subsequent steps
    echo "$DETECTION_RESULTS" | while IFS='=' read -r key value; do
        if [ -n "$key" ] && [ -n "$value" ]; then
            echo "export DETECTED_FRAMEWORK=$value" >> "$BASH_ENV"
            echo "export $key=$value" >> "$BASH_ENV"
        fi
    done
fi

echo "✅ Framework detection completed successfully"
echo "Results saved to framework-detection-results/"
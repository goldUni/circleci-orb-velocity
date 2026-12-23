#!/bin/bash
set -e

# Set up Python environment using advanced Python environment setup module

echo "Setting up Python environment..."

# Use the correct path to Python scripts extracted by setup_orb_environment
echo "Calling Python environment setup script..."

# Call the Python script directly with CircleCI parameter substitution
python3 ${CIRCLE_WORKING_DIRECTORY}/src/python-scripts/python_environment_setup.py \
    --python-version "<< parameters.python-version >>" \
    ${INSTALL_EXTRA_PACKAGES:+--install-extra-packages "$INSTALL_EXTRA_PACKAGES"} \
    $([ "<< parameters.create-virtual-env >>" = "true" ] && echo "--virtual-env") \
    ${VIRTUAL_ENV_NAME:+--virtual-env-name "$VIRTUAL_ENV_NAME"} \
    ${OPTIMIZATION_LEVEL:+--optimization-level "$OPTIMIZATION_LEVEL"} \
    --output-format text

echo "✅ Python environment setup completed successfully"
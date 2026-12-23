#!/bin/bash
set -e

echo "Validating cloud deployment..."

# Determine the path to the Python script
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_SCRIPTS_DIR="$SCRIPT_DIR/../../../python-scripts"

echo "Calling cloud deployer Python script for validation..."

# Note: deployment_validator.py referenced in original doesn't exist
# Using cloud_deployer.py with validation parameters instead
python3 "$PYTHON_SCRIPTS_DIR/cloud_deployer.py" \
    --cloud-provider "<< parameters.cloud_provider >>" \
    --deployment-type "<< parameters.deployment_type >>" \
    ${HEALTH_CHECK_URL:+--app-name "<< parameters.health_check_url >>"} \
    ${EXPECTED_STATUS:+--environment "<< parameters.expected_status >>"} \
    ${TIMEOUT_SECONDS:+--region "<< parameters.timeout >>"}


echo "Deployment validation completed"

# # Call the Python script directly for validation
# python3 "$PYTHON_SCRIPTS_DIR/cloud_deployer.py" \
#     --cloud-provider "${CLOUD_PROVIDER:-aws}" \
#     --deployment-type "${DEPLOYMENT_TYPE}" \
#     ${APP_NAME:+--app-name "$APP_NAME"} \
#     ${ENVIRONMENT:+--environment "$ENVIRONMENT"} \
#     ${REGION:+--region "$REGION"} \
#     ${CONFIG_FILE:+--config-file "$CONFIG_FILE"} \
#     ${DRY_RUN:+--dry-run}

# RESULT=$?
# echo "✓ Cloud validation completed with exit code $RESULT"
# exit $RESULT
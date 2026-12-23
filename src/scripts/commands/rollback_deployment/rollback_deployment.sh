#!/bin/bash
set -e

# Rollback cloud deployment using advanced Python cloud deployer

echo "Rolling back cloud deployment..."

# Determine the path to the Python script
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_SCRIPTS_DIR="$SCRIPT_DIR/../../../python-scripts"

echo "Calling cloud deployer Python script for rollback..."

# Call the Python script directly with CircleCI parameter substitution
python3 "$PYTHON_SCRIPTS_DIR/cloud_deployer.py" \
    --cloud-provider "<< parameters.cloud-provider >>" \
    --deployment-type "<< parameters.deployment-type >>" \
    --rollback \
    ${APP_NAME:+--app-name "$APP_NAME"} \
    ${ENVIRONMENT:+--environment "$ENVIRONMENT"} \
    ${REGION:+--region "$REGION"} \
    ${CONFIG_FILE:+--config-file "$CONFIG_FILE"} \
    $([ "<< parameters.wait-for-completion >>" = "true" ] && echo "--wait") \
    $([ "<< parameters.dry-run >>" = "true" ] && echo "--dry-run")

RESULT=$?
if [ $RESULT -eq 0 ]; then
    echo "Cloud deployment rollback completed successfully"
else
    echo "Cloud deployment rollback failed with exit code $RESULT"
fi
exit $RESULT

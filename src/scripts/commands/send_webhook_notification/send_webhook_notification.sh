#!/bin/bash
set -e

# Send webhook notification using advanced Python notification sender

echo "Sending webhook notification..."

# Determine the path to the Python script
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_SCRIPTS_DIR="$SCRIPT_DIR/../../../python-scripts"

echo "Calling notification sender Python script..."

# Call the Python script directly with CircleCI parameter substitution
python3 "$PYTHON_SCRIPTS_DIR/notification_sender.py" \
    --notification-type webhook \
    --webhook-url "<< parameters.webhook-url >>" \
    --status "<< parameters.status >>" \
    --custom-message "<< parameters.custom-message >>" \
    $([ "<< parameters.include-test-results >>" = "true" ] && echo "--include-test-results") \
    $([ "<< parameters.include-security-results >>" = "true" ] && echo "--include-security-results") \
    $([ "<< parameters.include-deployment-info >>" = "true" ] && echo "--include-deployment-info") \
    $([ "<< parameters.include-performance-metrics >>" = "true" ] && echo "--include-performance-metrics")



# # Call the Python script directly
# python3 "$PYTHON_SCRIPTS_DIR/notification_sender.py" \
#     --notification-type webhook \
#     ${WEBHOOK_URL:+--webhook-url "$WEBHOOK_URL"} \
#     ${STATUS:+--status "$STATUS"} \
#     ${CUSTOM_MESSAGE:+--custom-message "$CUSTOM_MESSAGE"} \
#     ${INCLUDE_TEST_RESULTS:+--include-test-results} \
#     ${INCLUDE_SECURITY_RESULTS:+--include-security-results} \
#     ${INCLUDE_DEPLOYMENT_INFO:+--include-deployment-info} \
#     ${INCLUDE_PERFORMANCE_METRICS:+--include-performance-metrics}

echo "Webhook notification sent successfully"
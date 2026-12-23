#!/bin/bash
set -e

# Send email notification using advanced Python notification sender

echo "Sending email notification..."

# Determine the path to the Python script
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_SCRIPTS_DIR="$SCRIPT_DIR/../../../python-scripts"

echo "Calling notification sender Python script..."

# Call the Python script directly with CircleCI parameter substitution
python3 "$PYTHON_SCRIPTS_DIR/notification_sender.py" \
    --notification-type email \
    --email-provider "<< parameters.provider >>" \
    --to-email "<< parameters.to-email >>" \
    --from-email "<< parameters.from-email >>" \
    --email-subject "<< parameters.subject >>" \
    --status "<< parameters.status >>" \
    --custom-message "<< parameters.custom-message >>" \
    $([ "<< parameters.include-test-results >>" = "true" ] && echo "--include-test-results") \
    $([ "<< parameters.include-security-results >>" = "true" ] && echo "--include-security-results") \
    $([ "<< parameters.include-deployment-info >>" = "true" ] && echo "--include-deployment-info") \
    $([ "<< parameters.include-performance-metrics >>" = "true" ] && echo "--include-performance-metrics")

# # Call the Python script directly
# python3 "$PYTHON_SCRIPTS_DIR/notification_sender.py" \
#     --notification-type email \
#     ${TO_EMAIL:+--to-email "$TO_EMAIL"} \
#     ${FROM_EMAIL:+--from-email "$FROM_EMAIL"} \
#     ${EMAIL_SUBJECT:+--email-subject "$EMAIL_SUBJECT"} \
#     ${EMAIL_PROVIDER:+--email-provider "$EMAIL_PROVIDER"} \
#     ${STATUS:+--status "$STATUS"} \
#     ${CUSTOM_MESSAGE:+--custom-message "$CUSTOM_MESSAGE"} \
#     ${INCLUDE_TEST_RESULTS:+--include-test-results} \
#     ${INCLUDE_SECURITY_RESULTS:+--include-security-results} \
#     ${INCLUDE_DEPLOYMENT_INFO:+--include-deployment-info} \
#     ${INCLUDE_PERFORMANCE_METRICS:+--include-performance-metrics}

echo "Email notification sent successfully"
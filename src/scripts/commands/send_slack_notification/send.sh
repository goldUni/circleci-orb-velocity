#!/bin/bash
# Generated from: src/commands/send_slack_notification.yml
# Step: Send Slack Notification
set -e

echo "Sending Slack notification..."

# Determine the path to the Python script
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_SCRIPTS_DIR="$SCRIPT_DIR/../../../python-scripts"

echo "Calling notification sender Python script..."

# Call the Python script directly
python3 "$PYTHON_SCRIPTS_DIR/notification_sender.py" \
    --notification-type slack \
    ${WEBHOOK_URL:+--webhook-url "$WEBHOOK_URL"} \
    ${STATUS:+--status "$STATUS"} \
    ${CUSTOM_MESSAGE:+--custom-message "$CUSTOM_MESSAGE"} \
    ${INCLUDE_TEST_RESULTS:+--include-test-results} \
    ${INCLUDE_SECURITY_RESULTS:+--include-security-results} \
    ${INCLUDE_DEPLOYMENT_INFO:+--include-deployment-info} \
    ${INCLUDE_PERFORMANCE_METRICS:+--include-performance-metrics} \
    ${MENTION_CHANNEL:+--mention-channel} \
    ${THREAD_TS:+--thread-ts "$THREAD_TS"}

echo "✓ Slack notification sent"
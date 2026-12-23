#!/bin/bash
set -e

# Set Slack webhook URL environment variable

echo "Setting Slack webhook URL..."

# Set the webhook URL in the environment
echo "export SLACK_WEBHOOK_URL=<< parameters.webhook-url >>" >> "$BASH_ENV"

# Validate the webhook URL format
# shellcheck disable=SC2050
if [[ "<< parameters.webhook-url >>" =~ ^https://hooks\.slack\.com/services/ ]]; then
    echo "✅ Valid Slack webhook URL format"
else
    echo "⚠️  Warning: Webhook URL may not be a valid Slack webhook format"
fi

echo "SLACK_WEBHOOK_URL environment variable set successfully"
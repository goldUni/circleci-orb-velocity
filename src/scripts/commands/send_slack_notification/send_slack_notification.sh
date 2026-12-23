#!/bin/bash
set -eo pipefail

# Send Slack notification using advanced Python notification sender

echo "Sending Slack notification..."

echo "Calling notification sender Python script..."

THREAD_TS="<< parameters.thread-ts >>"
EXTRA_ARGS=""
if [ "<< parameters.include-test-results >>" = "true" ]; then
    EXTRA_ARGS="${EXTRA_ARGS} --include-test-results"
fi
if [ "<< parameters.include-security-results >>" = "true" ]; then
    EXTRA_ARGS="${EXTRA_ARGS} --include-security-results"
fi
if [ "<< parameters.include-deployment-info >>" = "true" ]; then
    EXTRA_ARGS="${EXTRA_ARGS} --include-deployment-info"
fi
if [ "<< parameters.include-performance-metrics >>" = "true" ]; then
    EXTRA_ARGS="${EXTRA_ARGS} --include-performance-metrics"
fi
if [ "<< parameters.mention-channel >>" = "true" ]; then
    EXTRA_ARGS="${EXTRA_ARGS} --mention-channel"
fi
if [ -n "${THREAD_TS}" ]; then
    EXTRA_ARGS="${EXTRA_ARGS} --thread-ts ${THREAD_TS}"
fi

# Call the Python script (extracted by setup_orb_environment)
python3 "${CIRCLE_WORKING_DIRECTORY}/src/python-scripts/notification_sender.py" \
    --notification-type slack \
    --webhook-url "<< parameters.webhook-url >>" \
    --status "<< parameters.status >>" \
    --custom-message "<< parameters.custom-message >>" \
    ${EXTRA_ARGS}

echo "Slack notification sent successfully"

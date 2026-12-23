#!/bin/bash
set -e

# Setup application monitoring using advanced Python monitoring setup

echo "Setting up application monitoring..."

# Determine the path to the Python script
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_SCRIPTS_DIR="$SCRIPT_DIR/../../../python-scripts"

echo "Calling monitoring setup Python script..."

# Call the Python script directly with CircleCI parameter substitution
python3 "$PYTHON_SCRIPTS_DIR/monitoring_setup.py" \
    --environment "<< parameters.environment >>" \
    --metrics-provider "<< parameters.metrics-provider >>" \
    --logging-provider "<< parameters.logging-provider >>" \
    $([ "<< parameters.enable-metrics >>" = "true" ] && echo "--enable-metrics") \
    $([ "<< parameters.enable-logging >>" = "true" ] && echo "--enable-logging") \
    $([ "<< parameters.enable-tracing >>" = "true" ] && echo "--enable-tracing") \
    ${HEALTH_CHECK_ENDPOINT:+--health-check-endpoint "$HEALTH_CHECK_ENDPOINT"} \
    ${READINESS_CHECK_ENDPOINT:+--readiness-check-endpoint "$READINESS_CHECK_ENDPOINT"} \
    ${METRICS_PORT:+--metrics-port "$METRICS_PORT"} \
    ${LOGGING_LEVEL:+--logging-level "$LOGGING_LEVEL"} \
    ${RETENTION_DAYS:+--retention-days "$RETENTION_DAYS"}

RESULT=$?
if [ $RESULT -eq 0 ]; then
    echo "✅ Application monitoring setup completed successfully"
else
    echo "❌ Application monitoring setup failed with exit code $RESULT"
fi
exit $RESULT
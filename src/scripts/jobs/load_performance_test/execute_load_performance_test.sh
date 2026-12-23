#!/bin/bash
set -e

# Execute load performance test

echo "Starting load performance test..."

# Set test configuration
export K6_OUT=json=load-test-results.json

# Run k6 load test with real-time monitoring if enabled
# shellcheck disable=SC2050
if [ "<< parameters.enable-real-time-monitoring >>" = "true" ]; then
    echo "Running load test with real-time monitoring..."
    if k6 run --out json=load-test-results.json --summary-trend-stats="avg,min,med,max,p(90),p(95),p(99)" load-test.js; then
        echo "Load test completed successfully"
    else
        echo "Load test failed"
        exit 1
    fi
else
    echo "Running load test..."
    if k6 run --out json=load-test-results.json load-test.js; then
        echo "Load test completed successfully"
    else
        echo "Load test failed"
        exit 1
    fi
fi

# Save test metadata
cat > load-test-metadata.json << EOF
{
  "target_url": "<< parameters.target-url >>",
  "load_pattern": "<< parameters.load-pattern >>",
  "max_concurrent_users": << parameters.max-concurrent-users >>,
  "test_duration": "<< parameters.test-duration >>",
  "response_time_sla": "<< parameters.response-time-sla >>",
  "throughput_target": << parameters.throughput-target >>,
  "error_rate_threshold": << parameters.error-rate-threshold >>,
  "timestamp": "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
}
EOF

echo "Load test execution completed"
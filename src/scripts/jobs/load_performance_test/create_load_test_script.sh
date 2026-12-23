#!/bin/bash
set -e

# Create load test script

echo "Creating load test script..."

# Create k6 test script based on parameters
cat > load-test.js << 'EOF'
import http from 'k6/http';
import { check, sleep } from 'k6';
import { Rate } from 'k6/metrics';

export let errorRate = new Rate('errors');

export let options = {
  stages: [
EOF

# Add stages based on load pattern
# shellcheck disable=SC2194
case "<< parameters.load-pattern >>" in
  "constant")
    cat >> load-test.js << 'EOF'
    { duration: '<< parameters.test-duration >>', target: << parameters.max-concurrent-users >> },
EOF
    ;;
  "ramp-up")
    cat >> load-test.js << 'EOF'
    { duration: '<< parameters.ramp-up-duration >>', target: << parameters.max-concurrent-users >> },
    { duration: '<< parameters.test-duration >>', target: << parameters.max-concurrent-users >> },
    { duration: '1m', target: 0 },
EOF
    ;;
  "spike")
    cat >> load-test.js << 'EOF'
    { duration: '1m', target: 100 },
    { duration: '30s', target: << parameters.max-concurrent-users >> },
    { duration: '1m', target: 100 },
    { duration: '1m', target: 0 },
EOF
    ;;
  "stress")
    cat >> load-test.js << 'EOF'
    { duration: '2m', target: 100 },
    { duration: '5m', target: 200 },
    { duration: '2m', target: << parameters.max-concurrent-users >> },
    { duration: '5m', target: << parameters.max-concurrent-users >> },
    { duration: '2m', target: 0 },
EOF
    ;;
  "volume")
    cat >> load-test.js << 'EOF'
    { duration: '<< parameters.test-duration >>', target: << parameters.max-concurrent-users >> },
EOF
    ;;
esac

cat >> load-test.js << 'EOF'
  ],
  thresholds: {
    'http_req_duration': ['p(95)<< parameters.response-time-sla >>'],
    'http_req_rate': ['rate>><< parameters.throughput-target >>'],
    'errors': ['rate<<< parameters.error-rate-threshold >>%'],
  },
};

export default function() {
  let response = http.get('<< parameters.target-url >>');
  
  let checkRes = check(response, {
    'status is 200': (r) => r.status === 200,
    'response time < << parameters.response-time-sla >>': (r) => r.timings.duration < parseFloat('<< parameters.response-time-sla >>'.replace('s', '')) * 1000,
  });
  
  errorRate.add(!checkRes);
  
  sleep(1);
}
EOF

echo "Load test script created: load-test.js"
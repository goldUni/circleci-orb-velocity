#!/bin/bash
set -e

# Generate performance report

echo "Generating detailed performance report..."

# Create results directory
mkdir -p load-performance-results

# Generate comprehensive report
cat > load-performance-results/detailed-report.txt << EOF
# Detailed Load Test Performance Report

Generated: $(date)

## Executive Summary
This report contains detailed analysis of the load test performed on << parameters.target-url >>

## Test Configuration Details
- Target URL: << parameters.target-url >>
- Load Testing Pattern: << parameters.load-pattern >>
- Maximum Concurrent Users: << parameters.max-concurrent-users >>
- Test Duration: << parameters.test-duration >>
- Ramp-up Duration: << parameters.ramp-up-duration >>
- Response Time SLA: << parameters.response-time-sla >>
- Throughput Target: << parameters.throughput-target >> requests/second
- Error Rate Threshold: << parameters.error-rate-threshold >>%
- Real-time Monitoring: << parameters.enable-real-time-monitoring >>

EOF

# Add detailed metrics if results exist
if [ -f "load-test-results.json" ]; then
    echo "## Detailed Performance Metrics >> load-performance-results/detailed-report.txt"
    
    # Extract comprehensive metrics
    echo "### HTTP Request Duration >> load-performance-results/detailed-report.txt"
    jq -r '.metrics.http_req_duration.values | to_entries[] | "- \(.key): \(.value)ms"' load-test-results.json >> load-performance-results/detailed-report.txt
    
    echo " >> load-performance-results/detailed-report.txt"
    echo "### HTTP Request Rate >> load-performance-results/detailed-report.txt"
    jq -r '.metrics.http_req_rate.values | to_entries[] | "- \(.key): \(.value) req/s"' load-test-results.json >> load-performance-results/detailed-report.txt
    
    echo " >> load-performance-results/detailed-report.txt"
    echo "### Error Analysis >> load-performance-results/detailed-report.txt"
    jq -r '.metrics.errors.values | to_entries[] | "- \(.key): \(.value)"' load-test-results.json >> load-performance-results/detailed-report.txt
fi

# Add performance recommendations
cat >> load-performance-results/detailed-report.txt << EOF

## Performance Optimization Recommendations

Based on the load test results, consider the following optimizations:

- Monitor database query performance and add indexes where needed
- Implement connection pooling for database connections
- Add caching layer for frequently accessed data
- Consider horizontal scaling if CPU/memory utilization is high
- Optimize API response payloads to reduce bandwidth usage
- Implement rate limiting to prevent system overload
- Add monitoring and alerting for production systems
- Consider CDN implementation for static assets

## Next Steps

1. Review application logs during test execution
2. Analyze system resource utilization (CPU, memory, disk I/O)
3. Identify bottlenecks in application components
4. Implement recommended optimizations
5. Re-run load tests to validate improvements

EOF

echo "Detailed performance report generated: load-performance-results/detailed-report.txt"

# Generate HTML report if possible
if command -v pandoc &> /dev/null; then
    echo "Generating HTML report..."
    pandoc load-performance-results/detailed-report.txt -o load-performance-results/detailed-report.html
    echo "HTML report generated: load-performance-results/detailed-report.html"
fi
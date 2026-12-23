#!/bin/bash
# shellcheck disable=SC2129
# shellcheck disable=SC2129
# Generated from: src/jobs/security-comprehensive.yml
# Step: Generate security report
set -e
echo "Generating comprehensive security report..."
mkdir -p security-reports
echo "Security scan completed at $(date) > security-reports/summary.txt"
{
  echo "Framework: ${FRAMEWORK} "
  echo "SAST enabled: ${ENABLE_SAST} "
  echo "Dependency scan enabled: ${ENABLE_DEPENDENCY_SCAN} "
  echo "Secrets scan enabled: ${ENABLE_SECRETS_SCAN} "
} >> security-reports/summary.txt

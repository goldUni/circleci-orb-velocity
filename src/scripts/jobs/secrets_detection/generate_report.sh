#!/bin/bash
# Generated from: jobs/secrets_detection/generate_report.sh\n# Step: Security - generate_report
set -e

mkdir -p secrets-reports
echo "Secrets detection completed at $(date) > secrets-reports/summary.txt"
echo "Scan history enabled: ${SCAN_HISTORY:-false} >> secrets-reports/summary.txt"

# Count potential secrets found
if [ -f secrets-baseline.json ]; then
  echo "Potential secrets in codebase: $(wc -l < secrets-baseline.json) >> secrets-reports/summary.txt"
fi

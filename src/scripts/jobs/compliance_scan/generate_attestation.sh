#!/bin/bash
# Generated from: jobs/compliance_scan/generate_attestation.sh\n# Step: Compliance - generate_attestation
set -e

echo "COMPLIANCE ATTESTATION > compliance-reports/attestation.txt"
echo "Standard: ${COMPLIANCE_STANDARD:-owasp-top10} >> compliance-reports/attestation.txt"
echo "Scan Date: $(date) >> compliance-reports/attestation.txt"
echo "Repository: $CIRCLE_PROJECT_REPONAME >> compliance-reports/attestation.txt"

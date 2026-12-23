#!/bin/bash
set -e

echo "Running complete orb validation..."

# YAML validation
echo "=== YAML Validation ==="
find src -name "*.yml" -o -name "*.yaml" | while read -r file; do
    echo "Checking $file"
    yamllint "$file"
done

# Python validation
echo -e "\n=== Python Validation ==="
black --check src/python-scripts/
pylint src/python-scripts/*.py
mypy src/python-scripts/

# Embedding validation
echo -e "\n=== Embedding Validation ==="
python tools/validate_embeddings.py

# Orb structure validation
echo -e "\n=== Orb Structure Validation ==="
circleci orb validate src/@orb.yml

# Security checks
echo -e "\n=== Security Validation ==="
# Check for secrets
if grep -r -E "(password|secret|key|token)\\s*[:=]\\s*[\"'][^\"']+[\"']" src/; then
    echo "WARNING: Potential secrets found"
fi

echo -e "\n✓ All validations passed"
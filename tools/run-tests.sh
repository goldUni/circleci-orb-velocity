#!/bin/bash
set -e

# Run all tests
echo "Running complete test suite..."

# Unit tests
echo "=== Unit Tests ==="
cd tests/python
pytest -v --cov=../../src/python-scripts

# Integration tests
echo -e "\n=== Integration Tests ==="
cd ../integration
pytest -v

# End-to-end tests
echo -e "\n=== End-to-End Tests ==="
cd ../end-to-end
./validate-e2e.py

echo -e "\n✓ All tests passed"
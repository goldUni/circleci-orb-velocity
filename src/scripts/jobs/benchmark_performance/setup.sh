#!/bin/bash
# Generated from: src/jobs/benchmark-performance.yml
# Step: setup
set -e

echo "Setting up performance benchmarking for \${FRAMEWORK}"
echo "Benchmark type: \${BENCHMARK_TYPE}"
echo "Baseline comparison: \${BASELINE_COMPARISON}"

# Install performance monitoring tools
npm install -g clinic autocannon
pip install memory-profiler py-spy

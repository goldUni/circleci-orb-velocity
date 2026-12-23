#!/usr/bin/env python3
"""Generate job reference documentation from orb source"""

import os
from pathlib import Path

import yaml


def generate_job_docs():
    """Generate markdown documentation for all jobs"""

    jobs_dir = Path('src/jobs')
    output = ["# Velocity Orb Job Reference\n\n"]

    # Get all job files
    job_files = sorted(jobs_dir.glob('*.yml'))

    for job_file in job_files:
        with open(job_file, 'r') as f:
            job_data = yaml.safe_load(f)

        job_name = job_file.stem
        output.append(f"## `{job_name}`\n\n")

        # Description
        if 'description' in job_data:
            output.append(f"{job_data['description']}\n\n")

        # Parameters
        if 'parameters' in job_data:
            output.append("### Parameters\n\n")
            output.append("| Parameter | Type | Default | Description |\n")
            output.append("|-----------|------|---------|-------------|\n")

            for param, details in job_data['parameters'].items():
                param_type = details.get('type', 'string')
                default = details.get('default', 'N/A')
                desc = details.get('description', '')
                output.append(f"| `{param}` | {param_type} | `{default}` | {desc} |\n")

            output.append("\n")

        # Executor
        if 'executor' in job_data:
            output.append(f"**Executor:** `{job_data['executor']}`\n\n")

        # Example usage
        output.append("### Example\n\n")
        output.append("```yaml\n")
        output.append("workflows:\n")
        output.append("  example:\n")
        output.append("    jobs:\n")
        output.append(f"      - velocity/{job_name}:\n")
        if 'parameters' in job_data:
            for param in list(job_data['parameters'].keys())[:3]:  # Show first 3 params
                output.append(f"          {param}: value\n")
        output.append("```\n\n")

    return ''.join(output)


if __name__ == '__main__':
    docs = generate_job_docs()
    print(docs)
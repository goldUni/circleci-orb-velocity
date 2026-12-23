#!/usr/bin/env python3
"""Generate command reference documentation from orb source"""

import os
from pathlib import Path

import yaml


def generate_command_docs():
    """Generate markdown documentation for all commands"""

    commands_dir = Path('src/commands')
    output = ["# Velocity Orb Command Reference\n\n"]

    # Get all command files
    command_files = sorted(commands_dir.glob('*.yml'))

    for cmd_file in command_files:
        with open(cmd_file, 'r') as f:
            cmd_data = yaml.safe_load(f)

        cmd_name = cmd_file.stem
        output.append(f"## `{cmd_name}`\n\n")

        # Description
        if 'description' in cmd_data:
            output.append(f"{cmd_data['description']}\n\n")

        # Parameters
        if 'parameters' in cmd_data:
            output.append("### Parameters\n\n")
            output.append("| Parameter | Type | Default | Description |\n")
            output.append("|-----------|------|---------|-------------|\n")

            for param, details in cmd_data['parameters'].items():
                param_type = details.get('type', 'string')
                default = details.get('default', 'N/A')
                desc = details.get('description', '')
                output.append(f"| `{param}` | {param_type} | `{default}` | {desc} |\n")

            output.append("\n")

        # Example usage
        output.append("### Example\n\n")
        output.append("```yaml\n")
        output.append(f"- {cmd_name}:\n")
        if 'parameters' in cmd_data:
            for param in list(cmd_data['parameters'].keys())[:3]:  # Show first 3 params
                output.append(f"    {param}: value\n")
        output.append("```\n\n")

        output.append("---\n\n")

    return ''.join(output)

if __name__ == '__main__':
    docs = generate_command_docs()
    print(docs)
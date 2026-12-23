#!/usr/bin/env python3
"""Generate usage examples documentation"""

import os
from pathlib import Path

import yaml


def generate_examples_docs():
    """Generate markdown documentation with usage examples"""

    output = ["# Velocity Orb Usage Examples\n\n"]
    
    # Basic usage example
    output.append("## Basic Usage\n\n")
    output.append("```yaml\n")
    output.append("version: 2.1\n")
    output.append("orbs:\n")
    output.append("  velocity: your-org/velocity@1.0.0\n")
    output.append("workflows:\n")
    output.append("  build-and-deploy:\n")
    output.append("    jobs:\n")
    output.append("      - velocity/framework_detection\n")
    output.append("      - velocity/install_dependencies:\n")
    output.append("          requires: [velocity/framework_detection]\n")
    output.append("      - velocity/parallel_testing:\n")
    output.append("          requires: [velocity/install_dependencies]\n")
    output.append("      - velocity/security_comprehensive:\n")
    output.append("          requires: [velocity/parallel_testing]\n")
    output.append("```\n\n")
    
    # Framework-specific examples
    frameworks = ['node', 'python', 'java', 'go', 'dotnet']
    
    for framework in frameworks:
        output.append(f"## {framework.title()} Project Example\n\n")
        output.append("```yaml\n")
        output.append("version: 2.1\n")
        output.append("orbs:\n")
        output.append("  velocity: your-org/velocity@1.0.0\n")
        output.append("workflows:\n")
        output.append(f"  {framework}-pipeline:\n")
        output.append("    jobs:\n")
        output.append("      - velocity/framework_detection:\n")
        output.append(f"          framework: {framework}\n")
        output.append("      - velocity/install_dependencies:\n")
        output.append("          requires: [velocity/framework_detection]\n")
        output.append("      - velocity/run_parallel_tests:\n")
        output.append(f"          framework: {framework}\n")
        output.append("          requires: [velocity/install_dependencies]\n")
        output.append("```\n\n")
    
    # Cloud deployment examples
    output.append("## Cloud Deployment Examples\n\n")
    
    cloud_providers = ['aws', 'gcp', 'azure']
    for provider in cloud_providers:
        output.append(f"### {provider.upper()} Deployment\n\n")
        output.append("```yaml\n")
        output.append("version: 2.1\n")
        output.append("orbs:\n")
        output.append("  velocity: your-org/velocity@1.0.0\n")
        output.append("workflows:\n")
        output.append(f"  deploy-to-{provider}:\n")
        output.append("    jobs:\n")
        output.append("      - velocity/deploy_to_cloud:\n")
        output.append(f"          cloud_provider: {provider}\n")
        output.append("          environment: production\n")
        output.append("```\n\n")

    return ''.join(output)


if __name__ == '__main__':
    docs = generate_examples_docs()
    print(docs)
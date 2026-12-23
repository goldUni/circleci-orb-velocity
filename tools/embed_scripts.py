#!/usr/bin/env python3
"""
Tool to embed Python scripts into CircleCI orb YAML files
"""
import re
from pathlib import Path


def embed_script_in_yaml(yaml_file: Path, script_file: Path, placeholder: str):
    """Embed Python script content into YAML file"""

    # Read the script content
    with open(script_file, 'r', encoding='utf-8') as f:
        script_content = f.read()

    # Escape newlines in f-strings that might break YAML
    # This is a simple fix for common patterns
    script_content = script_content.replace('\\n")', '\\\\n")')

    # No additional escaping needed for heredoc - the content is fine as-is
    # The Python docstrings and code are properly contained within the heredoc

    # Read the YAML file
    with open(yaml_file, 'r', encoding='utf-8') as f:
        yaml_content = f.read()

    # Use simple string replacement to avoid regex issues with script content
    if f"<< '{placeholder}'" in yaml_content and placeholder in yaml_content:
        # Handle heredoc format
        start_marker = f"<< '{placeholder}'"
        end_marker = placeholder

        # Find the positions
        start_pos = yaml_content.find(start_marker)
        if start_pos != -1:
            # Find the end of the start line
            start_line_end = yaml_content.find('\n', start_pos)
            # Find the placeholder on its own line
            end_pos = yaml_content.find(f"\n        {end_marker}", start_line_end)
            if end_pos == -1:
                end_pos = yaml_content.find(f"\n{end_marker}", start_line_end)

            if end_pos != -1:
                # Replace the content between markers
                before = yaml_content[:start_line_end + 1]
                after = yaml_content[end_pos:]
                updated_content = f"{before}{script_content}{after}"
            else:
                # Fallback to simple replacement
                updated_content = yaml_content.replace(placeholder, script_content)
        else:
            updated_content = yaml_content.replace(placeholder, script_content)
    else:
        # Simple replacement for non-heredoc format
        updated_content = yaml_content.replace(placeholder, script_content)

    # Clean up any duplicate shebangs in embedded content
    updated_content = clean_duplicate_shebangs(updated_content)

    # Write back to YAML file
    with open(yaml_file, 'w', encoding='utf-8') as f:
        f.write(updated_content)

    print(f"✅ Embedded {script_file.name} into {yaml_file.name}")


def clean_duplicate_shebangs(content: str) -> str:
    """Remove duplicate shebang lines and clean up auto-generated markers"""
    lines = content.split('\n')
    cleaned_lines = []
    found_shebang = False
    
    for line in lines:
        # Skip duplicate shebangs (keep only the first one)
        if line.startswith('#!/bin/bash'):
            if not found_shebang:
                cleaned_lines.append(line)
                found_shebang = True
            # Skip duplicate shebangs
        # Skip auto-generated clean version markers
        elif line.strip() == "# Auto-generated clean version":
            continue
        else:
            cleaned_lines.append(line)
    
    return '\n'.join(cleaned_lines)


def embed_script_in_shell(shell_file: Path, script_file: Path, placeholder: str):
    """Embed Python script content into shell script file"""

    # Read the script content
    with open(script_file, 'r', encoding='utf-8') as f:
        script_content = f.read()

    # Read the shell file
    with open(shell_file, 'r', encoding='utf-8') as f:
        shell_content = f.read()

    # Find and replace the placeholder in heredoc format
    if f"<< '{placeholder}'" in shell_content and placeholder in shell_content:
        # Handle heredoc format
        start_marker = f"<< '{placeholder}'"
        end_marker = placeholder

        # Find the positions
        start_pos = shell_content.find(start_marker)
        if start_pos != -1:
            # Find the end of the start line
            start_line_end = shell_content.find('\n', start_pos)
            # Find the placeholder on its own line
            end_pos = shell_content.find(f"\n{end_marker}", start_line_end)
            
            if end_pos != -1:
                # Replace the content between markers
                before = shell_content[:start_line_end + 1]
                after = shell_content[end_pos:]
                updated_content = f"{before}{script_content}{after}"
            else:
                # Fallback to simple replacement
                updated_content = shell_content.replace(placeholder, script_content)
        else:
            updated_content = shell_content.replace(placeholder, script_content)
    else:
        # Simple replacement for non-heredoc format
        updated_content = shell_content.replace(placeholder, script_content)

    # Clean up duplicate shebangs and auto-generated markers
    updated_content = clean_duplicate_shebangs(updated_content)

    # Write back to shell file
    with open(shell_file, 'w', encoding='utf-8') as f:
        f.write(updated_content)

    print(f"✅ Embedded {script_file.name} into {shell_file.name}")


def combine_cloud_deployment_modules(scripts_dir: Path) -> str:
    """Combine cloud deployment modules into a single script"""

    # Define the order of modules (important for dependencies)
    modules = [
        'cloud_deployer.py',    # Base classes and main orchestrator
        'aws_deployer.py',      # AWS-specific implementation
        'gcp_deployer.py',      # GCP-specific implementation
        'azure_deployer.py',    # Azure-specific implementation
    ]

    # Imports to remove (since all code will be in one file)
    internal_imports = [
        'from aws_deployer import AWSDeployer',
        'from gcp_deployer import GCPDeployer',
        'from azure_deployer import AzureDeployer',
        '# When embedded in CircleCI, BaseCloudDeployer will be available in the same namespace',
        '# These imports will be available when the files are embedded together',
        '# In the CircleCI orb, all files are concatenated into a single script',
    ]

    combined_content = []

    # Process each module
    for i, module in enumerate(modules):
        module_path = scripts_dir / module
        if not module_path.exists():
            print(f"⚠️  Warning: {module} not found, skipping...")
            continue

        with open(module_path, 'r', encoding='utf-8') as f:
            content = f.read()

        # Remove shebang lines (except for the first module)
        if i > 0:
            content = re.sub(r'^#!/usr/bin/env python3\n', '', content)

        # Remove module docstrings (except for the first module)
        if i > 0:
            content = re.sub(r'^"""[\s\S]*?"""\n\n', '', content, count=1)

        # Remove internal imports and comments
        for import_stmt in internal_imports:
            content = content.replace(import_stmt, '')

        # Clean up multiple consecutive empty lines
        content = re.sub(r'\n\n\n+', '\n\n', content)

        # Remove empty lines at the beginning
        content = content.lstrip('\n')

        # Add module separator comment (except for the first module)
        if i > 0:
            module_name = module.replace('.py', '').replace('_', ' ').title()
            combined_content.append(f'\n\n# {"="*60}\n# {module_name}\n# {"="*60}\n\n')

        combined_content.append(content)

    # Join all content
    final_content = ''.join(combined_content)

    # Clean up multiple consecutive empty lines
    final_content = re.sub(r'\n\n\n+', '\n\n', final_content)

    return final_content


def embed_cloud_deployment(yaml_file: Path, scripts_dir: Path):
    """Special handling for cloud deployment embedding"""

    print("Combining cloud deployment modules...")
    combined_script = combine_cloud_deployment_modules(scripts_dir)

    # Read the YAML file
    with open(yaml_file, 'r', encoding='utf-8') as f:
        yaml_content = f.read()

    # We need to replace multiple placeholders in the cloud-deployments.yml
    placeholders = [
        '<INSERT_CLOUD_DEPLOYER_MAIN_CONTENT_HERE>',
        '<INSERT_AWS_DEPLOYER_CONTENT_HERE>',
        '<INSERT_GCP_DEPLOYER_CONTENT_HERE>',
        '<INSERT_AZURE_DEPLOYER_CONTENT_HERE>',
        '<INSERT_PYTHON_MODULES_HERE>',
        'EMBED_CLOUD_DEPLOYER'  # Alternative placeholder
    ]

    # Replace all placeholders with the combined script
    updated_content = yaml_content
    for placeholder in placeholders:
        if placeholder in updated_content:
            updated_content = updated_content.replace(placeholder, combined_script)

    # Write back to YAML file
    with open(yaml_file, 'w', encoding='utf-8') as f:
        f.write(updated_content)

    print(f"✅ Embedded combined cloud deployment modules into {yaml_file.name}")


def main():
    """Main embedding logic"""
    src_dir = Path(__file__).parent.parent / 'src'
    scripts_dir = src_dir / 'python-scripts'
    commands_dir = src_dir / 'commands'
    shell_scripts_dir = src_dir / 'scripts' / 'commands'

    # Define script embeddings
    embeddings = [
        {
            'yaml_file': commands_dir / 'setup_python_environment.yml',
            'script_file': scripts_dir / 'orb_utils.py',
            'placeholder': 'EMBED_ORB_UTILS'
        },
        {
            'yaml_file': commands_dir / 'framework_detection.yml',
            'script_file': scripts_dir / 'framework_detector.py',
            'placeholder': 'EMBED_FRAMEWORK_DETECTOR'
        },
        {
            'yaml_file': commands_dir / 'security_scanning.yml',
            'script_file': scripts_dir / 'security_scanner.py',
            'placeholder': 'EMBED_SECURITY_SCANNER'
        },
        {
            'yaml_file': commands_dir / 'docker_operations.yml',
            'script_file': scripts_dir / 'docker_builder.py',
            'placeholder': 'EMBED_DOCKER_BUILDER'
        },
        # Individual notification commands
        {
            'yaml_file': commands_dir / 'send_slack_notification.yml',
            'script_file': scripts_dir / 'notification_sender.py',
            'placeholder': 'EMBED_NOTIFICATION_SENDER'
        },
        {
            'yaml_file': commands_dir / 'send_teams_notification.yml',
            'script_file': scripts_dir / 'notification_sender.py',
            'placeholder': 'EMBED_NOTIFICATION_SENDER'
        },
        {
            'yaml_file': commands_dir / 'send_email_notification.yml',
            'script_file': scripts_dir / 'notification_sender.py',
            'placeholder': 'EMBED_NOTIFICATION_SENDER'
        },
        {
            'yaml_file': commands_dir / 'send_webhook_notification.yml',
            'script_file': scripts_dir / 'notification_sender.py',
            'placeholder': 'EMBED_NOTIFICATION_SENDER'
        },
        # Individual monitoring commands
        {
            'yaml_file': commands_dir / 'performance_monitoring.yml',
            'script_file': scripts_dir / 'performance_monitor.py',
            'placeholder': 'EMBED_PERFORMANCE_MONITOR'
        },
        {
            'yaml_file': commands_dir / 'setup_monitoring.yml',
            'script_file': scripts_dir / 'performance_monitor.py',
            'placeholder': 'EMBED_PERFORMANCE_MONITOR'
        },
        {
            'yaml_file': commands_dir / 'health_check.yml',
            'script_file': scripts_dir / 'performance_monitor.py',
            'placeholder': 'EMBED_PERFORMANCE_MONITOR'
        },
        # Individual parallel execution commands
        {
            'yaml_file': commands_dir / 'split_tests.yml',
            'script_file': scripts_dir / 'test_splitter.py',
            'placeholder': 'EMBED_TEST_SPLITTER'
        },
        {
            'yaml_file': commands_dir / 'run_parallel_tests.yml',
            'script_file': scripts_dir / 'test_splitter.py',
            'placeholder': 'EMBED_TEST_SPLITTER'
        },
        {
            'yaml_file': commands_dir / 'combine_test_results.yml',
            'script_file': scripts_dir / 'test_splitter.py',
            'placeholder': 'EMBED_TEST_SPLITTER'
        },
        # Individual dependency management commands
        {
            'yaml_file': commands_dir / 'install_dependencies.yml',
            'script_file': scripts_dir / 'dependency_manager.py',
            'placeholder': 'EMBED_DEPENDENCY_MANAGER'
        },
        {
            'yaml_file': commands_dir / 'restore_dependencies_cache.yml',
            'script_file': scripts_dir / 'dependency_manager.py',
            'placeholder': 'EMBED_DEPENDENCY_MANAGER'
        },
        {
            'yaml_file': commands_dir / 'save_dependencies_cache.yml',
            'script_file': scripts_dir / 'dependency_manager.py',
            'placeholder': 'EMBED_DEPENDENCY_MANAGER'
        },
        {
            'yaml_file': commands_dir / 'validate_dependencies.yml',
            'script_file': scripts_dir / 'dependency_manager.py',
            'placeholder': 'EMBED_DEPENDENCY_MANAGER'
        },
        {
            'yaml_file': commands_dir / 'dependency_stats.yml',
            'script_file': scripts_dir / 'dependency_manager.py',
            'placeholder': 'EMBED_DEPENDENCY_MANAGER'
        },
        # Setup orb environment command
        {
            'yaml_file': commands_dir / 'setup_orb_environment.yml',
            'script_file': scripts_dir / 'application_builder.py',
            'placeholder': 'EMBED_APPLICATION_BUILDER'
        },
        {
            'yaml_file': commands_dir / 'setup_orb_environment.yml',
            'script_file': scripts_dir / 'test_runner.py',
            'placeholder': 'EMBED_TEST_RUNNER'
        },
        {
            'yaml_file': commands_dir / 'setup_orb_environment.yml',
            'script_file': scripts_dir / 'dependency_installer.py',
            'placeholder': 'EMBED_DEPENDENCY_INSTALLER'
        },
        {
            'yaml_file': commands_dir / 'setup_orb_environment.yml',
            'script_file': scripts_dir / 'security_scanner.py',
            'placeholder': 'EMBED_SECURITY_SCANNER'
        },
        {
            'yaml_file': commands_dir / 'setup_orb_environment.yml',
            'script_file': scripts_dir / 'performance_monitor.py',
            'placeholder': 'EMBED_PERFORMANCE_MONITOR'
        },
        {
            'yaml_file': commands_dir / 'setup_orb_environment.yml',
            'script_file': scripts_dir / 'docker_builder.py',
            'placeholder': 'EMBED_DOCKER_BUILDER'
        },
        {
            'yaml_file': commands_dir / 'setup_orb_environment.yml',
            'script_file': scripts_dir / 'cloud_deployer.py',
            'placeholder': 'EMBED_CLOUD_DEPLOYER'
        },
        {
            'yaml_file': commands_dir / 'setup_orb_environment.yml',
            'script_file': scripts_dir / 'framework_detector.py',
            'placeholder': 'EMBED_FRAMEWORK_DETECTOR'
        },
        {
            'yaml_file': commands_dir / 'setup_orb_environment.yml',
            'script_file': scripts_dir / 'dependency_manager.py',
            'placeholder': 'EMBED_DEPENDENCY_MANAGER'
        },
        {
            'yaml_file': commands_dir / 'setup_orb_environment.yml',
            'script_file': scripts_dir / 'test_splitter.py',
            'placeholder': 'EMBED_TEST_SPLITTER'
        },
        {
            'yaml_file': commands_dir / 'setup_orb_environment.yml',
            'script_file': scripts_dir / 'notification_sender.py',
            'placeholder': 'EMBED_NOTIFICATION_SENDER'
        },
        {
            'yaml_file': commands_dir / 'setup_orb_environment.yml',
            'script_file': scripts_dir / 'health_checker.py',
            'placeholder': 'EMBED_HEALTH_CHECKER'
        },
        {
            'yaml_file': commands_dir / 'setup_orb_environment.yml',
            'script_file': scripts_dir / 'orb_utils.py',
            'placeholder': 'EMBED_ORB_UTILS'
        },
        {
            'yaml_file': commands_dir / 'setup_orb_environment.yml',
            'script_file': scripts_dir / 'aws_deployer.py',
            'placeholder': 'EMBED_AWS_DEPLOYER'
        },
        {
            'yaml_file': commands_dir / 'setup_orb_environment.yml',
            'script_file': scripts_dir / 'gcp_deployer.py',
            'placeholder': 'EMBED_GCP_DEPLOYER'
        },
        {
            'yaml_file': commands_dir / 'setup_orb_environment.yml',
            'script_file': scripts_dir / 'azure_deployer.py',
            'placeholder': 'EMBED_AZURE_DEPLOYER'
        },
        {
            'yaml_file': commands_dir / 'setup_orb_environment.yml',
            'script_file': scripts_dir / 'test_results_combiner.py',
            'placeholder': 'EMBED_TEST_RESULTS_COMBINER'
        },
        {
            'yaml_file': commands_dir / 'setup_orb_environment.yml',
            'script_file': scripts_dir / 'monitoring_setup.py',
            'placeholder': 'EMBED_MONITORING_SETUP'
        },
        {
            'yaml_file': commands_dir / 'setup_orb_environment.yml',
            'script_file': scripts_dir / 'load_test_generator.py',
            'placeholder': 'EMBED_LOAD_TEST_GENERATOR'
        },
        {
            'yaml_file': commands_dir / 'setup_orb_environment.yml',
            'script_file': scripts_dir / 'python_environment_setup.py',
            'placeholder': 'EMBED_PYTHON_ENVIRONMENT_SETUP'
        },
        # Individual cloud deployment commands
        {
            'yaml_file': commands_dir / 'deploy_to_cloud.yml',
            'script_file': scripts_dir / 'cloud_deployer.py',
            'placeholder': 'ENDOFSCRIPT'
        },
        {
            'yaml_file': commands_dir / 'rollback_deployment.yml',
            'script_file': scripts_dir / 'cloud_deployer.py',
            'placeholder': 'ENDOFSCRIPT'
        },
        {
            'yaml_file': commands_dir / 'validate_cloud_deployment.yml',
            'script_file': scripts_dir / 'cloud_deployer.py',
            'placeholder': 'ENDOFSCRIPT'
        }
    ]

    # Perform standard embeddings
    for embedding in embeddings:
        if embedding['yaml_file'].exists() and embedding['script_file'].exists():
            embed_script_in_yaml(
                embedding['yaml_file'],
                embedding['script_file'],
                embedding['placeholder']
            )
        else:
            print(f"Missing files for {embedding['yaml_file'].name}")

    # Define shell script embeddings (Python scripts embedded directly into shell scripts)
    shell_embeddings = [
        {
            'shell_file': shell_scripts_dir / 'build_application' / 'build_application.sh',
            'script_file': scripts_dir / 'application_builder.py',
            'placeholder': 'EMBED_APPLICATION_BUILDER'
        },
        {
            'shell_file': shell_scripts_dir / 'run_tests' / 'run_tests.sh',
            'script_file': scripts_dir / 'test_runner.py',
            'placeholder': 'EMBED_TEST_RUNNER'
        },
        {
            'shell_file': shell_scripts_dir / 'install_dependencies' / 'install_dependencies.sh',
            'script_file': scripts_dir / 'dependency_installer.py',
            'placeholder': 'EMBED_DEPENDENCY_INSTALLER'
        },
        {
            'shell_file': shell_scripts_dir / 'security_scanning' / 'advanced_security_scanning.sh',
            'script_file': scripts_dir / 'security_scanner.py',
            'placeholder': 'EMBED_SECURITY_SCANNER'
        },
        {
            'shell_file': shell_scripts_dir / 'performance_monitoring' / 'performance_monitoring.sh',
            'script_file': scripts_dir / 'performance_monitor.py',
            'placeholder': 'EMBED_PERFORMANCE_MONITOR'
        },
        {
            'shell_file': shell_scripts_dir / 'docker_operations' / 'build_docker_image.sh',
            'script_file': scripts_dir / 'docker_builder.py',
            'placeholder': 'EMBED_DOCKER_BUILDER'
        },
        {
            'shell_file': shell_scripts_dir / 'health_check' / 'application_health_check.sh',
            'script_file': scripts_dir / 'health_checker.py',
            'placeholder': 'EMBED_HEALTH_CHECKER'
        },
        {
            'shell_file': shell_scripts_dir / 'framework_detection' / 'detect_project_framework.sh',
            'script_file': scripts_dir / 'framework_detector.py',
            'placeholder': 'EMBED_FRAMEWORK_DETECTOR'
        },
        {
            'shell_file': shell_scripts_dir / 'restore_dependencies_cache' / 'restore_dependencies_cache.sh',
            'script_file': scripts_dir / 'dependency_manager.py',
            'placeholder': 'EMBED_DEPENDENCY_MANAGER'
        },
        {
            'shell_file': shell_scripts_dir / 'save_dependencies_cache' / 'save_dependencies_cache.sh',
            'script_file': scripts_dir / 'dependency_manager.py',
            'placeholder': 'EMBED_DEPENDENCY_MANAGER'
        },
        {
            'shell_file': shell_scripts_dir / 'send_slack_notification' / 'send_slack_notification.sh',
            'script_file': scripts_dir / 'notification_sender.py',
            'placeholder': 'EMBED_NOTIFICATION_SENDER'
        }
    ]

    # Perform shell script embeddings
    for embedding in shell_embeddings:
        if embedding['shell_file'].exists() and embedding['script_file'].exists():
            embed_script_in_shell(
                embedding['shell_file'],
                embedding['script_file'],
                embedding['placeholder']
            )
        else:
            print(f"Missing files for {embedding['shell_file'].name}")

    # Handle cloud deployment embedding (special case with multiple files)
    # Note: cloud-deployments.yml was split into individual command files

    print("\nAll Python scripts embedded successfully!")


if __name__ == '__main__':
    main()

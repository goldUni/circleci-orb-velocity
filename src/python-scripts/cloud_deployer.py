#!/usr/bin/env python3
"""
cloud_deployer.py - Main cloud deployment orchestrator for CircleCI Orb
Coordinates deployments across AWS, GCP, and Azure
"""

import argparse
import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Import cloud-specific deployers
from aws_deployer import AWSDeployer
from azure_deployer import AzureDeployer
from gcp_deployer import GCPDeployer


class CloudDeployer:
    """Main cloud deployment orchestrator"""

    def __init__(self, cloud_provider: str, deployment_type: str):
        self.cloud_provider = cloud_provider.lower()
        self.deployment_type = deployment_type.lower()
        self.deployment_id = f"deploy-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
        self.template_dir = "/tmp/templates"  # Templates will be extracted here

        # Initialize provider-specific deployer
        self.deployer = self._get_deployer()

    def _get_deployer(self):
        """Get the appropriate deployer based on cloud provider"""
        deployers = {
            "aws": AWSDeployer(self.deployment_type),
            "gcp": GCPDeployer(self.deployment_type),
            "azure": AzureDeployer(self.deployment_type),
        }

        if self.cloud_provider not in deployers:
            raise ValueError(f"Unsupported cloud provider: {self.cloud_provider}")

        return deployers[self.cloud_provider]

    def deploy(self, config: Dict[str, Any]) -> bool:
        """Execute deployment"""
        try:
            logger.info(f"Starting deployment {self.deployment_id} to {self.cloud_provider}")
            logger.info(f"Deployment type: {self.deployment_type}")

            # Validate configuration
            self.deployer.validate_config(config)

            # Pre-deployment checks
            if not self.deployer.pre_deployment_check(config):
                raise Exception("Pre-deployment checks failed")

            # Execute deployment
            result = self.deployer.deploy(config, self.deployment_id)

            # Post-deployment validation
            if result and config.get("validate_deployment", True):
                self.deployer.validate_deployment(config, self.deployment_id)

            # Store deployment metadata
            self._store_deployment_metadata(config, result)

            return result

        except Exception as e:
            logger.error(f"Deployment failed: {str(e)}")
            # Attempt rollback if enabled
            if config.get("enable_rollback", True):
                self.rollback(config)
            raise

    def rollback(self, config: Dict[str, Any]) -> bool:
        """Rollback deployment"""
        try:
            logger.info(f"Starting rollback for deployment {self.deployment_id}")
            return self.deployer.rollback(config, self.deployment_id)
        except Exception as e:
            logger.error(f"Rollback failed: {str(e)}")
            raise

    def _store_deployment_metadata(self, config: Dict[str, Any], result: Any):
        """Store deployment metadata for tracking"""
        metadata = {
            "deployment_id": self.deployment_id,
            "cloud_provider": self.cloud_provider,
            "deployment_type": self.deployment_type,
            "timestamp": datetime.now().isoformat(),
            "config": config,
            "result": result,
        }

        # Store in CircleCI workspace
        workspace_dir = os.environ.get("CIRCLE_WORKING_DIRECTORY", ".")
        metadata_file = os.path.join(workspace_dir, ".circleci", "deployment-metadata.json")

        os.makedirs(os.path.dirname(metadata_file), exist_ok=True)
        with open(metadata_file, "w") as f:
            json.dump(metadata, f, indent=2)


class BaseCloudDeployer:
    """Base class for cloud-specific deployers"""

    def __init__(self, deployment_type: str):
        self.deployment_type = deployment_type

    def validate_config(self, config: Dict[str, Any]):
        """Validate deployment configuration"""
        required_fields = self.get_required_fields()
        for field in required_fields:
            if field not in config:
                raise ValueError(f"Missing required field: {field}")

    def get_required_fields(self) -> List[str]:
        """Get required configuration fields"""
        return ["app_name", "environment", "region"]

    def pre_deployment_check(self, config: Dict[str, Any]) -> bool:
        """Pre-deployment validation checks"""
        return True

    def deploy(self, config: Dict[str, Any], deployment_id: str) -> Any:
        """Execute deployment - to be implemented by subclasses"""
        raise NotImplementedError

    def rollback(self, config: Dict[str, Any], deployment_id: str) -> bool:
        """Rollback deployment - to be implemented by subclasses"""
        raise NotImplementedError

    def validate_deployment(self, config: Dict[str, Any], deployment_id: str) -> bool:
        """Validate deployment success"""
        return True

    def run_command(
        self, command: List[str], env: Optional[Dict[str, str]] = None
    ) -> Tuple[int, str, str]:
        """Run shell command and return exit code, stdout, stderr"""
        import subprocess

        process_env = os.environ.copy()
        if env:
            process_env.update(env)

        process = subprocess.Popen(
            command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=process_env
        )
        stdout, stderr = process.communicate()

        return process.returncode, stdout.decode(), stderr.decode()


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description="Cloud deployment tool")
    parser.add_argument("--cloud-provider", required=True, choices=["aws", "gcp", "azure"])
    parser.add_argument("--deployment-type", required=True)
    parser.add_argument("--config-file", help="Configuration file (JSON or YAML)")
    parser.add_argument("--rollback", action="store_true", help="Rollback deployment")
    parser.add_argument("--dry-run", action="store_true", help="Perform dry run")

    # Add common configuration options
    parser.add_argument("--app-name", help="Application name")
    parser.add_argument("--environment", help="Environment (dev, staging, prod)")
    parser.add_argument("--region", help="Cloud region")
    parser.add_argument("--wait", action="store_true", help="Wait for deployment to complete")

    args = parser.parse_args()

    # Load configuration
    config = {}

    if args.config_file:
        with open(args.config_file, "r") as f:
            if args.config_file.endswith(".yaml") or args.config_file.endswith(".yml"):
                config = yaml.safe_load(f)
            else:
                config = json.load(f)

    # Override with command line arguments
    for key in ["app_name", "environment", "region"]:
        value = getattr(args, key)
        if value:
            config[key] = value

    if args.wait:
        config["wait_for_completion"] = True

    # Initialize deployer
    deployer = CloudDeployer(args.cloud_provider, args.deployment_type)

    try:
        if args.rollback:
            # Perform rollback
            result = deployer.rollback(config)
            logger.info(f"Rollback {'successful' if result else 'failed'}")
        else:
            # Perform deployment
            result = deployer.deploy(config)
            logger.info("Deployment completed successfully")
            print(json.dumps(result, indent=2))

    except Exception as e:
        logger.error(f"Deployment failed: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    main()

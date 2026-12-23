#!/usr/bin/env python3
"""
azure_deployer.py - Azure-specific deployment handler
Supports AKS, App Service, Container Instances, Functions, and VM deployments
"""

import json
import logging
import os
from typing import Any, Dict, List

from cloud_deployer import BaseCloudDeployer

# When embedded in CircleCI, BaseCloudDeployer will be available in the same namespace

logger = logging.getLogger(__name__)


class AzureDeployer(BaseCloudDeployer):
    """Azure-specific deployment handler"""

    DEPLOYMENT_TYPES = {
        "aks": "deploy_aks",
        "app-service": "deploy_app_service",
        "container-instances": "deploy_container_instances",
        "functions": "deploy_functions",
        "vm": "deploy_vm",
    }

    def get_required_fields(self) -> List[str]:
        """Get Azure-specific required fields"""
        base_fields = super().get_required_fields()

        type_specific_fields = {
            "aks": ["cluster_name", "resource_group"],
            "app-service": ["app_name", "resource_group"],
            "container-instances": ["container_group", "resource_group"],
            "functions": ["function_app", "resource_group"],
            "vm": ["vm_name", "resource_group"],
        }

        return base_fields + type_specific_fields.get(self.deployment_type, [])

    def pre_deployment_check(self, config: Dict[str, Any]) -> bool:
        """Check Azure credentials and permissions"""
        # Check az CLI is installed
        exit_code, _, _ = self.run_command(["which", "az"])
        if exit_code != 0:
            logger.error("Azure CLI not found")
            return False

        # Check authentication
        exit_code, _, _ = self.run_command(["az", "account", "show"])
        if exit_code != 0:
            logger.error("Azure credentials not configured")
            return False

        return True

    def deploy(self, config: Dict[str, Any], deployment_id: str) -> Any:
        """Execute Azure deployment"""
        deployment_method = self.DEPLOYMENT_TYPES.get(self.deployment_type)
        if not deployment_method:
            raise ValueError(f"Unsupported Azure deployment type: {self.deployment_type}")

        method = getattr(self, deployment_method)
        return method(config, deployment_id)

    def deploy_aks(self, config: Dict[str, Any], deployment_id: str) -> Dict[str, Any]:
        """Deploy to AKS"""
        logger.info("Deploying to AKS")

        cluster_name = config["cluster_name"]
        resource_group = config["resource_group"]

        # Get cluster credentials
        logger.info(f"Getting AKS cluster credentials for {cluster_name}")
        exit_code, _, stderr = self.run_command(
            [
                "az",
                "aks",
                "get-credentials",
                "--name",
                cluster_name,
                "--resource-group",
                resource_group,
                "--overwrite-existing",
            ]
        )

        if exit_code != 0:
            raise Exception(f"Failed to get cluster credentials: {stderr}")

        # Apply Kubernetes manifests
        if "manifests" in config:
            for manifest in config["manifests"]:
                logger.info(f"Applying manifest: {manifest}")
                exit_code, stdout, stderr = self.run_command(["kubectl", "apply", "-f", manifest])

                if exit_code != 0:
                    raise Exception(f"Failed to apply manifest: {stderr}")

        # Update deployment image if specified
        if "deployment" in config and "image" in config:
            deployment = config["deployment"]
            namespace = config.get("namespace", "default")
            container = config.get("container", deployment)

            logger.info(f"Updating deployment {deployment} with new image")
            exit_code, _, stderr = self.run_command(
                [
                    "kubectl",
                    "set",
                    "image",
                    f"deployment/{deployment}",
                    f"{container}={config['image']}",
                    "-n",
                    namespace,
                ]
            )

            if exit_code != 0:
                raise Exception(f"Failed to update deployment: {stderr}")

            # Wait for rollout to complete
            if config.get("wait_for_completion", True):
                logger.info("Waiting for rollout to complete")
                exit_code, _, stderr = self.run_command(
                    ["kubectl", "rollout", "status", f"deployment/{deployment}", "-n", namespace]
                )

                if exit_code != 0:
                    raise Exception(f"Rollout failed: {stderr}")

        return {"cluster": cluster_name, "deployment_id": deployment_id}

    def deploy_app_service(self, config: Dict[str, Any], deployment_id: str) -> Dict[str, Any]:
        """Deploy to Azure App Service"""
        logger.info("Deploying to Azure App Service")

        app_name = config["app_name"]
        resource_group = config["resource_group"]

        # Deploy code or container
        if "docker_image" in config:
            # Deploy container
            logger.info(f"Deploying container to {app_name}")
            exit_code, stdout, stderr = self.run_command(
                [
                    "az",
                    "webapp",
                    "config",
                    "container",
                    "set",
                    "--name",
                    app_name,
                    "--resource-group",
                    resource_group,
                    "--docker-custom-image-name",
                    config["docker_image"],
                ]
            )

            if exit_code != 0:
                raise Exception(f"Failed to deploy container: {stderr}")

        elif "zip_file" in config:
            # Deploy zip
            logger.info(f"Deploying zip to {app_name}")
            exit_code, stdout, stderr = self.run_command(
                [
                    "az",
                    "webapp",
                    "deployment",
                    "source",
                    "config-zip",
                    "--name",
                    app_name,
                    "--resource-group",
                    resource_group,
                    "--src",
                    config["zip_file"],
                ]
            )

            if exit_code != 0:
                raise Exception(f"Failed to deploy zip: {stderr}")

        # Update app settings
        if "app_settings" in config:
            logger.info("Updating app settings")
            settings = " ".join([f"{k}={v}" for k, v in config["app_settings"].items()])
            exit_code, _, stderr = self.run_command(
                [
                    "az",
                    "webapp",
                    "config",
                    "appsettings",
                    "set",
                    "--name",
                    app_name,
                    "--resource-group",
                    resource_group,
                    "--settings",
                    settings,
                ]
            )

            if exit_code != 0:
                logger.warning(f"Failed to update app settings: {stderr}")

        # Restart app
        logger.info("Restarting app service")
        self.run_command(
            ["az", "webapp", "restart", "--name", app_name, "--resource-group", resource_group]
        )

        # Get app URL
        exit_code, stdout, _ = self.run_command(
            [
                "az",
                "webapp",
                "show",
                "--name",
                app_name,
                "--resource-group",
                resource_group,
                "--query",
                "defaultHostName",
                "--output",
                "tsv",
            ]
        )

        app_url = f"https://{stdout.strip()}" if exit_code == 0 else None

        return {"app_name": app_name, "url": app_url, "deployment_id": deployment_id}

    def rollback(self, config: Dict[str, Any], deployment_id: str) -> bool:
        """Rollback Azure deployment"""
        logger.info(f"Rolling back Azure {self.deployment_type} deployment")

        if self.deployment_type == "aks":
            # Kubernetes has built-in rollback
            deployment = config.get("deployment")
            namespace = config.get("namespace", "default")

            if deployment:
                exit_code, _, _ = self.run_command(
                    ["kubectl", "rollout", "undo", f"deployment/{deployment}", "-n", namespace]
                )
                return exit_code == 0

        logger.warning(f"Rollback not implemented for {self.deployment_type}")
        return False

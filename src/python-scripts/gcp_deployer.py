#!/usr/bin/env python3
"""
gcp_deployer.py - GCP-specific deployment handler
Supports GKE, Cloud Run, App Engine, Cloud Functions, and Compute Engine deployments
"""

import json
import logging
import os
from typing import Any, Dict, List

from cloud_deployer import BaseCloudDeployer

# When embedded in CircleCI, BaseCloudDeployer will be available in the same namespace

logger = logging.getLogger(__name__)


class GCPDeployer(BaseCloudDeployer):
    """GCP-specific deployment handler"""

    DEPLOYMENT_TYPES = {
        "gke": "deploy_gke",
        "cloud-run": "deploy_cloud_run",
        "app-engine": "deploy_app_engine",
        "cloud-functions": "deploy_cloud_functions",
        "compute-engine": "deploy_compute_engine",
    }

    def get_required_fields(self) -> List[str]:
        """Get GCP-specific required fields"""
        base_fields = super().get_required_fields()

        type_specific_fields = {
            "gke": ["cluster", "zone", "project"],
            "cloud-run": ["service", "image", "project"],
            "app-engine": ["project"],
            "cloud-functions": ["function_name", "project"],
            "compute-engine": ["instance_name", "zone", "project"],
        }

        return base_fields + type_specific_fields.get(self.deployment_type, [])

    def pre_deployment_check(self, config: Dict[str, Any]) -> bool:
        """Check GCP credentials and permissions"""
        # Check gcloud is installed
        exit_code, _, _ = self.run_command(["which", "gcloud"])
        if exit_code != 0:
            logger.error("gcloud CLI not found")
            return False

        # Check authentication
        exit_code, stdout, _ = self.run_command(["gcloud", "auth", "list", "--format=json"])
        if exit_code != 0 or not json.loads(stdout):
            logger.error("GCP credentials not configured")
            return False

        return True

    def deploy(self, config: Dict[str, Any], deployment_id: str) -> Any:
        """Execute GCP deployment"""
        deployment_method = self.DEPLOYMENT_TYPES.get(self.deployment_type)
        if not deployment_method:
            raise ValueError(f"Unsupported GCP deployment type: {self.deployment_type}")

        method = getattr(self, deployment_method)
        return method(config, deployment_id)

    def deploy_gke(self, config: Dict[str, Any], deployment_id: str) -> Dict[str, Any]:
        """Deploy to GKE"""
        logger.info("Deploying to GKE")

        cluster = config["cluster"]
        zone = config["zone"]
        project = config["project"]

        # Get cluster credentials
        logger.info(f"Getting GKE cluster credentials for {cluster}")
        exit_code, _, stderr = self.run_command(
            [
                "gcloud",
                "container",
                "clusters",
                "get-credentials",
                cluster,
                "--zone",
                zone,
                "--project",
                project,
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

        return {"cluster": cluster, "deployment_id": deployment_id}

    def deploy_cloud_run(self, config: Dict[str, Any], deployment_id: str) -> Dict[str, Any]:
        """Deploy to Cloud Run"""
        logger.info("Deploying to Cloud Run")

        service = config["service"]
        image = config["image"]
        project = config["project"]
        region = config.get("region", "us-central1")

        deploy_args = [
            "gcloud",
            "run",
            "deploy",
            service,
            "--image",
            image,
            "--project",
            project,
            "--region",
            region,
            "--platform",
            "managed",
        ]

        # Add optional parameters
        if config.get("allow_unauthenticated", False):
            deploy_args.append("--allow-unauthenticated")

        if "memory" in config:
            deploy_args.extend(["--memory", config["memory"]])

        if "cpu" in config:
            deploy_args.extend(["--cpu", str(config["cpu"])])

        if "max_instances" in config:
            deploy_args.extend(["--max-instances", str(config["max_instances"])])

        if "environment_variables" in config:
            env_vars = ",".join([f"{k}={v}" for k, v in config["environment_variables"].items()])
            deploy_args.extend(["--set-env-vars", env_vars])

        exit_code, stdout, stderr = self.run_command(deploy_args)

        if exit_code != 0:
            raise Exception(f"Failed to deploy to Cloud Run: {stderr}")

        # Get service URL
        exit_code, stdout, _ = self.run_command(
            [
                "gcloud",
                "run",
                "services",
                "describe",
                service,
                "--project",
                project,
                "--region",
                region,
                "--format",
                "value(status.url)",
            ]
        )

        service_url = stdout.strip() if exit_code == 0 else None

        return {"service": service, "url": service_url, "deployment_id": deployment_id}

    def rollback(self, config: Dict[str, Any], deployment_id: str) -> bool:
        """Rollback GCP deployment"""
        logger.info(f"Rolling back GCP {self.deployment_type} deployment")

        if self.deployment_type == "gke":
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

#!/usr/bin/env python3
"""
aws_deployer.py - AWS-specific deployment handler
Supports ECS, Lambda, S3, CloudFormation, Elastic Beanstalk, and EKS deployments
"""

import json
import logging
import tempfile
from typing import Any, Dict, List

from cloud_deployer import BaseCloudDeployer

# When embedded in CircleCI, BaseCloudDeployer will be available in the same namespace

logger = logging.getLogger(__name__)


class AWSDeployer(BaseCloudDeployer):
    """AWS-specific deployment handler"""

    DEPLOYMENT_TYPES = {
        "ecs": "deploy_ecs",
        "lambda": "deploy_lambda",
        "ec2": "deploy_ec2",
        "s3": "deploy_s3",
        "cloudformation": "deploy_cloudformation",
        "elasticbeanstalk": "deploy_elasticbeanstalk",
        "eks": "deploy_eks",
    }

    def get_required_fields(self) -> List[str]:
        """Get AWS-specific required fields"""
        base_fields = super().get_required_fields()

        type_specific_fields = {
            "ecs": ["cluster", "service", "task_definition"],
            "lambda": ["function_name", "runtime"],
            "ec2": ["instance_ids"],
            "s3": ["bucket", "key"],
            "cloudformation": ["stack_name", "template"],
            "elasticbeanstalk": ["application_name", "environment_name"],
            "eks": ["cluster_name", "namespace"],
        }

        return base_fields + type_specific_fields.get(self.deployment_type, [])

    def pre_deployment_check(self, config: Dict[str, Any]) -> bool:
        """Check AWS credentials and permissions"""
        # Check AWS CLI is installed
        exit_code, _, _ = self.run_command(["which", "aws"])
        if exit_code != 0:
            logger.error("AWS CLI not found")
            return False

        # Check credentials
        exit_code, _, _ = self.run_command(["aws", "sts", "get-caller-identity"])
        if exit_code != 0:
            logger.error("AWS credentials not configured")
            return False

        return True

    def deploy(self, config: Dict[str, Any], deployment_id: str) -> Any:
        """Execute AWS deployment"""
        deployment_method = self.DEPLOYMENT_TYPES.get(self.deployment_type)
        if not deployment_method:
            raise ValueError(f"Unsupported AWS deployment type: {self.deployment_type}")

        method = getattr(self, deployment_method)
        return method(config, deployment_id)

    def deploy_ecs(self, config: Dict[str, Any], deployment_id: str) -> Dict[str, Any]:
        """Deploy to ECS"""
        logger.info("Deploying to AWS ECS")

        cluster = config["cluster"]
        service = config["service"]
        task_definition = config["task_definition"]

        # Register new task definition if provided
        if "task_definition_json" in config:
            logger.info("Registering new task definition")
            with tempfile.NamedTemporaryFile(mode="w", suffix=".json") as f:
                json.dump(config["task_definition_json"], f)
                f.flush()

                exit_code, stdout, stderr = self.run_command(
                    [
                        "aws",
                        "ecs",
                        "register-task-definition",
                        "--cli-input-json",
                        f"file://{f.name}",
                        "--region",
                        config["region"],
                    ]
                )

                if exit_code != 0:
                    raise Exception(f"Failed to register task definition: {stderr}")

                result = json.loads(stdout)
                task_definition = (
                    f"{result['taskDefinition']['family']}:{result['taskDefinition']['revision']}"
                )

        # Update service
        logger.info(f"Updating ECS service {service}")
        exit_code, stdout, stderr = self.run_command(
            [
                "aws",
                "ecs",
                "update-service",
                "--cluster",
                cluster,
                "--service",
                service,
                "--task-definition",
                task_definition,
                "--region",
                config["region"],
                "--force-new-deployment",
            ]
        )

        if exit_code != 0:
            raise Exception(f"Failed to update ECS service: {stderr}")

        # Wait for deployment to complete if requested
        if config.get("wait_for_completion", True):
            logger.info("Waiting for deployment to complete")
            exit_code, _, stderr = self.run_command(
                [
                    "aws",
                    "ecs",
                    "wait",
                    "services-stable",
                    "--cluster",
                    cluster,
                    "--services",
                    service,
                    "--region",
                    config["region"],
                ]
            )

            if exit_code != 0:
                raise Exception(f"Deployment failed to stabilize: {stderr}")

        return json.loads(stdout)

    def deploy_lambda(self, config: Dict[str, Any], deployment_id: str) -> Dict[str, Any]:
        """Deploy Lambda function"""
        logger.info("Deploying to AWS Lambda")

        function_name = config["function_name"]

        # Update function code
        if "zip_file" in config:
            logger.info(f"Updating Lambda function code: {function_name}")
            exit_code, stdout, stderr = self.run_command(
                [
                    "aws",
                    "lambda",
                    "update-function-code",
                    "--function-name",
                    function_name,
                    "--zip-file",
                    f"fileb://{config['zip_file']}",
                    "--region",
                    config["region"],
                ]
            )

            if exit_code != 0:
                raise Exception(f"Failed to update Lambda code: {stderr}")

        # Update function configuration
        if "environment_variables" in config:
            logger.info("Updating Lambda environment variables")
            env_vars = json.dumps({"Variables": config["environment_variables"]})
            exit_code, stdout, stderr = self.run_command(
                [
                    "aws",
                    "lambda",
                    "update-function-configuration",
                    "--function-name",
                    function_name,
                    "--environment",
                    env_vars,
                    "--region",
                    config["region"],
                ]
            )

            if exit_code != 0:
                raise Exception(f"Failed to update Lambda configuration: {stderr}")

        # Publish new version
        if config.get("publish_version", True):
            logger.info("Publishing new Lambda version")
            exit_code, stdout, stderr = self.run_command(
                [
                    "aws",
                    "lambda",
                    "publish-version",
                    "--function-name",
                    function_name,
                    "--description",
                    f"Deployment {deployment_id}",
                    "--region",
                    config["region"],
                ]
            )

            if exit_code != 0:
                raise Exception(f"Failed to publish Lambda version: {stderr}")

            result = json.loads(stdout)

            # Update alias if specified
            if "alias" in config:
                logger.info(f"Updating Lambda alias: {config['alias']}")
                exit_code, _, stderr = self.run_command(
                    [
                        "aws",
                        "lambda",
                        "update-alias",
                        "--function-name",
                        function_name,
                        "--name",
                        config["alias"],
                        "--function-version",
                        result["Version"],
                        "--region",
                        config["region"],
                    ]
                )

                if exit_code != 0:
                    raise Exception(f"Failed to update Lambda alias: {stderr}")

        return json.loads(stdout)

    def deploy_s3(self, config: Dict[str, Any], deployment_id: str) -> Dict[str, Any]:
        """Deploy to S3"""
        logger.info("Deploying to AWS S3")

        bucket = config["bucket"]
        key = config.get("key", "")
        source = config.get("source", ".")

        # Sync files to S3
        logger.info(f"Syncing files to s3://{bucket}/{key}")

        sync_args = [
            "aws",
            "s3",
            "sync",
            source,
            f"s3://{bucket}/{key}",
            "--region",
            config["region"],
        ]

        # Add optional parameters
        if config.get("delete", False):
            sync_args.append("--delete")
        if config.get("cache_control"):
            sync_args.extend(["--cache-control", config["cache_control"]])
        if config.get("content_type"):
            sync_args.extend(["--content-type", config["content_type"]])

        exit_code, stdout, stderr = self.run_command(sync_args)

        if exit_code != 0:
            raise Exception(f"Failed to sync to S3: {stderr}")

        # Invalidate CloudFront if specified
        if "cloudfront_distribution" in config:
            logger.info("Creating CloudFront invalidation")
            exit_code, stdout, stderr = self.run_command(
                [
                    "aws",
                    "cloudfront",
                    "create-invalidation",
                    "--distribution-id",
                    config["cloudfront_distribution"],
                    "--paths",
                    "/*",
                    "--region",
                    config["region"],
                ]
            )

            if exit_code != 0:
                logger.warning(f"Failed to create CloudFront invalidation: {stderr}")

        return {"bucket": bucket, "key": key, "deployment_id": deployment_id}

    def deploy_cloudformation(self, config: Dict[str, Any], deployment_id: str) -> Dict[str, Any]:
        """Deploy CloudFormation stack"""
        logger.info("Deploying AWS CloudFormation stack")

        stack_name = config["stack_name"]
        template = config["template"]

        deploy_args = [
            "aws",
            "cloudformation",
            "deploy",
            "--stack-name",
            stack_name,
            "--template-file",
            template,
            "--region",
            config["region"],
            "--capabilities",
            "CAPABILITY_IAM",
            "CAPABILITY_NAMED_IAM",
        ]

        # Add parameters
        if "parameters" in config:
            params = " ".join([f"{k}={v}" for k, v in config["parameters"].items()])
            deploy_args.extend(["--parameter-overrides", params])

        # Add tags
        if "tags" in config:
            tags = " ".join([f"{k}={v}" for k, v in config["tags"].items()])
            deploy_args.extend(["--tags", tags])

        exit_code, stdout, stderr = self.run_command(deploy_args)

        if exit_code != 0:
            raise Exception(f"Failed to deploy CloudFormation stack: {stderr}")

        # Get stack outputs
        exit_code, stdout, stderr = self.run_command(
            [
                "aws",
                "cloudformation",
                "describe-stacks",
                "--stack-name",
                stack_name,
                "--region",
                config["region"],
            ]
        )

        if exit_code == 0:
            stack_info = json.loads(stdout)
            return stack_info["Stacks"][0]

        return {"stack_name": stack_name, "deployment_id": deployment_id}

    def rollback(self, config: Dict[str, Any], deployment_id: str) -> bool:
        """Rollback AWS deployment"""
        logger.info(f"Rolling back AWS {self.deployment_type} deployment")

        if self.deployment_type == "cloudformation":
            # CloudFormation has built-in rollback
            exit_code, _, _ = self.run_command(
                [
                    "aws",
                    "cloudformation",
                    "cancel-update-stack",
                    "--stack-name",
                    config["stack_name"],
                    "--region",
                    config["region"],
                ]
            )
            return exit_code == 0

        # For other types, implement specific rollback logic
        logger.warning(f"Rollback not implemented for {self.deployment_type}")
        return False

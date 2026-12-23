#!/usr/bin/env python3
"""
monitoring_setup.py - Application monitoring setup for CircleCI Orb
Sets up metrics, logging, and tracing for applications
"""

import argparse
import json
import logging
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


@dataclass
class MonitoringConfig:
    """Configuration for monitoring setup"""

    environment: str
    metrics_provider: str = "prometheus"
    logging_provider: str = "elasticsearch"
    enable_metrics: bool = True
    enable_logging: bool = True
    enable_tracing: bool = False
    health_check_endpoint: str = "/health"
    readiness_check_endpoint: str = "/ready"
    metrics_port: int = 9090
    logging_level: str = "INFO"
    retention_days: int = 30


@dataclass
class SetupResult:
    """Result of monitoring setup"""

    success: bool
    message: str
    metrics_enabled: bool = False
    logging_enabled: bool = False
    tracing_enabled: bool = False
    endpoints_configured: List[str] = None
    config_files_created: List[str] = None

    def __post_init__(self):
        if self.endpoints_configured is None:
            self.endpoints_configured = []
        if self.config_files_created is None:
            self.config_files_created = []


class MonitoringSetup:
    """Application monitoring setup handler"""

    def __init__(self):
        self.supported_metrics_providers = [
            "prometheus",
            "datadog",
            "newrelic",
            "cloudwatch",
            "grafana",
        ]
        self.supported_logging_providers = [
            "elasticsearch",
            "splunk",
            "datadog",
            "cloudwatch",
            "fluentd",
        ]
        self.config_dir = Path("/tmp/monitoring-config")
        self.config_dir.mkdir(exist_ok=True)

    def setup_monitoring(
        self,
        environment: str,
        metrics_provider: str = "prometheus",
        logging_provider: str = "elasticsearch",
        enable_metrics: bool = True,
        enable_logging: bool = True,
        enable_tracing: bool = False,
        health_check_endpoint: str = "/health",
        readiness_check_endpoint: str = "/ready",
        metrics_port: int = 9090,
        logging_level: str = "INFO",
        retention_days: int = 30,
    ) -> SetupResult:
        """Setup application monitoring"""
        try:
            config = MonitoringConfig(
                environment=environment,
                metrics_provider=metrics_provider,
                logging_provider=logging_provider,
                enable_metrics=enable_metrics,
                enable_logging=enable_logging,
                enable_tracing=enable_tracing,
                health_check_endpoint=health_check_endpoint,
                readiness_check_endpoint=readiness_check_endpoint,
                metrics_port=metrics_port,
                logging_level=logging_level,
                retention_days=retention_days,
            )

            logger.info(f"Setting up monitoring for {environment} environment")

            result = SetupResult(success=False, message="Setup started")

            # Validate providers
            if not self._validate_providers(config):
                result.message = "Invalid monitoring providers specified"
                return result

            # Setup metrics if enabled
            if config.enable_metrics:
                if self._setup_metrics(config):
                    result.metrics_enabled = True
                    logger.info(f" Metrics setup completed with {config.metrics_provider}")

            # Setup logging if enabled
            if config.enable_logging:
                if self._setup_logging(config):
                    result.logging_enabled = True
                    logger.info(f" Logging setup completed with {config.logging_provider}")

            # Setup tracing if enabled
            if config.enable_tracing:
                if self._setup_tracing(config):
                    result.tracing_enabled = True
                    logger.info(" Tracing setup completed")

            # Configure health endpoints
            self._configure_health_endpoints(config, result)

            # Generate configuration files
            self._generate_config_files(config, result)

            # Validate setup
            if self._validate_setup(config):
                result.success = True
                result.message = f"Monitoring setup completed successfully for {environment}"
                logger.info("<� All monitoring components configured successfully")
            else:
                result.message = "Setup completed but validation failed"

            return result

        except Exception as e:
            logger.error(f"Monitoring setup failed: {str(e)}")
            return SetupResult(success=False, message=f"Setup failed: {str(e)}")

    def _validate_providers(self, config: MonitoringConfig) -> bool:
        """Validate monitoring provider selections"""
        if (
            config.enable_metrics
            and config.metrics_provider not in self.supported_metrics_providers
        ):
            logger.error(f"Unsupported metrics provider: {config.metrics_provider}")
            return False

        if (
            config.enable_logging
            and config.logging_provider not in self.supported_logging_providers
        ):
            logger.error(f"Unsupported logging provider: {config.logging_provider}")
            return False

        return True

    def _setup_metrics(self, config: MonitoringConfig) -> bool:
        """Setup metrics collection"""
        try:
            logger.info(f"Setting up {config.metrics_provider} metrics...")

            if config.metrics_provider == "prometheus":
                return self._setup_prometheus(config)
            elif config.metrics_provider == "datadog":
                return self._setup_datadog_metrics(config)
            elif config.metrics_provider == "newrelic":
                return self._setup_newrelic_metrics(config)
            elif config.metrics_provider == "cloudwatch":
                return self._setup_cloudwatch_metrics(config)
            elif config.metrics_provider == "grafana":
                return self._setup_grafana_metrics(config)

            return False
        except Exception as e:
            logger.error(f"Metrics setup failed: {str(e)}")
            return False

    def _setup_logging(self, config: MonitoringConfig) -> bool:
        """Setup logging collection"""
        try:
            logger.info(f"Setting up {config.logging_provider} logging...")

            if config.logging_provider == "elasticsearch":
                return self._setup_elasticsearch(config)
            elif config.logging_provider == "splunk":
                return self._setup_splunk(config)
            elif config.logging_provider == "datadog":
                return self._setup_datadog_logging(config)
            elif config.logging_provider == "cloudwatch":
                return self._setup_cloudwatch_logging(config)
            elif config.logging_provider == "fluentd":
                return self._setup_fluentd(config)

            return False
        except Exception as e:
            logger.error(f"Logging setup failed: {str(e)}")
            return False

    def _setup_tracing(self, config: MonitoringConfig) -> bool:
        """Setup distributed tracing"""
        try:
            logger.info("Setting up distributed tracing...")

            # Create Jaeger configuration
            jaeger_config = {
                "service_name": f"app-{config.environment}",
                "agent_host": "localhost",
                "agent_port": 6831,
                "sampling_rate": 0.1 if config.environment == "prod" else 1.0,
            }

            config_file = self.config_dir / "jaeger-config.yaml"
            with open(config_file, "w", encoding="utf-8") as f:
                yaml.dump(jaeger_config, f)

            logger.info(f"Tracing configuration written to {config_file}")
            return True

        except Exception as e:
            logger.error(f"Tracing setup failed: {str(e)}")
            return False

    def _setup_prometheus(self, config: MonitoringConfig) -> bool:
        """Setup Prometheus metrics"""
        prometheus_config = {
            "global": {"scrape_interval": "15s", "evaluation_interval": "15s"},
            "scrape_configs": [
                {
                    "job_name": f"app-{config.environment}",
                    "static_configs": [{"targets": [f"localhost:{config.metrics_port}"]}],
                    "metrics_path": "/metrics",
                    "scrape_interval": "5s",
                }
            ],
        }

        config_file = self.config_dir / "prometheus.yml"
        with open(config_file, "w", encoding="utf-8") as f:
            yaml.dump(prometheus_config, f)

        logger.info(f"Prometheus configuration written to {config_file}")
        return True

    def _setup_datadog_metrics(self, config: MonitoringConfig) -> bool:
        """Setup Datadog metrics"""
        datadog_config = {
            "api_key": "${DATADOG_API_KEY}",
            "app_key": "${DATADOG_APP_KEY}",
            "site": "datadoghq.com",
            "tags": [f"env:{config.environment}", "service:application"],
        }

        config_file = self.config_dir / "datadog-metrics.yaml"
        with open(config_file, "w", encoding="utf-8") as f:
            yaml.dump(datadog_config, f)

        return True

    def _setup_newrelic_metrics(self, config: MonitoringConfig) -> bool:
        """Setup New Relic metrics"""
        newrelic_config = {
            "license_key": "${NEW_RELIC_LICENSE_KEY}",
            "app_name": f"app-{config.environment}",
            "monitor_mode": True,
            "log_level": config.logging_level.lower(),
        }

        config_file = self.config_dir / "newrelic.ini"
        with open(config_file, "w", encoding="utf-8") as f:
            for key, value in newrelic_config.items():
                f.write(f"{key} = {value}\n")

        return True

    def _setup_cloudwatch_metrics(self, config: MonitoringConfig) -> bool:
        """Setup CloudWatch metrics"""
        cloudwatch_config = {
            "region": "${AWS_REGION}",
            "namespace": f"Application/{config.environment}",
            "dimensions": {"Environment": config.environment, "Service": "application"},
        }

        config_file = self.config_dir / "cloudwatch-metrics.json"
        with open(config_file, "w", encoding="utf-8") as f:
            json.dump(cloudwatch_config, f, indent=2)

        return True

    def _setup_grafana_metrics(self, config: MonitoringConfig) -> bool:
        """Setup Grafana metrics dashboard"""
        grafana_config = {
            "dashboard": {
                "title": f"Application Metrics - {config.environment}",
                "panels": [
                    {
                        "title": "Request Rate",
                        "type": "graph",
                        "targets": [{"expr": "rate(http_requests_total[5m])"}],
                    },
                    {
                        "title": "Response Time",
                        "type": "graph",
                        "targets": [
                            {
                                "expr": "histogram_quantile(0.95, http_request_duration_seconds_bucket)"
                            }
                        ],
                    },
                ],
            }
        }

        config_file = self.config_dir / "grafana-dashboard.json"
        with open(config_file, "w", encoding="utf-8") as f:
            json.dump(grafana_config, f, indent=2)

        return True

    def _setup_elasticsearch(self, config: MonitoringConfig) -> bool:
        """Setup Elasticsearch logging"""
        elasticsearch_config = {
            "hosts": ["${ELASTICSEARCH_HOST}:9200"],
            "index": f"app-logs-{config.environment}",
            "log_level": config.logging_level,
            "retention_days": config.retention_days,
        }

        config_file = self.config_dir / "elasticsearch.json"
        with open(config_file, "w", encoding="utf-8") as f:
            json.dump(elasticsearch_config, f, indent=2)

        return True

    def _setup_splunk(self, config: MonitoringConfig) -> bool:
        """Setup Splunk logging"""
        splunk_config = {
            "host": "${SPLUNK_HOST}",
            "port": 8088,
            "token": "${SPLUNK_HEC_TOKEN}",
            "index": f"app-{config.environment}",
            "source": "application",
            "sourcetype": "json",
        }

        config_file = self.config_dir / "splunk.json"
        with open(config_file, "w", encoding="utf-8") as f:
            json.dump(splunk_config, f, indent=2)

        return True

    def _setup_datadog_logging(self, config: MonitoringConfig) -> bool:
        """Setup Datadog logging"""
        datadog_config = {
            "api_key": "${DATADOG_API_KEY}",
            "service": f"app-{config.environment}",
            "source": "application",
            "tags": f"env:{config.environment}",
        }

        config_file = self.config_dir / "datadog-logs.json"
        with open(config_file, "w", encoding="utf-8") as f:
            json.dump(datadog_config, f, indent=2)

        return True

    def _setup_cloudwatch_logging(self, config: MonitoringConfig) -> bool:
        """Setup CloudWatch logging"""
        cloudwatch_config = {
            "log_group": f"/aws/application/{config.environment}",
            "log_stream": "application-logs",
            "region": "${AWS_REGION}",
            "retention_days": config.retention_days,
        }

        config_file = self.config_dir / "cloudwatch-logs.json"
        with open(config_file, "w", encoding="utf-8") as f:
            json.dump(cloudwatch_config, f, indent=2)

        return True

    def _setup_fluentd(self, config: MonitoringConfig) -> bool:
        """Setup Fluentd logging"""
        fluentd_config = {
            "host": "${FLUENTD_HOST}",
            "port": 24224,
            "tag": f"app.{config.environment}",
            "buffer_type": "file",
            "flush_interval": "10s",
        }

        config_file = self.config_dir / "fluentd.json"
        with open(config_file, "w", encoding="utf-8") as f:
            json.dump(fluentd_config, f, indent=2)

        return True

    def _configure_health_endpoints(self, config: MonitoringConfig, result: SetupResult):
        """Configure health check endpoints"""
        health_config = {
            "health_endpoint": config.health_check_endpoint,
            "readiness_endpoint": config.readiness_check_endpoint,
            "port": config.metrics_port,
            "checks": [
                {"name": "database", "timeout": "5s"},
                {"name": "external_api", "timeout": "10s"},
                {"name": "disk_space", "threshold": "80%"},
            ],
        }

        config_file = self.config_dir / "health-checks.json"
        with open(config_file, "w", encoding="utf-8") as f:
            json.dump(health_config, f, indent=2)

        result.endpoints_configured.extend(
            [config.health_check_endpoint, config.readiness_check_endpoint]
        )

        logger.info(
            f"Health endpoints configured: {config.health_check_endpoint}, {config.readiness_check_endpoint}"
        )

    def _generate_config_files(self, config: MonitoringConfig, result: SetupResult):
        """Generate monitoring configuration files"""
        result.config_files_created = list(self.config_dir.glob("*"))
        logger.info(f"Generated {len(result.config_files_created)} configuration files")

    def _validate_setup(self, config: MonitoringConfig) -> bool:
        """Validate monitoring setup"""
        required_files = []

        if config.enable_metrics:
            required_files.append(f"{config.metrics_provider}*.json")
            required_files.append(f"{config.metrics_provider}*.yml")
            required_files.append(f"{config.metrics_provider}*.yaml")

        if config.enable_logging:
            required_files.append(f"{config.logging_provider}*.json")

        # Check if at least one config file exists
        config_files = list(self.config_dir.glob("*"))
        if not config_files:
            logger.warning("No configuration files generated")
            return False

        logger.info(f"Validation passed: {len(config_files)} config files found")
        return True


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description="Application monitoring setup")
    parser.add_argument("--environment", required=True, help="Target environment")
    parser.add_argument(
        "--metrics-provider",
        default="prometheus",
        choices=["prometheus", "datadog", "newrelic", "cloudwatch", "grafana"],
        help="Metrics provider",
    )
    parser.add_argument(
        "--logging-provider",
        default="elasticsearch",
        choices=["elasticsearch", "splunk", "datadog", "cloudwatch", "fluentd"],
        help="Logging provider",
    )
    parser.add_argument(
        "--enable-metrics", action="store_true", default=True, help="Enable metrics collection"
    )
    parser.add_argument(
        "--enable-logging", action="store_true", default=True, help="Enable logging collection"
    )
    parser.add_argument("--enable-tracing", action="store_true", help="Enable distributed tracing")
    parser.add_argument("--health-check-endpoint", default="/health", help="Health check endpoint")
    parser.add_argument(
        "--readiness-check-endpoint", default="/ready", help="Readiness check endpoint"
    )
    parser.add_argument("--metrics-port", type=int, default=9090, help="Metrics server port")
    parser.add_argument(
        "--logging-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARN", "ERROR"],
        help="Logging level",
    )
    parser.add_argument("--retention-days", type=int, default=30, help="Log retention days")

    args = parser.parse_args()

    # Setup monitoring
    setup = MonitoringSetup()
    result = setup.setup_monitoring(
        environment=args.environment,
        metrics_provider=args.metrics_provider,
        logging_provider=args.logging_provider,
        enable_metrics=args.enable_metrics,
        enable_logging=args.enable_logging,
        enable_tracing=args.enable_tracing,
        health_check_endpoint=args.health_check_endpoint,
        readiness_check_endpoint=args.readiness_check_endpoint,
        metrics_port=args.metrics_port,
        logging_level=args.logging_level,
        retention_days=args.retention_days,
    )

    # Output result
    if result.success:
        logger.info(f" {result.message}")

        # Print summary
        summary = {
            "success": result.success,
            "environment": args.environment,
            "metrics_enabled": result.metrics_enabled,
            "logging_enabled": result.logging_enabled,
            "tracing_enabled": result.tracing_enabled,
            "endpoints": result.endpoints_configured,
            "config_files": len(result.config_files_created),
        }
        print(json.dumps(summary, indent=2))
    else:
        logger.error(f"L {result.message}")
        sys.exit(1)


if __name__ == "__main__":
    main()

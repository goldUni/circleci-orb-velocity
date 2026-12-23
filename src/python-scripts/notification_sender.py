#!/usr/bin/env python3
"""
Notification Sender for CircleCI Orb
Supports Slack, Microsoft Teams, Email, and Webhooks
"""
import json
import os
import re
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional

import requests

# Import utilities (will be available when embedded)
try:
    from orb_utils import CommandRunner, FileUtils, OrbConfig, logger
except ImportError:
    # For local development
    sys.path.insert(0, os.path.dirname(__file__))
    from orb_utils import CommandRunner, FileUtils, OrbConfig, logger


@dataclass
class NotificationConfig:
    """Configuration for notifications"""

    webhook_url: str
    status: str = "info"
    custom_message: str = ""
    include_test_results: bool = False
    include_security_results: bool = False
    include_deployment_info: bool = False
    include_performance_metrics: bool = False
    mention_channel: bool = False
    thread_ts: str = ""


class NotificationSender:
    def __init__(self, config: OrbConfig):
        self.config = config
        self.colors = {
            "success": "#36a64f",
            "failure": "#ff0000",
            "warning": "#ffaa00",
            "info": "#0099cc",
        }
        self.status_icons = {"success": "✅", "failure": "❌", "warning": "⚠️", "info": "ℹ️"}

    def send_slack_notification(self, notification_config: NotificationConfig) -> bool:
        """Send rich Slack notification with build context"""
        try:
            logger.info("Sending Slack notification...")

            # Build base message
            repo_url = f"https://github.com/{os.getenv('CIRCLE_PROJECT_USERNAME', 'unknown')}/{self.config.project_name}"
            build_url = os.getenv("CIRCLE_BUILD_URL", "#")

            # Create rich message
            message = notification_config.custom_message
            if not message:
                icon = self.status_icons.get(notification_config.status, "ℹ️")
                message = f"{icon} Build {notification_config.status}"

            # Add mentions if needed
            if notification_config.mention_channel:
                message = f"<!channel> {message}"

            # Build payload
            payload = {
                "attachments": [
                    {
                        "color": self.colors.get(notification_config.status, "#0099cc"),
                        "title": message,
                        "title_link": build_url,
                        "fields": [
                            {
                                "title": "Repository",
                                "value": f"<{repo_url}|{self.config.project_name}>",
                                "short": True,
                            },
                            {
                                "title": "Branch",
                                "value": self.config.branch or "unknown",
                                "short": True,
                            },
                            {
                                "title": "Commit",
                                "value": f"<{repo_url}/commit/{os.getenv('CIRCLE_SHA1', 'unknown')}|`{self.config.commit_sha}`>",
                                "short": True,
                            },
                            {
                                "title": "Author",
                                "value": os.getenv("CIRCLE_USERNAME", "unknown"),
                                "short": True,
                            },
                            {
                                "title": "Build #",
                                "value": f"<{build_url}|{self.config.build_number}>",
                                "short": True,
                            },
                            {
                                "title": "Duration",
                                "value": self._get_build_duration(),
                                "short": True,
                            },
                        ],
                        "footer": "CircleCI Orb",
                        "footer_icon": "https://circleci.com/favicon.ico",
                        "ts": int(time.time()),
                    }
                ]
            }

            # Add test results if available and requested
            if notification_config.include_test_results:
                self._add_test_results_to_slack(payload)

            # Add security results if available and requested
            if notification_config.include_security_results:
                self._add_security_results_to_slack(payload)

            # Add deployment info if requested
            if notification_config.include_deployment_info:
                self._add_deployment_info_to_slack(payload)

            # Add performance metrics if requested
            if notification_config.include_performance_metrics:
                self._add_performance_metrics_to_slack(payload)

            # Add thread timestamp if provided
            if notification_config.thread_ts:
                payload["thread_ts"] = notification_config.thread_ts

            # Send notification
            response = requests.post(notification_config.webhook_url, json=payload, timeout=10)
            response.raise_for_status()

            logger.info("✅ Slack notification sent successfully")
            return True

        except Exception as e:
            logger.error(f"❌ Failed to send Slack notification: {e}")
            return False

    def send_teams_notification(self, notification_config: NotificationConfig) -> bool:
        """Send Microsoft Teams notification"""
        try:
            logger.info("Sending Teams notification...")

            # Determine theme color
            theme_color = self.colors.get(notification_config.status, "#0099cc").replace("#", "")

            message = notification_config.custom_message
            if not message:
                icon = self.status_icons.get(notification_config.status, "ℹ️")
                message = f"{icon} Build {notification_config.status}"

            payload = {
                "@type": "MessageCard",
                "@context": "http://schema.org/extensions",
                "themeColor": theme_color,
                "summary": message,
                "sections": [
                    {
                        "activityTitle": message,
                        "activitySubtitle": f"{self.config.project_name} - {self.config.branch}",
                        "facts": [
                            {"name": "Repository:", "value": self.config.project_name or "unknown"},
                            {"name": "Branch:", "value": self.config.branch or "unknown"},
                            {"name": "Commit:", "value": self.config.commit_sha or "unknown"},
                            {"name": "Author:", "value": os.getenv("CIRCLE_USERNAME", "unknown")},
                            {"name": "Build:", "value": self.config.build_number or "unknown"},
                            {"name": "Duration:", "value": self._get_build_duration()},
                        ],
                        "markdown": True,
                    }
                ],
                "potentialAction": [
                    {
                        "@type": "OpenUri",
                        "name": "View Build",
                        "targets": [{"os": "default", "uri": os.getenv("CIRCLE_BUILD_URL", "#")}],
                    }
                ],
            }

            # Add additional sections for test results, security, etc.
            if notification_config.include_test_results:
                self._add_test_results_to_teams(payload)

            if notification_config.include_security_results:
                self._add_security_results_to_teams(payload)

            response = requests.post(
                notification_config.webhook_url,
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=10,
            )
            response.raise_for_status()

            logger.info("✅ Teams notification sent successfully")
            return True

        except Exception as e:
            logger.error(f"❌ Failed to send Teams notification: {e}")
            return False

    def send_email_notification(
        self,
        notification_config: NotificationConfig,
        provider: str = "aws-ses",
        to_email: str = "",
        from_email: str = "",
        subject: str = "",
    ) -> bool:
        """Send email notification using various providers"""
        try:
            logger.info(f"Sending email notification via {provider}...")

            # Create email content
            if not subject:
                subject = f"CircleCI Build Notification - {self.config.project_name}"

            icon = self.status_icons.get(notification_config.status, "ℹ️")

            email_body = f"""
                {icon} Build Notification for {self.config.project_name}

                Status: {notification_config.status.upper()}
                Repository: {self.config.project_name}
                Branch: {self.config.branch}
                Commit: {self.config.commit_sha}
                Author: {os.getenv('CIRCLE_USERNAME', 'unknown')}
                Build Number: {self.config.build_number}
                Build URL: {os.getenv('CIRCLE_BUILD_URL', '#')}
                Duration: {self._get_build_duration()}

                {notification_config.custom_message}

                Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}
            """

            # Add additional information if requested
            if notification_config.include_test_results:
                email_body += "\n" + self._get_test_results_summary()

            if notification_config.include_security_results:
                email_body += "\n" + self._get_security_results_summary()

            # Send based on provider
            if provider == "aws-ses":
                return self._send_email_via_ses(to_email, from_email, subject, email_body)
            elif provider == "sendgrid":
                return self._send_email_via_sendgrid(to_email, from_email, subject, email_body)
            else:
                logger.error(f"Unsupported email provider: {provider}")
                return False

        except Exception as e:
            logger.error(f"❌ Failed to send email notification: {e}")
            return False

    def send_webhook_notification(
        self, notification_config: NotificationConfig, webhook_format: str = "generic"
    ) -> bool:
        """Send generic webhook notification"""
        try:
            logger.info("Sending webhook notification...")

            # Build generic payload
            payload = {
                "timestamp": datetime.now().isoformat(),
                "status": notification_config.status,
                "message": notification_config.custom_message,
                "build": {
                    "number": self.config.build_number,
                    "url": os.getenv("CIRCLE_BUILD_URL"),
                    "duration": self._get_build_duration(),
                },
                "repository": {
                    "name": self.config.project_name,
                    "branch": self.config.branch,
                    "commit": {
                        "sha": os.getenv("CIRCLE_SHA1"),
                        "author": os.getenv("CIRCLE_USERNAME"),
                    },
                },
            }

            # Add additional data if requested
            if notification_config.include_test_results:
                payload["test_results"] = self._get_test_results_data()

            if notification_config.include_security_results:
                payload["security_results"] = self._get_security_results_data()

            response = requests.post(
                notification_config.webhook_url,
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=10,
            )
            response.raise_for_status()

            logger.info("Webhook notification sent successfully")
            return True

        except Exception as e:
            logger.error(f"Failed to send webhook notification: {e}")
            return False

    def _get_build_duration(self) -> str:
        """Get build duration in human readable format"""
        start_time = os.getenv("CIRCLE_BUILD_TIME")
        if start_time:
            try:
                duration_seconds = int(time.time()) - int(start_time)
                minutes, seconds = divmod(duration_seconds, 60)
                return f"{minutes}m {seconds}s"
            except (ValueError, TypeError):
                pass
        return "unknown"

    def _add_test_results_to_slack(self, payload: Dict):
        """Add test results to Slack payload"""
        test_data = self._get_test_results_data()
        if test_data:
            payload["attachments"][0]["fields"].append(
                {
                    "title": "Tests",
                    "value": f"{test_data.get('total', 0)} total, {test_data.get('failures', 0)} failed, {test_data.get('passed', 0)} passed",
                    "short": True,
                }
            )

    def _add_security_results_to_slack(self, payload: Dict):
        """Add security results to Slack payload"""
        security_data = self._get_security_results_data()
        if security_data:
            critical = security_data.get("critical", 0)
            high = security_data.get("high", 0)
            payload["attachments"][0]["fields"].append(
                {
                    "title": "Security",
                    "value": f"{critical} critical, {high} high vulnerabilities",
                    "short": True,
                }
            )

    def _add_deployment_info_to_slack(self, payload: Dict):
        """Add deployment info to Slack payload"""
        deployment_info = os.getenv("DEPLOYMENT_INFO", "")
        if deployment_info:
            payload["attachments"][0]["fields"].append(
                {"title": "Deployment", "value": deployment_info, "short": True}
            )

    def _add_performance_metrics_to_slack(self, payload: Dict):
        """Add performance metrics to Slack payload"""
        perf_data = self._get_performance_data()
        if perf_data:
            duration = perf_data.get("build_duration", "unknown")
            payload["attachments"][0]["fields"].append(
                {"title": "Performance", "value": f"Build: {duration}", "short": True}
            )

    def _add_test_results_to_teams(self, payload: Dict):
        """Add test results section to Teams payload"""
        test_data = self._get_test_results_data()
        if test_data:
            payload["sections"].append(
                {
                    "activityTitle": "Test Results",
                    "facts": [
                        {"name": "Total Tests:", "value": str(test_data.get("total", 0))},
                        {"name": "Passed:", "value": str(test_data.get("passed", 0))},
                        {"name": "Failed:", "value": str(test_data.get("failures", 0))},
                    ],
                }
            )

    def _add_security_results_to_teams(self, payload: Dict):
        """Add security results section to Teams payload"""
        security_data = self._get_security_results_data()
        if security_data:
            payload["sections"].append(
                {
                    "activityTitle": "Security Scan Results",
                    "facts": [
                        {"name": "Critical:", "value": str(security_data.get("critical", 0))},
                        {"name": "High:", "value": str(security_data.get("high", 0))},
                        {"name": "Medium:", "value": str(security_data.get("medium", 0))},
                    ],
                }
            )

    def _send_email_via_ses(self, to_email: str, from_email: str, subject: str, body: str) -> bool:
        """Send email via AWS SES"""
        try:
            cmd = f"""
            aws ses send-email \
              --source "{from_email}" \
              --destination "ToAddresses={to_email}" \
              --message "Subject={{Data='{subject}'}},Body={{Text={{Data='{body}'}}}}"
            """
            CommandRunner.run(cmd)
            return True
        except Exception as e:
            logger.error(f"SES email failed: {e}")
            return False

    def _send_email_via_sendgrid(
        self, to_email: str, from_email: str, subject: str, body: str
    ) -> bool:
        """Send email via SendGrid"""
        try:
            payload = {
                "personalizations": [{"to": [{"email": to_email}]}],
                "from": {"email": from_email},
                "subject": subject,
                "content": [{"type": "text/plain", "value": body}],
            }

            response = requests.post(
                "https://api.sendgrid.com/v3/mail/send",
                json=payload,
                headers={
                    "Authorization": f"Bearer {os.getenv('SENDGRID_API_KEY')}",
                    "Content-Type": "application/json",
                },
                timeout=10,
            )
            response.raise_for_status()
            return True
        except Exception as e:
            logger.error(f"SendGrid email failed: {e}")
            return False

    def _get_test_results_data(self) -> Dict:
        """Extract test results data"""
        test_files = ["test-results.xml", "junit.xml", "test-results/results.xml"]

        for test_file in test_files:
            if os.path.exists(test_file):
                try:
                    # Simple XML parsing to get test counts
                    with open(test_file, "r") as f:
                        content = f.read()

                    # Extract basic metrics using regex
                    tests_match = re.search(r'tests="(\d+)"', content)
                    failures_match = re.search(r'failures="(\d+)"', content)

                    if tests_match:
                        total = int(tests_match.group(1))
                        failures = int(failures_match.group(1)) if failures_match else 0
                        return {"total": total, "failures": failures, "passed": total - failures}
                except Exception as e:
                    logger.warning(f"Failed to parse test results from {test_file}: {e}")

        return {}

    def _get_security_results_data(self) -> Dict:
        """Extract security scan results"""
        security_file = "security-report.json"
        if os.path.exists(security_file):
            try:
                return FileUtils.read_json(security_file)
            except Exception as e:
                logger.warning(f"Failed to read security results: {e}")
        return {}

    def _get_performance_data(self) -> Dict:
        """Extract performance metrics"""
        perf_file = "performance-metrics.json"
        if os.path.exists(perf_file):
            try:
                return FileUtils.read_json(perf_file)
            except Exception as e:
                logger.warning(f"Failed to read performance metrics: {e}")
        return {}

    def _get_test_results_summary(self) -> str:
        """Get test results as text summary"""
        test_data = self._get_test_results_data()
        if test_data:
            return f"""
                Test Results:
                Total: {test_data.get('total', 0)}
                Passed: {test_data.get('passed', 0)}
                Failed: {test_data.get('failures', 0)}
            """
        return "\nNo test results available."

    def _get_security_results_summary(self) -> str:
        """Get security results as text summary"""
        security_data = self._get_security_results_data()
        if security_data and "summary" in security_data:
            summary = security_data["summary"]
            return f"""
                Security Scan Results:
                Critical Issues: {summary.get('critical_issues', 0)}
                Total Issues: {summary.get('total_issues', 0)}
            """
        return "\nNo security scan results available."


def main():
    """Main notification logic"""
    import argparse

    parser = argparse.ArgumentParser(description="Send notifications via various channels")
    parser.add_argument(
        "--notification-type",
        default="slack",
        choices=["slack", "teams", "email", "webhook"],
        help="Type of notification to send",
    )
    parser.add_argument("--webhook-url", default="", help="Webhook URL for notifications")
    parser.add_argument(
        "--status",
        default="info",
        choices=["success", "failure", "warning", "info"],
        help="Notification status",
    )
    parser.add_argument("--custom-message", default="", help="Custom message to include")
    parser.add_argument(
        "--include-test-results", action="store_true", help="Include test results in notification"
    )
    parser.add_argument(
        "--include-security-results", action="store_true", help="Include security scan results"
    )
    parser.add_argument(
        "--include-deployment-info", action="store_true", help="Include deployment information"
    )
    parser.add_argument(
        "--include-performance-metrics", action="store_true", help="Include performance metrics"
    )
    parser.add_argument(
        "--mention-channel", action="store_true", help="Mention channel (Slack only)"
    )
    parser.add_argument("--thread-ts", default="", help="Thread timestamp for Slack")

    # Email specific arguments
    parser.add_argument("--to-email", default="", help="Email recipient")
    parser.add_argument("--from-email", default="", help="Email sender")
    parser.add_argument("--email-subject", default="", help="Email subject")
    parser.add_argument(
        "--email-provider",
        default="aws-ses",
        choices=["aws-ses", "sendgrid"],
        help="Email provider",
    )

    args = parser.parse_args()

    try:
        config = OrbConfig()
        sender = NotificationSender(config)

        # Get parameters from args or environment (args take precedence)
        notification_type = (
            args.notification_type or os.getenv("NOTIFICATION_TYPE", "slack").lower()
        )
        webhook_url = args.webhook_url or os.getenv("WEBHOOK_URL", "")
        status = args.status or os.getenv("STATUS", "info")
        custom_message = args.custom_message or os.getenv("CUSTOM_MESSAGE", "")
        include_test_results = (
            args.include_test_results
            or os.getenv("INCLUDE_TEST_RESULTS", "false").lower() == "true"
        )
        include_security_results = (
            args.include_security_results
            or os.getenv("INCLUDE_SECURITY_RESULTS", "false").lower() == "true"
        )
        include_deployment_info = (
            args.include_deployment_info
            or os.getenv("INCLUDE_DEPLOYMENT_INFO", "false").lower() == "true"
        )
        include_performance_metrics = args.include_performance_metrics or (
            os.getenv("INCLUDE_PERFORMANCE_METRICS", "false").lower() == "true"
        )
        mention_channel = (
            args.mention_channel or os.getenv("MENTION_CHANNEL", "false").lower() == "true"
        )
        thread_ts = args.thread_ts or os.getenv("THREAD_TS", "")

        # Email specific parameters
        to_email = args.to_email or os.getenv("TO_EMAIL", "")
        from_email = args.from_email or os.getenv("FROM_EMAIL", "")
        email_subject = args.email_subject or os.getenv("EMAIL_SUBJECT", "")
        email_provider = args.email_provider or os.getenv("EMAIL_PROVIDER", "aws-ses")

        if not webhook_url and notification_type != "email":
            logger.error("WEBHOOK_URL is required")
            return 1

        # Create notification config
        notification_config = NotificationConfig(
            webhook_url=webhook_url,
            status=status,
            custom_message=custom_message,
            include_test_results=include_test_results,
            include_security_results=include_security_results,
            include_deployment_info=include_deployment_info,
            include_performance_metrics=include_performance_metrics,
            mention_channel=mention_channel,
            thread_ts=thread_ts,
        )

        logger.info(f"📱 Sending {notification_type} notification...")

        # Send notification based on type
        success = False
        if notification_type == "slack":
            success = sender.send_slack_notification(notification_config)
        elif notification_type == "teams":
            success = sender.send_teams_notification(notification_config)
        elif notification_type == "email":
            success = sender.send_email_notification(
                notification_config, email_provider, to_email, from_email, email_subject
            )
        elif notification_type == "webhook":
            success = sender.send_webhook_notification(notification_config)
        else:
            logger.error(f"Unsupported notification type: {notification_type}")
            return 1

        if success:
            logger.info("Notification sent successfully")
            return 0
        else:
            logger.error("Failed to send notification")
            return 1

    except Exception as e:
        logger.error(f"Notification failed: {e}")
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)

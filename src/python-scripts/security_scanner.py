#!/usr/bin/env python3
"""
Advanced Security Scanner for CircleCI Orb
"""
import json
import os
import subprocess
import sys
from pathlib import Path

# Import utilities (will be available when embedded)
try:
    from orb_utils import CommandRunner, FileUtils, FrameworkDetector, OrbConfig, logger
except ImportError:
    # For local development
    sys.path.insert(0, os.path.dirname(__file__))
    from orb_utils import CommandRunner, FileUtils, FrameworkDetector, OrbConfig, logger


class SecurityScanner:
    def __init__(self, config: OrbConfig):
        self.config = config
        self.results = {
            "sast": {"high": 0, "medium": 0, "low": 0, "results": []},
            "dependencies": {"critical": 0, "high": 0, "medium": 0, "results": []},
            "secrets": {"count": 0, "results": []},
            "summary": {"total_issues": 0, "critical_issues": 0},
        }

    def install_tools(self):
        """Install security scanning tools"""
        logger.info("Installing security scanning tools...")

        tools = [
            "pip install semgrep",
            "pip install safety",
            "pip install bandit",
        ]

        # Install Syft for SBOM
        syft_install = """
        curl -sSfL https://raw.githubusercontent.com/anchore/syft/main/install.sh | sh -s -- -b /usr/local/bin
        """

        # Install Grype for vulnerability scanning
        grype_install = """
        curl -sSfL https://raw.githubusercontent.com/anchore/grype/main/install.sh | sh -s -- -b /usr/local/bin
        """

        for tool in tools:
            try:
                CommandRunner.run(tool)
            except subprocess.CalledProcessError:
                logger.warning(f"Failed to install: {tool}")

        # Install binary tools
        for install_cmd in [syft_install, grype_install]:
            try:
                CommandRunner.run(install_cmd)
            except subprocess.CalledProcessError:
                logger.warning("Failed to install binary security tools")

    def run_sast_scan(self, framework: str) -> dict:
        """Run Static Application Security Testing"""
        logger.info("Running SAST scan with Semgrep...")

        # Framework-specific rules
        rule_configs = {
            "node": "p/javascript,p/nodejs,p/react",
            "python": "p/python,p/django,p/flask",
            "java": "p/java,p/spring",
            "go": "p/go",
            "dotnet": "p/csharp",
            "unknown": "auto",
        }

        config = rule_configs.get(framework, "auto")
        output_file = "sast-results.json"

        try:
            cmd = f"semgrep --config={config} --json --output={output_file} ."
            CommandRunner.run(cmd)

            # Parse results
            if Path(output_file).exists():
                data = FileUtils.read_json(output_file)
                results = data.get("results", [])

                for result in results:
                    severity = result.get("extra", {}).get("severity", "UNKNOWN").lower()
                    if severity == "error":
                        self.results["sast"]["high"] += 1
                    elif severity == "warning":
                        self.results["sast"]["medium"] += 1
                    elif severity == "info":
                        self.results["sast"]["low"] += 1

                self.results["sast"]["results"] = results
                logger.info(
                    f"SAST Results - High: {self.results['sast']['high']}, "
                    f"Medium: {self.results['sast']['medium']}, "
                    f"Low: {self.results['sast']['low']}"
                )

        except subprocess.CalledProcessError as e:
            logger.error(f"SAST scan failed: {e}")

        return self.results["sast"]

    def run_dependency_scan(self) -> dict:
        """Run dependency vulnerability scanning"""
        logger.info("Running dependency vulnerability scan...")

        try:
            # Generate SBOM
            CommandRunner.run("syft . -o spdx-json=sbom.json")

            # Scan for vulnerabilities
            CommandRunner.run("grype sbom:./sbom.json -o json > vulnerability-results.json")

            # Parse results
            if Path("vulnerability-results.json").exists():
                data = FileUtils.read_json("vulnerability-results.json")
                matches = data.get("matches", [])

                for match in matches:
                    severity = match.get("vulnerability", {}).get("severity", "Unknown")
                    if severity == "Critical":
                        self.results["dependencies"]["critical"] += 1
                    elif severity == "High":
                        self.results["dependencies"]["high"] += 1
                    elif severity == "Medium":
                        self.results["dependencies"]["medium"] += 1

                self.results["dependencies"]["results"] = matches
                logger.info(
                    f"Dependency Results - Critical: {self.results['dependencies']['critical']}, "
                    f"High: {self.results['dependencies']['high']}, "
                    f"Medium: {self.results['dependencies']['medium']}"
                )

        except subprocess.CalledProcessError as e:
            logger.error(f"Dependency scan failed: {e}")

        return self.results["dependencies"]

    def run_secrets_scan(self) -> dict:
        """Run secrets detection"""
        logger.info("Running secrets detection...")

        try:
            # Install TruffleHog if not available
            if not Path("/usr/local/bin/trufflehog").exists():
                install_cmd = """
                curl -sSfL https://raw.githubusercontent.com/trufflesecurity/trufflehog/main/scripts/install.sh | sh -s -- -b /usr/local/bin
                """
                CommandRunner.run(install_cmd)

            # Run TruffleHog
            CommandRunner.run("trufflehog filesystem . --json > secrets-results.json", check=False)

            # Parse results
            if Path("secrets-results.json").exists():
                with open("secrets-results.json", "r") as f:
                    lines = f.readlines()

                secrets = []
                for line in lines:
                    if line.strip():
                        try:
                            secret = json.loads(line)
                            secrets.append(secret)
                        except json.JSONDecodeError:
                            pass

                self.results["secrets"]["count"] = len(secrets)
                self.results["secrets"]["results"] = secrets
                logger.info(f"Secrets detected: {len(secrets)}")

        except subprocess.CalledProcessError as e:
            logger.error(f"Secrets scan failed: {e}")

        return self.results["secrets"]

    def check_failure_conditions(self, fail_on_high: bool, fail_on_medium: bool) -> bool:
        """Check if build should fail based on results"""
        total_high = (
            self.results["sast"]["high"]
            + self.results["dependencies"]["high"]
            + self.results["dependencies"]["critical"]
        )
        total_medium = self.results["sast"]["medium"] + self.results["dependencies"]["medium"]

        self.results["summary"]["total_issues"] = (
            total_high + total_medium + self.results["sast"]["low"]
        )
        self.results["summary"]["critical_issues"] = total_high

        if fail_on_high and total_high > 0:
            logger.error(f"Build failed: {total_high} high/critical security issues found")
            return True

        if fail_on_medium and total_medium > 0:
            logger.error(f"Build failed: {total_medium} medium security issues found")
            return True

        return False

    def generate_report(self, output_format: str = "json"):
        """Generate security report"""
        if output_format == "json":
            FileUtils.write_json("security-report.json", self.results)

        # Generate summary
        summary = f"""
            SECURITY SCAN SUMMARY
            ========================
            SAST Results:
            High: {self.results['sast']['high']}
            Medium: {self.results['sast']['medium']}
            Low: {self.results['sast']['low']}

            Dependency Results:
            Critical: {self.results['dependencies']['critical']}
            High: {self.results['dependencies']['high']}
            Medium: {self.results['dependencies']['medium']}

            Secrets: {self.results['secrets']['count']} potential secrets found

            Total Issues: {self.results['summary']['total_issues']}
            Critical Issues: {self.results['summary']['critical_issues']}
        """

        print(summary)

        with open("security-summary.txt", "w") as f:
            f.write(summary)


def main():
    """Main security scanning logic"""
    import argparse

    parser = argparse.ArgumentParser(description="Run security scans")
    parser.add_argument("--framework", default="", help="Framework type")
    parser.add_argument(
        "--enable-sast", action="store_true", default=True, help="Enable SAST scanning"
    )
    parser.add_argument(
        "--enable-dependency-scan",
        action="store_true",
        default=True,
        help="Enable dependency scanning",
    )
    parser.add_argument(
        "--enable-secrets-scan", action="store_true", default=True, help="Enable secrets scanning"
    )
    parser.add_argument(
        "--fail-on-high", action="store_true", default=True, help="Fail on high severity issues"
    )
    parser.add_argument(
        "--fail-on-medium",
        action="store_true",
        default=False,
        help="Fail on medium severity issues",
    )
    parser.add_argument(
        "--output-format", default="json", choices=["json", "yaml", "text"], help="Output format"
    )

    args = parser.parse_args()

    try:
        config = OrbConfig()
        scanner = SecurityScanner(config)

        # Get parameters from args or environment
        framework = args.framework or os.getenv("FRAMEWORK", "").lower()
        if not framework:
            framework = FrameworkDetector.detect()

        enable_sast = args.enable_sast or os.getenv("ENABLE_SAST", "true").lower() == "true"
        enable_dependency_scan = (
            args.enable_dependency_scan
            or os.getenv("ENABLE_DEPENDENCY_SCAN", "true").lower() == "true"
        )
        enable_secrets_scan = (
            args.enable_secrets_scan or os.getenv("ENABLE_SECRETS_SCAN", "true").lower() == "true"
        )
        fail_on_high = args.fail_on_high or os.getenv("FAIL_ON_HIGH", "true").lower() == "true"
        fail_on_medium = (
            args.fail_on_medium or os.getenv("FAIL_ON_MEDIUM", "false").lower() == "true"
        )
        output_format = args.output_format or os.getenv("OUTPUT_FORMAT", "json")

        logger.info(f"🔒 Starting security scan for {framework} project")

        # Install tools
        scanner.install_tools()

        # Run scans
        if enable_sast:
            scanner.run_sast_scan(framework)

        if enable_dependency_scan:
            scanner.run_dependency_scan()

        if enable_secrets_scan:
            scanner.run_secrets_scan()

        # Generate report
        scanner.generate_report(output_format)

        # Check failure conditions
        should_fail = scanner.check_failure_conditions(fail_on_high, fail_on_medium)

        if should_fail:
            logger.error("Security scan failed due to policy violations")
            return 1
        else:
            logger.info("Security scan completed successfully")
            return 0

    except Exception as e:
        logger.error(f"Security scanning failed: {e}")
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)

#!/usr/bin/env python3
"""
Test Runner for CircleCI Orb
Advanced test execution with framework detection and parallel execution support
"""
import argparse
import json
import os
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# Import utilities
try:
    from orb_utils import FileUtils, OrbConfig, logger
except ImportError:
    # For local development
    sys.path.insert(0, os.path.dirname(__file__))
    from orb_utils import FileUtils, OrbConfig, logger


@dataclass
class TestConfig:
    """Test execution configuration"""

    framework: str
    test_command: Optional[str] = None
    test_directory: str = "."
    output_directory: str = "test-results"
    coverage_enabled: bool = True
    parallel_execution: bool = False
    parallel_workers: int = 1
    test_pattern: Optional[str] = None
    exclude_pattern: Optional[str] = None
    timeout: int = 3600  # 1 hour default
    environment_variables: Dict[str, str] = field(default_factory=dict)


@dataclass
class TestResult:
    """Test execution result"""

    framework: str
    success: bool
    exit_code: int
    total_tests: int = 0
    passed_tests: int = 0
    failed_tests: int = 0
    skipped_tests: int = 0
    execution_time: float = 0.0
    coverage_percentage: float = 0.0
    output_files: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)


class TestRunner:
    def __init__(self, config: OrbConfig):
        self.config = config

        # Framework-specific test configurations
        self.framework_configs = {
            "nodejs": {
                "detection_files": ["package.json"],
                "test_commands": {
                    "default": ["npm", "test"],
                    "jest": ["npx", "jest"],
                    "mocha": ["npx", "mocha"],
                    "vitest": ["npx", "vitest", "run"],
                    "cypress": ["npx", "cypress", "run"],
                    "playwright": ["npx", "playwright", "test"],
                },
                "coverage_commands": {
                    "jest": ["npx", "jest", "--coverage"],
                    "nyc": ["npx", "nyc", "npm", "test"],
                    "c8": ["npx", "c8", "npm", "test"],
                },
                "parallel_commands": {
                    "jest": ["npx", "jest", "--maxWorkers={}"],
                    "vitest": ["npx", "vitest", "run", "--reporter=verbose", "--threads"],
                },
                "result_patterns": ["junit.xml", "test-results.xml", "coverage/lcov.info"],
            },
            "python": {
                "detection_files": [
                    "requirements.txt",
                    "setup.py",
                    "pyproject.toml",
                    "pytest.ini",
                    "tox.ini",
                ],
                "test_commands": {
                    "default": ["python", "-m", "pytest"],
                    "pytest": ["python", "-m", "pytest"],
                    "unittest": ["python", "-m", "unittest", "discover"],
                    "nose2": ["nose2"],
                    "tox": ["tox"],
                },
                "coverage_commands": {
                    "pytest-cov": ["python", "-m", "pytest", "--cov=.", "--cov-report=xml"],
                    "coverage": ["coverage", "run", "-m", "pytest", "&&", "coverage", "xml"],
                },
                "parallel_commands": {
                    "pytest": ["python", "-m", "pytest", "-n", "{}"],
                    "pytest-xdist": ["python", "-m", "pytest", "-n", "auto"],
                },
                "result_patterns": ["junit.xml", "coverage.xml", ".coverage"],
            },
            "java": {
                "detection_files": ["pom.xml", "build.gradle", "build.gradle.kts"],
                "test_commands": {
                    "maven": ["mvn", "test"],
                    "gradle": ["./gradlew", "test"],
                    "maven-surefire": ["mvn", "surefire:test"],
                    "gradle-check": ["./gradlew", "check"],
                },
                "coverage_commands": {
                    "jacoco-maven": ["mvn", "jacoco:report"],
                    "jacoco-gradle": ["./gradlew", "jacocoTestReport"],
                },
                "parallel_commands": {
                    "maven": ["mvn", "test", "-T", "{}"],
                    "gradle": ["./gradlew", "test", "--parallel", "--max-workers={}"],
                },
                "result_patterns": [
                    "target/surefire-reports/*.xml",
                    "build/test-results/test/*.xml",
                ],
            },
            "go": {
                "detection_files": ["go.mod"],
                "test_commands": {
                    "default": ["go", "test", "./..."],
                    "verbose": ["go", "test", "-v", "./..."],
                    "race": ["go", "test", "-race", "./..."],
                    "bench": ["go", "test", "-bench=.", "./..."],
                },
                "coverage_commands": {
                    "coverage": ["go", "test", "-coverprofile=coverage.out", "./..."],
                    "coverage-html": [
                        "go",
                        "tool",
                        "cover",
                        "-html=coverage.out",
                        "-o",
                        "coverage.html",
                    ],
                },
                "parallel_commands": {"parallel": ["go", "test", "-parallel", "{}", "./..."]},
                "result_patterns": ["coverage.out", "test-results.json"],
            },
            "rust": {
                "detection_files": ["Cargo.toml"],
                "test_commands": {
                    "default": ["cargo", "test"],
                    "release": ["cargo", "test", "--release"],
                    "all": ["cargo", "test", "--all"],
                    "doc": ["cargo", "test", "--doc"],
                },
                "coverage_commands": {
                    "tarpaulin": ["cargo", "tarpaulin", "--out", "xml"],
                    "grcov": ["cargo", "test", "--", "--nocapture"],
                },
                "parallel_commands": {"parallel": ["cargo", "test", "--", "--test-threads", "{}"]},
                "result_patterns": ["cobertura.xml", "tarpaulin-report.html"],
            },
            "php": {
                "detection_files": ["composer.json", "phpunit.xml"],
                "test_commands": {
                    "default": ["php", "vendor/bin/phpunit"],
                    "phpunit": ["./vendor/bin/phpunit"],
                    "pest": ["./vendor/bin/pest"],
                    "codeception": ["./vendor/bin/codecept", "run"],
                },
                "coverage_commands": {
                    "phpunit-coverage": [
                        "./vendor/bin/phpunit",
                        "--coverage-clover",
                        "coverage.xml",
                    ]
                },
                "parallel_commands": {"paratest": ["./vendor/bin/paratest", "-p", "{}"]},
                "result_patterns": ["junit.xml", "coverage.xml"],
            },
            "ruby": {
                "detection_files": ["Gemfile", "spec/", "test/"],
                "test_commands": {
                    "default": ["bundle", "exec", "rspec"],
                    "rspec": ["bundle", "exec", "rspec"],
                    "minitest": ["bundle", "exec", "ruby", "-Itest", "test/"],
                    "cucumber": ["bundle", "exec", "cucumber"],
                },
                "coverage_commands": {
                    "simplecov": [
                        "bundle",
                        "exec",
                        "rspec",
                    ]  # SimpleCov is typically configured in spec_helper
                },
                "parallel_commands": {
                    "parallel_rspec": ["bundle", "exec", "parallel_rspec", "spec/", "-n", "{}"]
                },
                "result_patterns": ["junit.xml", "coverage/index.html"],
            },
            "dotnet": {
                "detection_files": ["*.csproj", "*.sln"],
                "test_commands": {
                    "default": ["dotnet", "test"],
                    "verbose": ["dotnet", "test", "--verbosity", "detailed"],
                    "no-build": ["dotnet", "test", "--no-build"],
                },
                "coverage_commands": {
                    "coverlet": ["dotnet", "test", '--collect:"XPlat Code Coverage"'],
                    "reportgenerator": ["dotnet", "tool", "run", "reportgenerator"],
                },
                "parallel_commands": {"parallel": ["dotnet", "test", "--parallel"]},
                "result_patterns": ["TestResults/*.xml", "coverage.xml"],
            },
        }

    def detect_framework(self, project_path: str = ".") -> Optional[str]:
        """Detect test framework based on project files"""
        project_path = Path(project_path)

        logger.info(f"🔍 Detecting test framework in {project_path.absolute()}...")

        # Check each framework's detection files
        for framework_name, framework_config in self.framework_configs.items():
            for detection_file in framework_config["detection_files"]:
                if "*" in detection_file:
                    # Handle glob patterns
                    matches = list(project_path.glob(detection_file))
                    if matches:
                        logger.info(
                            f"✅ Detected framework: {framework_name} (found: {[m.name for m in matches]})"
                        )
                        return framework_name
                else:
                    # Check regular file or directory
                    if (project_path / detection_file).exists():
                        logger.info(
                            f"✅ Detected framework: {framework_name} (found: {detection_file})"
                        )
                        return framework_name

        logger.warning("⚠️  No test framework detected")
        return None

    def detect_test_runner(self, framework: str, project_path: str = ".") -> str:
        """Detect the specific test runner for a framework"""
        project_path = Path(project_path)

        if framework == "nodejs":
            # Check package.json for test runners
            package_json_path = project_path / "package.json"
            if package_json_path.exists():
                try:
                    package_data = FileUtils.read_json(str(package_json_path))

                    # Check dependencies for test frameworks
                    all_deps = {}
                    all_deps.update(package_data.get("dependencies", {}))
                    all_deps.update(package_data.get("devDependencies", {}))

                    if "jest" in all_deps:
                        return "jest"
                    elif "vitest" in all_deps:
                        return "vitest"
                    elif "mocha" in all_deps:
                        return "mocha"
                    elif "cypress" in all_deps:
                        return "cypress"
                    elif "playwright" in all_deps or "@playwright/test" in all_deps:
                        return "playwright"
                except:
                    pass

        elif framework == "python":
            # Check for pytest configuration
            if (project_path / "pytest.ini").exists() or (project_path / "pyproject.toml").exists():
                return "pytest"
            elif (project_path / "tox.ini").exists():
                return "tox"
            elif (project_path / "nose2.cfg").exists():
                return "nose2"

        elif framework == "java":
            if (project_path / "pom.xml").exists():
                return "maven"
            elif (project_path / "build.gradle").exists() or (
                project_path / "build.gradle.kts"
            ).exists():
                return "gradle"

        # Return default for framework
        return "default"

    def prepare_test_environment(self, config: TestConfig) -> bool:
        """Prepare test environment and directories"""
        try:
            # Create output directory
            output_path = Path(config.output_directory)
            output_path.mkdir(parents=True, exist_ok=True)

            # Set environment variables
            env_vars = {
                "CI": "true",
                "TEST_RESULTS_DIR": config.output_directory,
                **config.environment_variables,
            }

            for key, value in env_vars.items():
                os.environ[key] = value

            logger.info(f"📁 Test environment prepared: {config.output_directory}")
            return True

        except Exception as e:
            logger.error(f"❌ Failed to prepare test environment: {e}")
            return False

    def build_test_command(self, config: TestConfig) -> List[str]:
        """Build the test command based on configuration"""

        if config.test_command:
            # Use custom test command
            return config.test_command.split()

        framework_config = self.framework_configs.get(config.framework, {})
        test_commands = framework_config.get("test_commands", {})

        # Detect specific test runner
        test_runner = self.detect_test_runner(config.framework)

        # Get base command
        base_command = test_commands.get(test_runner, test_commands.get("default", []))

        if not base_command:
            raise ValueError(f"No test command available for framework: {config.framework}")

        command = base_command.copy()

        # Add coverage if enabled
        if config.coverage_enabled:
            coverage_commands = framework_config.get("coverage_commands", {})
            if test_runner in coverage_commands:
                command = coverage_commands[test_runner].copy()

        # Add parallel execution if enabled
        if config.parallel_execution and config.parallel_workers > 1:
            parallel_commands = framework_config.get("parallel_commands", {})
            if test_runner in parallel_commands:
                parallel_template = parallel_commands[test_runner]
                if isinstance(parallel_template, list):
                    # Replace placeholder with worker count
                    command = [
                        arg.format(config.parallel_workers) if "{}" in str(arg) else arg
                        for arg in parallel_template
                    ]

        # Add test pattern filtering
        if config.test_pattern:
            if config.framework == "nodejs" and test_runner == "jest":
                command.extend(["--testPathPattern", config.test_pattern])
            elif config.framework == "python" and test_runner == "pytest":
                command.extend(["-k", config.test_pattern])
            elif config.framework == "go":
                command.extend(["-run", config.test_pattern])

        # Add exclusion patterns
        if config.exclude_pattern:
            if config.framework == "nodejs" and test_runner == "jest":
                command.extend(["--testPathIgnorePatterns", config.exclude_pattern])
            elif config.framework == "python" and test_runner == "pytest":
                command.extend(["--ignore", config.exclude_pattern])

        # Add output formatting
        if config.framework == "nodejs":
            if test_runner == "jest":
                command.extend(["--outputFile", f"{config.output_directory}/jest-results.json"])
        elif config.framework == "python":
            if test_runner == "pytest":
                command.extend(
                    ["--junit-xml", f"{config.output_directory}/junit.xml", "--tb=short"]
                )
        elif config.framework == "java":
            # Maven/Gradle handle output automatically
            pass

        logger.info(f"🔧 Test command: {' '.join(command)}")
        return command

    def execute_tests(self, config: TestConfig) -> TestResult:
        """Execute tests with comprehensive result parsing"""

        start_time = time.time()

        logger.info(f"🚀 Running tests for {config.framework}...")

        result = TestResult(framework=config.framework, success=False, exit_code=1)

        try:
            # Prepare environment
            if not self.prepare_test_environment(config):
                result.errors.append("Failed to prepare test environment")
                return result

            # Build test command
            command = self.build_test_command(config)

            # Execute tests
            logger.info(f"▶️  Executing: {' '.join(command)}")

            process = subprocess.run(
                command,
                cwd=config.test_directory,
                capture_output=True,
                text=True,
                timeout=config.timeout,
            )

            result.exit_code = process.returncode
            result.success = process.returncode == 0
            result.execution_time = time.time() - start_time

            # Parse test results from output
            self._parse_test_output(process.stdout, process.stderr, result)

            # Find and process result files
            self._process_result_files(config, result)

            if result.success:
                logger.info(f"✅ Tests completed successfully in {result.execution_time:.1f}s")
                logger.info(
                    f"📊 Results: {result.passed_tests} passed, {result.failed_tests} failed, {result.skipped_tests} skipped"
                )
            else:
                logger.error(f"❌ Tests failed after {result.execution_time:.1f}s")
                if process.stderr:
                    result.errors.append(process.stderr)

        except subprocess.TimeoutExpired:
            result.errors.append(f"Tests timed out after {config.timeout} seconds")
            result.execution_time = config.timeout
            logger.error(f"⏱️  Tests timed out after {config.timeout} seconds")

        except Exception as e:
            result.errors.append(str(e))
            result.execution_time = time.time() - start_time
            logger.error(f"❌ Test execution failed: {e}")

        return result

    def _parse_test_output(self, stdout: str, stderr: str, result: TestResult):
        """Parse test output to extract test counts and coverage"""

        combined_output = stdout + "\n" + stderr

        # Framework-specific parsing
        if result.framework == "nodejs":
            self._parse_nodejs_output(combined_output, result)
        elif result.framework == "python":
            self._parse_python_output(combined_output, result)
        elif result.framework == "java":
            self._parse_java_output(combined_output, result)
        elif result.framework == "go":
            self._parse_go_output(combined_output, result)
        elif result.framework == "rust":
            self._parse_rust_output(combined_output, result)

    def _parse_nodejs_output(self, output: str, result: TestResult):
        """Parse Node.js test output (Jest, Mocha, etc.)"""
        import re

        # Jest patterns
        jest_summary = re.search(
            r"Tests:\s+(\d+)\s+failed,\s+(\d+)\s+passed,\s+(\d+)\s+total", output
        )
        if jest_summary:
            result.failed_tests = int(jest_summary.group(1))
            result.passed_tests = int(jest_summary.group(2))
            result.total_tests = int(jest_summary.group(3))

        # Coverage percentage
        coverage_match = re.search(r"All files.*?(\d+\.?\d*)\s*%", output)
        if coverage_match:
            result.coverage_percentage = float(coverage_match.group(1))

    def _parse_python_output(self, output: str, result: TestResult):
        """Parse Python test output (pytest, unittest, etc.)"""
        import re

        # Pytest patterns
        pytest_summary = re.search(r"=+ (\d+) failed,?\s*(\d+) passed", output)
        if pytest_summary:
            result.failed_tests = int(pytest_summary.group(1))
            result.passed_tests = int(pytest_summary.group(2))
            result.total_tests = result.failed_tests + result.passed_tests

        # Skipped tests
        skipped_match = re.search(r"(\d+) skipped", output)
        if skipped_match:
            result.skipped_tests = int(skipped_match.group(1))

        # Coverage percentage
        coverage_match = re.search(r"TOTAL.*?(\d+)%", output)
        if coverage_match:
            result.coverage_percentage = int(coverage_match.group(1))

    def _parse_java_output(self, output: str, result: TestResult):
        """Parse Java test output (Maven, Gradle)"""
        import re

        # Maven Surefire patterns
        maven_match = re.search(
            r"Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+)", output
        )
        if maven_match:
            result.total_tests = int(maven_match.group(1))
            result.failed_tests = int(maven_match.group(2)) + int(maven_match.group(3))
            result.skipped_tests = int(maven_match.group(4))
            result.passed_tests = result.total_tests - result.failed_tests - result.skipped_tests

    def _parse_go_output(self, output: str, result: TestResult):
        """Parse Go test output"""
        import re

        # Count test functions
        test_lines = [
            line
            for line in output.split("\n")
            if line.startswith("--- PASS:") or line.startswith("--- FAIL:")
        ]
        result.total_tests = len(test_lines)
        result.failed_tests = len([line for line in test_lines if line.startswith("--- FAIL:")])
        result.passed_tests = result.total_tests - result.failed_tests

        # Coverage percentage
        coverage_match = re.search(r"coverage: (\d+\.?\d*)% of statements", output)
        if coverage_match:
            result.coverage_percentage = float(coverage_match.group(1))

    def _parse_rust_output(self, output: str, result: TestResult):
        """Parse Rust test output"""
        import re

        # Rust test summary
        summary_match = re.search(
            r"test result: (\w+)\. (\d+) passed; (\d+) failed; (\d+) ignored", output
        )
        if summary_match:
            result.passed_tests = int(summary_match.group(2))
            result.failed_tests = int(summary_match.group(3))
            result.skipped_tests = int(summary_match.group(4))
            result.total_tests = result.passed_tests + result.failed_tests + result.skipped_tests

    def _process_result_files(self, config: TestConfig, result: TestResult):
        """Find and process generated result files"""

        output_dir = Path(config.output_directory)
        framework_config = self.framework_configs.get(config.framework, {})
        result_patterns = framework_config.get("result_patterns", [])

        # Find result files
        found_files = []
        for pattern in result_patterns:
            if "*" in pattern:
                found_files.extend(list(Path(".").glob(pattern)))
            else:
                file_path = Path(pattern)
                if file_path.exists():
                    found_files.append(file_path)

        # Copy result files to output directory
        for file_path in found_files:
            try:
                dest_path = output_dir / file_path.name
                if file_path.is_file():
                    import shutil

                    shutil.copy2(file_path, dest_path)
                    result.output_files.append(str(dest_path))
                    logger.info(f"📄 Copied result file: {dest_path}")
            except Exception as e:
                result.warnings.append(f"Failed to copy result file {file_path}: {e}")

    def generate_summary_report(self, result: TestResult, output_dir: str):
        """Generate comprehensive test summary report"""

        summary_text = f"""# Test Execution Summary

## Framework: {result.framework}
- Success: {result.success}
- Exit Code: {result.exit_code}
- Execution Time: {result.execution_time:.2f}s

## Test Results
- Total Tests: {result.total_tests}
- Passed Tests: {result.passed_tests}
- Failed Tests: {result.failed_tests}
- Skipped Tests: {result.skipped_tests}
- Success Rate: {(result.passed_tests / result.total_tests * 100) if result.total_tests > 0 else 0:.1f}%

## Coverage
- Coverage Percentage: {result.coverage_percentage:.1f}%

## Output Files
{chr(10).join(f"- {file}" for file in result.output_files)}

## Warnings
{chr(10).join(f"- {warning}" for warning in result.warnings)}

## Errors
{chr(10).join(f"- {error}" for error in result.errors)}

Generated: {time.strftime('%Y-%m-%d %H:%M:%S')}
"""

        # Write text summary
        summary_file = Path(output_dir) / "test-summary.txt"
        with open(summary_file, "w") as f:
            f.write(summary_text)

        # Write JSON summary
        summary_json = {
            "framework": result.framework,
            "success": result.success,
            "exit_code": result.exit_code,
            "execution_time": result.execution_time,
            "test_results": {
                "total_tests": result.total_tests,
                "passed_tests": result.passed_tests,
                "failed_tests": result.failed_tests,
                "skipped_tests": result.skipped_tests,
                "success_rate": (
                    (result.passed_tests / result.total_tests * 100)
                    if result.total_tests > 0
                    else 0
                ),
            },
            "coverage_percentage": result.coverage_percentage,
            "output_files": result.output_files,
            "warnings": result.warnings,
            "errors": result.errors,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        }

        FileUtils.write_json(str(Path(output_dir) / "test-summary.json"), summary_json)

        logger.info(f"📄 Test summary generated: {summary_file}")


def main():
    """Main test runner logic"""
    parser = argparse.ArgumentParser(
        description="Run tests with advanced framework detection and reporting"
    )
    parser.add_argument("--framework", help="Test framework (auto-detected if not provided)")
    parser.add_argument("--test-command", help="Custom test command to execute")
    parser.add_argument("--test-directory", default=".", help="Directory containing tests")
    parser.add_argument(
        "--output-directory", default="test-results", help="Output directory for test results"
    )
    parser.add_argument(
        "--no-coverage",
        dest="coverage_enabled",
        action="store_false",
        default=True,
        help="Disable coverage collection",
    )
    parser.add_argument("--parallel", action="store_true", help="Enable parallel test execution")
    parser.add_argument(
        "--parallel-workers", type=int, default=1, help="Number of parallel workers"
    )
    parser.add_argument("--test-pattern", help="Pattern to filter tests")
    parser.add_argument("--exclude-pattern", help="Pattern to exclude tests")
    parser.add_argument(
        "--timeout", type=int, default=3600, help="Test execution timeout in seconds"
    )
    parser.add_argument("--env", action="append", help="Environment variables (KEY=VALUE)")
    parser.add_argument(
        "--output-format", choices=["text", "json"], default="text", help="Output format"
    )

    args = parser.parse_args()

    try:
        config = OrbConfig()
        runner = TestRunner(config)

        # Auto-detect framework if not provided
        framework = args.framework
        if not framework:
            framework = runner.detect_framework(args.test_directory)
            if not framework:
                logger.error("❌ Could not detect test framework")
                return 1

        # Parse environment variables
        env_vars = {}
        if args.env:
            for env_var in args.env:
                if "=" in env_var:
                    key, value = env_var.split("=", 1)
                    env_vars[key] = value

        # Create test configuration
        test_config = TestConfig(
            framework=framework,
            test_command=args.test_command,
            test_directory=args.test_directory,
            output_directory=args.output_directory,
            coverage_enabled=args.coverage_enabled,
            parallel_execution=args.parallel,
            parallel_workers=args.parallel_workers,
            test_pattern=args.test_pattern,
            exclude_pattern=args.exclude_pattern,
            timeout=args.timeout,
            environment_variables=env_vars,
        )

        # Execute tests
        result = runner.execute_tests(test_config)

        # Generate summary report
        runner.generate_summary_report(result, args.output_directory)

        # Output results
        if args.output_format == "json":
            output = {
                "framework": result.framework,
                "success": result.success,
                "exit_code": result.exit_code,
                "total_tests": result.total_tests,
                "passed_tests": result.passed_tests,
                "failed_tests": result.failed_tests,
                "skipped_tests": result.skipped_tests,
                "execution_time": result.execution_time,
                "coverage_percentage": result.coverage_percentage,
                "output_files": result.output_files,
                "warnings": result.warnings,
                "errors": result.errors,
            }
            print(json.dumps(output, indent=2))
        else:
            print(f"Framework: {result.framework}")
            print(f"Success: {result.success}")
            print(f"Tests: {result.passed_tests}/{result.total_tests} passed")
            print(f"Coverage: {result.coverage_percentage:.1f}%")
            print(f"Execution Time: {result.execution_time:.1f}s")

            if result.warnings:
                print(f"Warnings: {len(result.warnings)}")

            if result.errors:
                print(f"Errors: {len(result.errors)}")

        return result.exit_code

    except Exception as e:
        logger.error(f"Test runner failed: {e}")
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)

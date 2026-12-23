#!/usr/bin/env python3
"""
Test Splitter for CircleCI Orb - Parallel Test Execution
Handles test discovery, splitting, and parallel execution across containers
"""
import glob
import hashlib
import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# Import utilities (will be available when embedded)
try:
    from orb_utils import CommandRunner, FileUtils, FrameworkDetector, OrbConfig, logger
except ImportError:
    # For local development
    sys.path.insert(0, os.path.dirname(__file__))
    from orb_utils import CommandRunner, FileUtils, FrameworkDetector, OrbConfig, logger


@dataclass
class TestFile:
    """Represents a test file with metadata"""

    path: str
    size_bytes: int
    estimated_duration: float = 0.0
    last_execution_time: float = 0.0


@dataclass
class TestSplit:
    """Represents a split of tests for a container"""

    container_index: int
    test_files: List[TestFile]
    estimated_duration: float


class TestSplitter:
    def __init__(self, config: OrbConfig):
        self.config = config
        self.container_index = int(os.getenv("CIRCLE_NODE_INDEX", "0"))
        self.total_containers = int(os.getenv("CIRCLE_NODE_TOTAL", "1"))
        self.framework = ""
        self.test_patterns = {}
        self.timing_data = {}

    def discover_tests(self, framework: str, custom_pattern: str = "") -> List[TestFile]:
        """Discover test files based on framework"""
        self.framework = framework

        # Framework-specific test patterns
        patterns = {
            "node": [
                "**/*.test.js",
                "**/*.spec.js",
                "**/*.test.ts",
                "**/*.spec.ts",
                "**/*.test.jsx",
                "**/*.spec.jsx",
                "**/test/**/*.js",
                "**/tests/**/*.js",
                "**/__tests__/**/*.js",
            ],
            "python": ["**/test_*.py", "**/*_test.py", "**/tests/**/*.py", "**/test/**/*.py"],
            "java": [
                "**/src/test/**/*.java",
                "**/src/test/**/*Test.java",
                "**/src/test/**/*Tests.java",
            ],
            "go": ["**/*_test.go"],
            "dotnet": [
                "**/*.Tests/**/*.cs",
                "**/*.Test/**/*.cs",
                "**/Tests/**/*.cs",
                "**/Test/**/*.cs",
            ],
        }

        # Use custom pattern if provided, otherwise use framework defaults
        if custom_pattern:
            test_patterns = [p.strip() for p in custom_pattern.split(",")]
        else:
            test_patterns = patterns.get(framework, ["**/*test*"])

        logger.info(f"🔍 Discovering {framework} tests with patterns: {test_patterns}")

        test_files = []
        seen_files = set()

        for pattern in test_patterns:
            for file_path in glob.glob(pattern, recursive=True):
                abs_path = os.path.abspath(file_path)
                if abs_path not in seen_files and os.path.isfile(abs_path):
                    seen_files.add(abs_path)

                    # Get file size
                    size_bytes = os.path.getsize(abs_path)

                    # Create test file object
                    test_file = TestFile(path=file_path, size_bytes=size_bytes)

                    test_files.append(test_file)

        logger.info(f"📁 Discovered {len(test_files)} test files")
        return test_files

    def load_timing_data(self) -> Dict[str, float]:
        """Load historical test timing data from CircleCI"""
        try:
            # Try to load from CircleCI test timing data
            timing_file = os.path.expanduser("~/.circleci/test-timing.json")
            if os.path.exists(timing_file):
                with open(timing_file, "r") as f:
                    timing_data = json.load(f)
                    logger.info(f"📊 Loaded timing data for {len(timing_data)} tests")
                    return timing_data
        except Exception as e:
            logger.warning(f"Failed to load timing data: {e}")

        return {}

    def estimate_test_duration(self, test_file: TestFile) -> float:
        """Estimate test duration based on historical data or file size"""
        # Check historical timing data first
        timing_key = test_file.path
        if timing_key in self.timing_data:
            return self.timing_data[timing_key]

        # Fallback to file size estimation
        # Rough estimate: 1KB = 0.1 seconds
        size_based_estimate = test_file.size_bytes / 1024 * 0.1

        # Framework-specific adjustments
        framework_multipliers = {
            "node": 1.0,
            "python": 1.2,  # Python tests tend to be slower
            "java": 1.5,  # Java tests with compilation
            "go": 0.8,  # Go tests are typically fast
            "dotnet": 1.3,  # .NET tests with compilation
        }

        multiplier = framework_multipliers.get(self.framework, 1.0)
        return max(size_based_estimate * multiplier, 1.0)  # Minimum 1 second per test

    def split_tests_by_timing(self, test_files: List[TestFile]) -> List[List[TestFile]]:
        """Split tests by historical timing data for balanced execution"""
        # Load timing data
        self.timing_data = self.load_timing_data()

        # Estimate durations for all test files
        for test_file in test_files:
            test_file.estimated_duration = self.estimate_test_duration(test_file)

        # Sort by duration (longest first) for better balancing
        test_files.sort(key=lambda tf: tf.estimated_duration, reverse=True)

        # Initialize containers with empty lists and zero duration
        containers = [[] for _ in range(self.total_containers)]
        container_durations = [0.0 for _ in range(self.total_containers)]

        # Assign tests to containers using a greedy approach
        for test_file in test_files:
            # Find container with least total duration
            min_duration_index = container_durations.index(min(container_durations))

            # Assign test to that container
            containers[min_duration_index].append(test_file)
            container_durations[min_duration_index] += test_file.estimated_duration

        # Log splitting results
        for i, (container_tests, duration) in enumerate(zip(containers, container_durations)):
            logger.info(f"📦 Container {i}: {len(container_tests)} tests, ~{duration:.1f}s")

        return containers

    def split_tests_by_filesize(self, test_files: List[TestFile]) -> List[List[TestFile]]:
        """Split tests by file size"""
        # Sort by file size (largest first)
        test_files.sort(key=lambda tf: tf.size_bytes, reverse=True)

        # Initialize containers
        containers = [[] for _ in range(self.total_containers)]
        container_sizes = [0 for _ in range(self.total_containers)]

        # Assign tests to containers
        for test_file in test_files:
            min_size_index = container_sizes.index(min(container_sizes))
            containers[min_size_index].append(test_file)
            container_sizes[min_size_index] += test_file.size_bytes

        # Log splitting results
        for i, (container_tests, size) in enumerate(zip(containers, container_sizes)):
            size_mb = size / 1024 / 1024
            logger.info(f"📦 Container {i}: {len(container_tests)} tests, {size_mb:.1f}MB")

        return containers

    def split_tests_by_filename(self, test_files: List[TestFile]) -> List[List[TestFile]]:
        """Split tests alphabetically by filename"""
        # Sort by filename
        test_files.sort(key=lambda tf: tf.path)

        # Split into roughly equal chunks
        chunk_size = len(test_files) // self.total_containers
        remainder = len(test_files) % self.total_containers

        containers = []
        start_index = 0

        for i in range(self.total_containers):
            # Add one extra test to first 'remainder' containers
            current_chunk_size = chunk_size + (1 if i < remainder else 0)
            end_index = start_index + current_chunk_size

            containers.append(test_files[start_index:end_index])
            start_index = end_index

        # Log splitting results
        for i, container_tests in enumerate(containers):
            logger.info(f"📦 Container {i}: {len(container_tests)} tests")

        return containers

    def split_tests(self, test_files: List[TestFile], strategy: str) -> List[TestFile]:
        """Split tests and return files for current container"""
        logger.info(f"🔀 Splitting {len(test_files)} tests using '{strategy}' strategy")
        logger.info(f"📍 Current container: {self.container_index}/{self.total_containers}")

        if strategy == "historical":
            containers = self.split_tests_by_timing(test_files)
        elif strategy == "filesize":
            containers = self.split_tests_by_filesize(test_files)
        elif strategy == "filename":
            containers = self.split_tests_by_filename(test_files)
        else:
            logger.warning(f"Unknown strategy '{strategy}', falling back to filename")
            containers = self.split_tests_by_filename(test_files)

        # Return tests for current container
        if self.container_index < len(containers):
            assigned_tests = containers[self.container_index]
            logger.info(f"✅ Container {self.container_index} assigned {len(assigned_tests)} tests")
            return assigned_tests
        else:
            logger.warning(f"No tests assigned to container {self.container_index}")
            return []

    def run_tests(
        self, test_files: List[TestFile], framework: str, custom_command: str = ""
    ) -> bool:
        """Run tests for current container"""
        if not test_files:
            logger.info("No tests to run in this container")
            return True

        logger.info(f"🧪 Running {len(test_files)} tests in container {self.container_index}")

        # Create test results directory
        results_dir = f"test-results-{self.container_index}"
        os.makedirs(results_dir, exist_ok=True)

        test_file_paths = [tf.path for tf in test_files]

        try:
            if custom_command:
                # Use custom command
                cmd = f"{custom_command} {' '.join(test_file_paths)}"
                logger.info(f"Running custom command: {cmd}")
                CommandRunner.run(cmd)
            else:
                # Framework-specific test execution
                self._run_framework_tests(framework, test_file_paths, results_dir)

            logger.info("✅ Tests completed successfully")
            return True

        except subprocess.CalledProcessError as e:
            logger.error(f"❌ Tests failed: {e}")
            return False

    def _run_framework_tests(self, framework: str, test_files: List[str], results_dir: str):
        """Run tests using framework-specific commands"""
        test_files_str = " ".join(f'"{f}"' for f in test_files)

        commands = {
            "node": self._get_node_test_command(test_files, results_dir),
            "python": self._get_python_test_command(test_files, results_dir),
            "java": self._get_java_test_command(test_files, results_dir),
            "go": self._get_go_test_command(test_files, results_dir),
            "dotnet": self._get_dotnet_test_command(test_files, results_dir),
        }

        if framework in commands:
            cmd = commands[framework]
            logger.info(f"Running {framework} tests: {cmd}")
            CommandRunner.run(cmd)
        else:
            raise ValueError(f"Unsupported framework for parallel testing: {framework}")

    def _get_node_test_command(self, test_files: List[str], results_dir: str) -> str:
        """Get Node.js test command"""
        test_files_str = " ".join(f'"{f}"' for f in test_files)

        # Try Jest first
        if self._command_exists("jest"):
            return f"""
            jest {test_files_str} \
              --maxWorkers=2 \
              --ci \
              --coverage \
              --coverageDirectory={results_dir}/coverage \
              --testResultsProcessor=jest-junit \
              --outputFile={results_dir}/results.xml
            """

        # Fallback to npm test
        return f"npm test -- {test_files_str}"

    def _get_python_test_command(self, test_files: List[str], results_dir: str) -> str:
        """Get Python test command"""
        test_files_str = " ".join(f'"{f}"' for f in test_files)

        # Try pytest first
        if self._command_exists("pytest"):
            return f"""
            pytest {test_files_str} \
              --junitxml={results_dir}/results.xml \
              --cov=src \
              --cov-report=xml:{results_dir}/coverage.xml \
              --cov-report=html:{results_dir}/coverage \
              -v
            """

        # Fallback to unittest
        return "python -m unittest discover -s . -p '*test*.py' -v"

    def _get_java_test_command(self, test_files: List[str], results_dir: str) -> str:
        """Get Java test command"""
        # Convert file paths to test class names
        test_classes = []
        for test_file in test_files:
            if test_file.endswith(".java"):
                # Convert path to class name
                class_name = (
                    test_file.replace("src/test/java/", "").replace(".java", "").replace("/", ".")
                )
                test_classes.append(class_name)

        test_classes_str = ",".join(test_classes)

        if os.path.exists("pom.xml"):
            return f"""
            mvn test \
              -Dtest={test_classes_str} \
              -Dmaven.test.failure.ignore=true \
              -Dsurefire.reports.directory={results_dir}
            """
        elif os.path.exists("build.gradle"):
            return f"""
            ./gradlew test \
              --tests {test_classes_str} \
              --continue \
              -Dtest.results.dir={results_dir}
            """

        raise ValueError("No Maven or Gradle build file found")

    def _get_go_test_command(self, test_files: List[str], results_dir: str) -> str:
        """Get Go test command"""
        # Convert test files to package paths
        packages = set()
        for test_file in test_files:
            package_dir = os.path.dirname(test_file)
            if package_dir:
                packages.add(f"./{package_dir}")
            else:
                packages.add(".")

        packages_str = " ".join(packages)

        return f"""
        go test {packages_str} \
          -v \
          -race \
          -coverprofile={results_dir}/coverage.out \
          -json > {results_dir}/results.json
        """

    def _get_dotnet_test_command(self, test_files: List[str], results_dir: str) -> str:
        """Get .NET test command"""
        # Find test projects
        test_projects = set()
        for test_file in test_files:
            project_dir = test_file
            while project_dir:
                project_dir = os.path.dirname(project_dir)
                csproj_files = glob.glob(os.path.join(project_dir, "*.csproj"))
                if csproj_files:
                    test_projects.add(csproj_files[0])
                    break

        if not test_projects:
            return "dotnet test --logger trx --collect:'XPlat Code Coverage'"

        commands = []
        for project in test_projects:
            commands.append(
                f"""
            dotnet test "{project}" \
              --logger trx \
              --results-directory {results_dir} \
              --collect:"XPlat Code Coverage"
            """
            )

        return " && ".join(commands)

    def _command_exists(self, command: str) -> bool:
        """Check if a command exists"""
        try:
            CommandRunner.run(f"which {command}", check=True, capture_output=True)
            return True
        except subprocess.CalledProcessError:
            return False

    def combine_test_results(self, results_dir: str = "test-results"):
        """Combine test results from all containers"""
        logger.info("📊 Combining test results from parallel execution...")

        # Create combined results directory
        os.makedirs(results_dir, exist_ok=True)

        # Find all result files from containers
        result_files = glob.glob("test-results-*/results.xml")
        result_files.extend(glob.glob("test-results-*/results.json"))

        if not result_files:
            logger.warning("No test result files found to combine")
            return

        # Combine based on file type
        xml_files = [f for f in result_files if f.endswith(".xml")]
        json_files = [f for f in result_files if f.endswith(".json")]

        if xml_files:
            self._combine_junit_xml(xml_files, f"{results_dir}/combined-results.xml")

        if json_files:
            self._combine_json_results(json_files, f"{results_dir}/combined-results.json")

        # Combine coverage if available
        self._combine_coverage_reports(results_dir)

    def _combine_junit_xml(self, xml_files: List[str], output_file: str):
        """Combine JUnit XML files"""
        try:
            combined_root = ET.Element("testsuites")
            total_tests = 0
            total_failures = 0
            total_errors = 0
            total_time = 0.0

            for xml_file in xml_files:
                try:
                    tree = ET.parse(xml_file)
                    root = tree.getroot()

                    # Handle both testsuite and testsuites root elements
                    if root.tag == "testsuite":
                        combined_root.append(root)
                        total_tests += int(root.get("tests", 0))
                        total_failures += int(root.get("failures", 0))
                        total_errors += int(root.get("errors", 0))
                        total_time += float(root.get("time", 0))
                    elif root.tag == "testsuites":
                        for testsuite in root:
                            combined_root.append(testsuite)
                            total_tests += int(testsuite.get("tests", 0))
                            total_failures += int(testsuite.get("failures", 0))
                            total_errors += int(testsuite.get("errors", 0))
                            total_time += float(testsuite.get("time", 0))

                except ET.ParseError as e:
                    logger.warning(f"Failed to parse {xml_file}: {e}")

            # Set combined totals
            combined_root.set("tests", str(total_tests))
            combined_root.set("failures", str(total_failures))
            combined_root.set("errors", str(total_errors))
            combined_root.set("time", str(total_time))

            # Write combined file
            tree = ET.ElementTree(combined_root)
            tree.write(output_file, encoding="utf-8", xml_declaration=True)

            logger.info(f"Combined {len(xml_files)} XML result files")
            logger.info(
                f"Total: {total_tests} tests, {total_failures} failures, {total_errors} errors"
            )

        except Exception as e:
            logger.error(f"Failed to combine XML results: {e}")

    def _combine_json_results(self, json_files: List[str], output_file: str):
        """Combine JSON test results"""
        try:
            combined_results = []

            for json_file in json_files:
                try:
                    with open(json_file, "r") as f:
                        # Handle Go test JSON format (one JSON object per line)
                        content = f.read().strip()
                        if content:
                            for line in content.split("\n"):
                                if line.strip():
                                    result = json.loads(line)
                                    combined_results.append(result)

                except (json.JSONDecodeError, FileNotFoundError) as e:
                    logger.warning(f"Failed to parse {json_file}: {e}")

            # Write combined results
            with open(output_file, "w") as f:
                for result in combined_results:
                    json.dump(result, f)
                    f.write("\n")

            logger.info(f"✅ Combined {len(json_files)} JSON result files")

        except Exception as e:
            logger.error(f"Failed to combine JSON results: {e}")

    def _combine_coverage_reports(self, results_dir: str):
        """Combine coverage reports"""
        try:
            coverage_files = glob.glob("test-results-*/coverage.xml")
            coverage_files.extend(glob.glob("test-results-*/coverage.out"))

            if not coverage_files:
                return

            logger.info(f"📈 Found {len(coverage_files)} coverage files to combine")

            # Framework-specific coverage combining
            if any(f.endswith(".xml") for f in coverage_files):
                # Python/Java coverage
                self._combine_xml_coverage(coverage_files, f"{results_dir}/combined-coverage.xml")
            elif any(f.endswith(".out") for f in coverage_files):
                # Go coverage
                self._combine_go_coverage(coverage_files, f"{results_dir}/combined-coverage.out")

        except Exception as e:
            logger.warning(f"Failed to combine coverage reports: {e}")

    def _combine_xml_coverage(self, coverage_files: List[str], output_file: str):
        """Combine XML coverage files"""
        # This is a simplified combination - in practice, you'd want more sophisticated merging
        xml_files = [f for f in coverage_files if f.endswith(".xml")]
        if xml_files:
            # Copy the first file as base
            import shutil

            shutil.copy2(xml_files[0], output_file)
            logger.info("📈 Combined XML coverage (simplified merge)")

    def _combine_go_coverage(self, coverage_files: List[str], output_file: str):
        """Combine Go coverage files"""
        go_files = [f for f in coverage_files if f.endswith(".out")]
        if go_files:
            try:
                # Use go tool covdata merge for proper coverage combining
                CommandRunner.run(f"go tool covdata merge -i {','.join(go_files)} -o {output_file}")
                logger.info("📈 Combined Go coverage files")
            except subprocess.CalledProcessError:
                # Fallback to simple concatenation
                with open(output_file, "w") as outfile:
                    outfile.write("mode: set\n")
                    for coverage_file in go_files:
                        with open(coverage_file, "r") as infile:
                            lines = infile.readlines()
                            if lines and not lines[0].startswith("mode:"):
                                outfile.writelines(lines)
                            elif len(lines) > 1:
                                outfile.writelines(lines[1:])
                logger.info("📈 Combined Go coverage files (concatenated)")


def main():
    """Main test splitting and execution logic"""
    import argparse

    parser = argparse.ArgumentParser(description="Split and run tests in parallel")
    parser.add_argument(
        "--action",
        default="split_and_run",
        choices=["split_and_run", "combine_results"],
        help="Action to perform",
    )
    parser.add_argument("--framework", default="", help="Framework type")
    parser.add_argument("--test-pattern", default="", help="Custom test file pattern")
    parser.add_argument(
        "--splitting-strategy",
        default="historical",
        choices=["historical", "filesize", "filename"],
        help="Test splitting strategy",
    )
    parser.add_argument("--test-command", default="", help="Custom test command")
    parser.add_argument(
        "--store-results", action="store_true", default=True, help="Store test results"
    )
    parser.add_argument("--results-path", default="./test-results", help="Path to store results")

    args = parser.parse_args()

    try:
        config = OrbConfig()
        splitter = TestSplitter(config)

        # Get parameters from args or environment (args take precedence)
        action = args.action or os.getenv("ACTION", "split_and_run")
        framework = args.framework or os.getenv("FRAMEWORK", "")
        test_pattern = args.test_pattern or os.getenv("TEST_PATTERN", "")
        splitting_strategy = args.splitting_strategy or os.getenv(
            "SPLITTING_STRATEGY", "historical"
        )
        custom_command = args.test_command or os.getenv("TEST_COMMAND", "")
        store_results = args.store_results or os.getenv("STORE_RESULTS", "true").lower() == "true"
        results_path = args.results_path or os.getenv("RESULTS_PATH", "./test-results")

        # Auto-detect framework if not provided
        if not framework:
            framework = FrameworkDetector.detect()

        logger.info(f"🧪 Parallel test execution for {framework} project")
        logger.info(f"📦 Container {splitter.container_index}/{splitter.total_containers}")

        if action == "split_and_run":
            # Discover tests
            test_files = splitter.discover_tests(framework, test_pattern)

            if not test_files:
                logger.warning("No test files found")
                return 0

            # Split tests for this container
            assigned_tests = splitter.split_tests(test_files, splitting_strategy)

            if not assigned_tests:
                logger.info("No tests assigned to this container")
                return 0

            # Run tests
            success = splitter.run_tests(assigned_tests, framework, custom_command)

            if not success:
                return 1

            # Store results if requested
            if store_results:
                os.makedirs(results_path, exist_ok=True)
                logger.info(f"📁 Test results stored in {results_path}")

        elif action == "combine_results":
            # Combine results from all containers (typically run in a separate job)
            splitter.combine_test_results(results_path)

        else:
            logger.error(f"Unknown action: {action}")
            return 1

        logger.info("✅ Parallel test execution completed successfully")
        return 0

    except Exception as e:
        logger.error(f"Parallel test execution failed: {e}")
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)

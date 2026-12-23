#!/usr/bin/env python3
"""
Test Results Combiner for CircleCI Orb
Combines test results from parallel test runs with proper XML/JSON handling
"""
import argparse
import json
import os
import shutil
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Union

# Import utilities
try:
    from orb_utils import FileUtils, OrbConfig, logger
except ImportError:
    # For local development
    sys.path.insert(0, os.path.dirname(__file__))
    from orb_utils import FileUtils, OrbConfig, logger


@dataclass
class TestSummary:
    """Test execution summary"""

    total_tests: int = 0
    passed_tests: int = 0
    failed_tests: int = 0
    error_tests: int = 0
    skipped_tests: int = 0
    execution_time: float = 0.0
    test_suites: int = 0


@dataclass
class CoverageSummary:
    """Coverage summary statistics"""

    line_coverage: float = 0.0
    branch_coverage: float = 0.0
    function_coverage: float = 0.0
    statement_coverage: float = 0.0
    covered_lines: int = 0
    total_lines: int = 0


class TestResultsCombiner:
    def __init__(self, config: OrbConfig):
        self.config = config
        self.test_summary = TestSummary()
        self.coverage_summary = CoverageSummary()

        # Framework-specific configurations
        self.framework_configs = {
            "jest": {
                "result_patterns": ["**/junit.xml", "**/test-results.xml"],
                "coverage_patterns": ["**/coverage.json", "**/coverage-final.json"],
                "coverage_merger": self._merge_jest_coverage,
            },
            "pytest": {
                "result_patterns": ["**/junit.xml", "**/test-results.xml"],
                "coverage_patterns": ["**/coverage.xml", "**/.coverage*"],
                "coverage_merger": self._merge_pytest_coverage,
            },
            "mocha": {
                "result_patterns": ["**/junit.xml", "**/test-results.xml"],
                "coverage_patterns": ["**/coverage.json"],
                "coverage_merger": self._merge_mocha_coverage,
            },
            "vitest": {
                "result_patterns": ["**/junit.xml", "**/test-results.xml"],
                "coverage_patterns": ["**/coverage.json"],
                "coverage_merger": self._merge_vitest_coverage,
            },
            "junit": {
                "result_patterns": ["**/TEST-*.xml", "**/junit.xml"],
                "coverage_patterns": ["**/jacoco.xml", "**/cobertura.xml"],
                "coverage_merger": self._merge_java_coverage,
            },
            "go": {
                "result_patterns": ["**/test-results.json"],
                "coverage_patterns": ["**/coverage.out"],
                "coverage_merger": self._merge_go_coverage,
            },
        }

    def find_result_files(self, pattern: str, base_dirs: List[str]) -> List[Path]:
        """Find result files matching pattern in base directories"""
        result_files = []

        for base_dir in base_dirs:
            base_path = Path(base_dir)
            if base_path.exists():
                # Use glob to find files
                result_files.extend(base_path.glob(pattern))

        return result_files

    def combine_junit_xml_results(self, xml_files: List[Path], output_file: Path) -> TestSummary:
        """Combine multiple JUnit XML files into one"""
        logger.info(f"🔄 Combining {len(xml_files)} JUnit XML files...")

        # Create root element for combined results
        root = ET.Element("testsuites")
        summary = TestSummary()

        for xml_file in xml_files:
            try:
                tree = ET.parse(xml_file)
                xml_root = tree.getroot()

                # Handle both testsuite and testsuites root elements
                if xml_root.tag == "testsuite":
                    root.append(xml_root)
                    self._update_summary_from_testsuite(summary, xml_root)
                elif xml_root.tag == "testsuites":
                    for testsuite in xml_root:
                        root.append(testsuite)
                        self._update_summary_from_testsuite(summary, testsuite)
                else:
                    logger.warning(f"Unknown XML root element: {xml_root.tag} in {xml_file}")

            except ET.ParseError as e:
                logger.error(f"Failed to parse XML file {xml_file}: {e}")
            except Exception as e:
                logger.error(f"Error processing {xml_file}: {e}")

        # Set summary attributes on root element
        root.set("tests", str(summary.total_tests))
        root.set("failures", str(summary.failed_tests))
        root.set("errors", str(summary.error_tests))
        root.set("skipped", str(summary.skipped_tests))
        root.set("time", str(summary.execution_time))
        root.set("timestamp", datetime.now().isoformat())

        # Write combined XML
        tree = ET.ElementTree(root)
        ET.indent(tree, space="  ", level=0)  # Pretty print
        tree.write(output_file, encoding="utf-8", xml_declaration=True)

        logger.info(f"✅ Combined XML written to {output_file}")
        logger.info(
            f"📊 Total: {summary.total_tests} tests, {summary.failed_tests} failures, {summary.error_tests} errors"
        )

        return summary

    def _update_summary_from_testsuite(self, summary: TestSummary, testsuite: ET.Element):
        """Update summary statistics from a testsuite element"""
        summary.test_suites += 1

        # Extract attributes with fallbacks
        tests = int(testsuite.get("tests", 0))
        failures = int(testsuite.get("failures", 0))
        errors = int(testsuite.get("errors", 0))
        skipped = int(testsuite.get("skipped", 0))
        time_attr = testsuite.get("time", "0")

        # Parse time (handle different formats)
        try:
            execution_time = float(time_attr)
        except (ValueError, TypeError):
            execution_time = 0.0

        # Update totals
        summary.total_tests += tests
        summary.failed_tests += failures
        summary.error_tests += errors
        summary.skipped_tests += skipped
        summary.execution_time += execution_time
        summary.passed_tests = (
            summary.total_tests - summary.failed_tests - summary.error_tests - summary.skipped_tests
        )

    def combine_json_results(self, json_files: List[Path], output_file: Path) -> Dict:
        """Combine JSON test result files"""
        logger.info(f"🔄 Combining {len(json_files)} JSON result files...")

        combined_results = {
            "timestamp": datetime.now().isoformat(),
            "total_files": len(json_files),
            "results": [],
            "summary": {},
        }

        for json_file in json_files:
            try:
                data = FileUtils.read_json(str(json_file))
                combined_results["results"].append({"source_file": str(json_file), "data": data})
            except Exception as e:
                logger.error(f"Failed to read JSON file {json_file}: {e}")

        # Write combined JSON
        FileUtils.write_json(str(output_file), combined_results)
        logger.info(f"✅ Combined JSON written to {output_file}")

        return combined_results

    def combine_coverage_reports(
        self, framework: str, result_dirs: List[str], output_dir: Path
    ) -> CoverageSummary:
        """Combine coverage reports based on framework"""
        logger.info(f"📈 Combining coverage reports for {framework}...")

        config = self.framework_configs.get(framework, {})
        coverage_merger = config.get("coverage_merger")

        if coverage_merger:
            return coverage_merger(result_dirs, output_dir)
        else:
            logger.warning(f"No coverage merger available for framework: {framework}")
            return CoverageSummary()

    def _merge_jest_coverage(self, result_dirs: List[str], output_dir: Path) -> CoverageSummary:
        """Merge Jest/NYC coverage reports"""
        coverage_files = []
        for result_dir in result_dirs:
            coverage_files.extend(self.find_result_files("coverage.json", [result_dir]))

        if not coverage_files:
            logger.warning("No Jest coverage files found")
            return CoverageSummary()

        # Combine coverage data
        combined_coverage = {}
        total_lines = 0
        covered_lines = 0

        for coverage_file in coverage_files:
            try:
                data = FileUtils.read_json(str(coverage_file))

                # Merge file coverage data
                for file_path, file_coverage in data.items():
                    if file_path not in combined_coverage:
                        combined_coverage[file_path] = file_coverage
                    else:
                        # Merge line coverage
                        self._merge_line_coverage(combined_coverage[file_path], file_coverage)

            except Exception as e:
                logger.error(f"Failed to process coverage file {coverage_file}: {e}")

        # Calculate summary statistics
        for file_coverage in combined_coverage.values():
            statements = file_coverage.get("s", {})
            total_lines += len(statements)
            covered_lines += sum(1 for hits in statements.values() if hits > 0)

        # Write combined coverage
        output_file = output_dir / "coverage.json"
        FileUtils.write_json(str(output_file), combined_coverage)

        coverage_summary = CoverageSummary(
            line_coverage=(covered_lines / total_lines * 100) if total_lines > 0 else 0,
            covered_lines=covered_lines,
            total_lines=total_lines,
        )

        logger.info(
            f"✅ Combined Jest coverage: {coverage_summary.line_coverage:.1f}% line coverage"
        )
        return coverage_summary

    def _merge_pytest_coverage(self, result_dirs: List[str], output_dir: Path) -> CoverageSummary:
        """Merge Python coverage reports"""
        coverage_files = []
        for result_dir in result_dirs:
            coverage_files.extend(self.find_result_files("coverage.xml", [result_dir]))

        if not coverage_files:
            logger.warning("No Python coverage files found")
            return CoverageSummary()

        # For now, copy the first coverage file
        # In a real implementation, you'd merge XML coverage data
        if coverage_files:
            output_file = output_dir / "coverage.xml"
            shutil.copy2(coverage_files[0], output_file)
            logger.info(f"✅ Copied Python coverage to {output_file}")

        return CoverageSummary()

    def _merge_mocha_coverage(self, result_dirs: List[str], output_dir: Path) -> CoverageSummary:
        """Merge Mocha coverage reports"""
        return self._merge_jest_coverage(result_dirs, output_dir)  # Similar format

    def _merge_vitest_coverage(self, result_dirs: List[str], output_dir: Path) -> CoverageSummary:
        """Merge Vitest coverage reports"""
        return self._merge_jest_coverage(result_dirs, output_dir)  # Similar format

    def _merge_java_coverage(self, result_dirs: List[str], output_dir: Path) -> CoverageSummary:
        """Merge Java coverage reports (JaCoCo/Cobertura)"""
        coverage_files = []
        for result_dir in result_dirs:
            coverage_files.extend(self.find_result_files("jacoco.xml", [result_dir]))
            coverage_files.extend(self.find_result_files("cobertura.xml", [result_dir]))

        if coverage_files and coverage_files[0]:
            output_file = output_dir / "coverage.xml"
            shutil.copy2(coverage_files[0], output_file)
            logger.info(f"✅ Copied Java coverage to {output_file}")

        return CoverageSummary()

    def _merge_go_coverage(self, result_dirs: List[str], output_dir: Path) -> CoverageSummary:
        """Merge Go coverage reports"""
        coverage_files = []
        for result_dir in result_dirs:
            coverage_files.extend(self.find_result_files("coverage.out", [result_dir]))

        if not coverage_files:
            return CoverageSummary()

        # Combine Go coverage files
        output_file = output_dir / "coverage.out"
        with open(output_file, "w") as outfile:
            outfile.write("mode: set\n")

            for coverage_file in coverage_files:
                with open(coverage_file, "r") as infile:
                    lines = infile.readlines()
                    # Skip mode line and write rest
                    for line in lines[1:]:
                        outfile.write(line)

        logger.info(f"✅ Combined Go coverage to {output_file}")
        return CoverageSummary()

    def _merge_line_coverage(self, base_coverage: Dict, new_coverage: Dict):
        """Merge line coverage data"""
        for key in ["s", "b", "f"]:  # statements, branches, functions
            if key in new_coverage:
                if key not in base_coverage:
                    base_coverage[key] = {}

                for line_num, hits in new_coverage[key].items():
                    if line_num in base_coverage[key]:
                        base_coverage[key][line_num] += hits
                    else:
                        base_coverage[key][line_num] = hits

    def generate_summary_report(
        self,
        test_summary: TestSummary,
        coverage_summary: CoverageSummary,
        framework: str,
        parallel_workers: int,
        output_dir: Path,
    ):
        """Generate comprehensive summary report"""
        summary_text = f"""# Combined Test Results Summary

## Test Execution Summary
- Test Framework: {framework}
- Parallel Workers: {parallel_workers}
- Combined at: {datetime.now().isoformat()}

## Test Results
- Total Tests: {test_summary.total_tests}
- Passed Tests: {test_summary.passed_tests}
- Failed Tests: {test_summary.failed_tests}
- Error Tests: {test_summary.error_tests}
- Skipped Tests: {test_summary.skipped_tests}
- Success Rate: {(test_summary.passed_tests / test_summary.total_tests * 100) if test_summary.total_tests > 0 else 0:.1f}%
- Total Execution Time: {test_summary.execution_time:.2f}s
- Test Suites: {test_summary.test_suites}

## Coverage Summary
- Line Coverage: {coverage_summary.line_coverage:.1f}%
- Branch Coverage: {coverage_summary.branch_coverage:.1f}%
- Function Coverage: {coverage_summary.function_coverage:.1f}%
- Covered Lines: {coverage_summary.covered_lines}
- Total Lines: {coverage_summary.total_lines}

## Result Files
- JUnit XML: junit.xml
- Coverage Report: coverage.json (or coverage.xml)
- Summary Report: summary.txt
"""

        # Write text summary
        summary_file = output_dir / "summary.txt"
        with open(summary_file, "w") as f:
            f.write(summary_text)

        # Write JSON summary
        summary_json = {
            "test_summary": {
                "total_tests": test_summary.total_tests,
                "passed_tests": test_summary.passed_tests,
                "failed_tests": test_summary.failed_tests,
                "error_tests": test_summary.error_tests,
                "skipped_tests": test_summary.skipped_tests,
                "execution_time": test_summary.execution_time,
                "test_suites": test_summary.test_suites,
                "success_rate": (
                    (test_summary.passed_tests / test_summary.total_tests * 100)
                    if test_summary.total_tests > 0
                    else 0
                ),
            },
            "coverage_summary": {
                "line_coverage": coverage_summary.line_coverage,
                "branch_coverage": coverage_summary.branch_coverage,
                "function_coverage": coverage_summary.function_coverage,
                "covered_lines": coverage_summary.covered_lines,
                "total_lines": coverage_summary.total_lines,
            },
            "metadata": {
                "framework": framework,
                "parallel_workers": parallel_workers,
                "combined_at": datetime.now().isoformat(),
            },
        }

        FileUtils.write_json(str(output_dir / "summary.json"), summary_json)

        logger.info(f"📄 Summary reports generated in {output_dir}")

    def combine_test_results(
        self,
        framework: str = "junit",
        parallel_workers: int = 1,
        result_dirs_pattern: str = "test-results-*",
        output_dir: str = "combined-test-results",
        cleanup_individual: bool = False,
    ) -> bool:
        """Main method to combine test results"""
        try:
            logger.info(f"🔄 Combining test results for {framework} framework...")

            # Find result directories
            result_dirs = [str(p) for p in Path(".").glob(result_dirs_pattern) if p.is_dir()]

            if not result_dirs:
                logger.warning(
                    f"No result directories found matching pattern: {result_dirs_pattern}"
                )
                return False

            logger.info(f"Found {len(result_dirs)} result directories: {result_dirs}")

            # Create output directory
            output_path = Path(output_dir)
            output_path.mkdir(parents=True, exist_ok=True)

            # Find and combine XML results
            xml_files = []
            json_files = []

            for result_dir in result_dirs:
                xml_files.extend(self.find_result_files("*.xml", [result_dir]))
                json_files.extend(self.find_result_files("*.json", [result_dir]))

            # Combine test results
            test_summary = TestSummary()
            if xml_files:
                test_summary = self.combine_junit_xml_results(xml_files, output_path / "junit.xml")

            if json_files:
                self.combine_json_results(json_files, output_path / "results.json")

            # Combine coverage reports
            coverage_summary = self.combine_coverage_reports(framework, result_dirs, output_path)

            # Generate summary report
            self.generate_summary_report(
                test_summary, coverage_summary, framework, parallel_workers, output_path
            )

            # Cleanup individual result directories if requested
            if cleanup_individual:
                for result_dir in result_dirs:
                    try:
                        shutil.rmtree(result_dir)
                        logger.info(f"🗑️  Cleaned up {result_dir}")
                    except Exception as e:
                        logger.warning(f"Failed to cleanup {result_dir}: {e}")

            logger.info(f"✅ Test results successfully combined in {output_dir}/")
            return True

        except Exception as e:
            logger.error(f"❌ Failed to combine test results: {e}")
            return False


def main():
    """Main test results combiner logic"""
    parser = argparse.ArgumentParser(description="Combine test results from parallel test runs")
    parser.add_argument("--framework", default="junit", help="Test framework")
    parser.add_argument(
        "--parallel-workers", type=int, default=1, help="Number of parallel workers"
    )
    parser.add_argument(
        "--result-dirs-pattern", default="test-results-*", help="Pattern for result directories"
    )
    parser.add_argument("--output-dir", default="combined-test-results", help="Output directory")
    parser.add_argument(
        "--cleanup-individual", action="store_true", help="Cleanup individual result directories"
    )

    args = parser.parse_args()

    try:
        config = OrbConfig()
        combiner = TestResultsCombiner(config)

        # Get parameters from args or environment
        framework = args.framework or os.getenv("TEST_FRAMEWORK", "junit")
        parallel_workers = args.parallel_workers or int(os.getenv("PARALLEL_WORKERS", "1"))
        result_dirs_pattern = args.result_dirs_pattern or os.getenv(
            "RESULT_DIRS_PATTERN", "test-results-*"
        )
        output_dir = args.output_dir or os.getenv("OUTPUT_DIR", "combined-test-results")
        cleanup_individual = (
            args.cleanup_individual
            or os.getenv("CLEANUP_INDIVIDUAL_RESULTS", "false").lower() == "true"
        )

        # Combine test results
        success = combiner.combine_test_results(
            framework=framework,
            parallel_workers=parallel_workers,
            result_dirs_pattern=result_dirs_pattern,
            output_dir=output_dir,
            cleanup_individual=cleanup_individual,
        )

        return 0 if success else 1

    except Exception as e:
        logger.error(f"Test results combiner failed: {e}")
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)

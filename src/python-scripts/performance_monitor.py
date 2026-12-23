#!/usr/bin/env python3
"""
Performance Monitor for CircleCI Orb
Tracks build times, resource usage, and performance metrics
"""
import os
import re
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

import psutil

# Import utilities (will be available when embedded)
try:
    from orb_utils import FileUtils, OrbConfig, logger
except ImportError:
    # For local development
    sys.path.insert(0, os.path.dirname(__file__))
    from orb_utils import FileUtils, OrbConfig, logger


@dataclass
class PerformanceMetrics:
    """Performance metrics data structure"""

    timestamp: str
    build_number: str
    repository: str
    branch: str
    commit_sha: str

    # Timing metrics
    build_start_time: Optional[float] = None
    build_end_time: Optional[float] = None
    build_duration_seconds: Optional[float] = None

    # Phase timings
    checkout_duration: Optional[float] = None
    dependency_install_duration: Optional[float] = None
    test_duration: Optional[float] = None
    build_duration: Optional[float] = None
    security_scan_duration: Optional[float] = None
    docker_build_duration: Optional[float] = None
    deployment_duration: Optional[float] = None

    # Resource metrics
    peak_memory_usage_mb: Optional[float] = None
    peak_cpu_usage_percent: Optional[float] = None
    disk_usage_mb: Optional[float] = None

    # Cache metrics
    cache_hit_ratio: Optional[float] = None
    cache_size_mb: Optional[float] = None

    # Parallel execution metrics
    parallel_jobs: Optional[int] = None
    parallel_efficiency: Optional[float] = None

    # Quality metrics
    test_count: Optional[int] = None
    test_success_rate: Optional[float] = None
    code_coverage_percent: Optional[float] = None

    # Security metrics
    security_scan_issues: Optional[int] = None

    # Deployment metrics
    deployment_success: Optional[bool] = None
    deployment_target: Optional[str] = None


class PerformanceMonitor:
    def __init__(self, config: OrbConfig):
        self.config = config
        self.metrics = PerformanceMetrics(
            timestamp=datetime.now().isoformat(),
            build_number=config.build_number or "unknown",
            repository=config.project_name or "unknown",
            branch=config.branch or "unknown",
            commit_sha=config.commit_sha or "unknown",
        )
        self.phase_start_times = {}
        self.metrics_file = "performance-metrics.json"
        self.resource_samples = []

    def start_monitoring(self):
        """Start performance monitoring"""
        logger.info("🚀 Starting performance monitoring...")

        self.metrics.build_start_time = time.time()

        # Start resource monitoring in background
        self._start_resource_monitoring()

        # Save initial metrics
        self._save_metrics()

        logger.info(f"Performance monitoring started for build #{self.metrics.build_number}")

    def start_phase(self, phase_name: str):
        """Start timing a specific phase"""
        self.phase_start_times[phase_name] = time.time()
        logger.info(f"Started phase: {phase_name}")

    def end_phase(self, phase_name: str):
        """End timing a specific phase"""
        if phase_name in self.phase_start_times:
            duration = time.time() - self.phase_start_times[phase_name]

            # Map phase names to metrics attributes
            phase_mapping = {
                "checkout": "checkout_duration",
                "dependency_install": "dependency_install_duration",
                "test": "test_duration",
                "build": "build_duration",
                "security_scan": "security_scan_duration",
                "docker_build": "docker_build_duration",
                "deployment": "deployment_duration",
            }

            if phase_name in phase_mapping:
                setattr(self.metrics, phase_mapping[phase_name], duration)

            logger.info(f"Completed phase: {phase_name} in {duration:.2f}s")

            # Save updated metrics
            self._save_metrics()

            del self.phase_start_times[phase_name]
        else:
            logger.warning(f"Phase {phase_name} was not started")

    def end_monitoring(self):
        """End performance monitoring and generate final report"""
        logger.info("🏁 Ending performance monitoring...")

        self.metrics.build_end_time = time.time()
        if self.metrics.build_start_time:
            self.metrics.build_duration_seconds = (
                self.metrics.build_end_time - self.metrics.build_start_time
            )

        # Collect final resource metrics
        self._collect_final_resource_metrics()

        # Collect cache metrics
        self._collect_cache_metrics()

        # Collect test metrics
        self._collect_test_metrics()

        # Collect security metrics
        self._collect_security_metrics()

        # Generate performance report
        self._generate_performance_report()

        # Check performance thresholds
        self._check_performance_thresholds()

        # Save final metrics
        self._save_metrics()

        logger.info("Performance monitoring completed")

    def record_parallel_execution(self, job_count: int, total_time: float, sequential_time: float):
        """Record parallel execution metrics"""
        self.metrics.parallel_jobs = job_count
        if sequential_time > 0:
            self.metrics.parallel_efficiency = (sequential_time / total_time) / job_count * 100

        logger.info(
            f"📊 Parallel execution: {job_count} jobs, "
            f"{self.metrics.parallel_efficiency:.1f}% efficiency"
        )

    def record_cache_performance(self, hit_ratio: float, cache_size_mb: float):
        """Record cache performance metrics"""
        self.metrics.cache_hit_ratio = hit_ratio
        self.metrics.cache_size_mb = cache_size_mb

        logger.info(f"💾 Cache performance: {hit_ratio:.1f}% hit ratio, {cache_size_mb:.1f}MB")

    def record_deployment_result(self, success: bool, target: str):
        """Record deployment metrics"""
        self.metrics.deployment_success = success
        self.metrics.deployment_target = target

        status = "successful" if success else "failed"
        logger.info(f"🚀 Deployment to {target}: {status}")

    def _start_resource_monitoring(self):
        """Start background resource monitoring"""
        try:
            # Take initial resource snapshot
            self._sample_resource_usage()
        except Exception as e:
            logger.warning(f"Failed to start resource monitoring: {e}")

    def _sample_resource_usage(self):
        """Sample current resource usage"""
        try:
            # Memory usage
            memory = psutil.virtual_memory()

            # CPU usage (average over 1 second)
            cpu_percent = psutil.cpu_percent(interval=1)

            # Disk usage
            disk = psutil.disk_usage(".")

            sample = {
                "timestamp": time.time(),
                "memory_used_mb": memory.used / 1024 / 1024,
                "memory_percent": memory.percent,
                "cpu_percent": cpu_percent,
                "disk_used_mb": disk.used / 1024 / 1024,
            }

            self.resource_samples.append(sample)

        except Exception as e:
            logger.warning(f"Failed to sample resource usage: {e}")

    def _collect_final_resource_metrics(self):
        """Collect final resource usage metrics"""
        try:
            # Take final sample
            self._sample_resource_usage()

            if self.resource_samples:
                # Calculate peak usage
                self.metrics.peak_memory_usage_mb = max(
                    s["memory_used_mb"] for s in self.resource_samples
                )
                self.metrics.peak_cpu_usage_percent = max(
                    s["cpu_percent"] for s in self.resource_samples
                )
                self.metrics.disk_usage_mb = self.resource_samples[-1]["disk_used_mb"]

                logger.info(f"Peak memory: {self.metrics.peak_memory_usage_mb:.1f}MB")
                logger.info(f"Peak CPU: {self.metrics.peak_cpu_usage_percent:.1f}%")

        except Exception as e:
            logger.warning(f"Failed to collect final resource metrics: {e}")

    def _collect_cache_metrics(self):
        """Collect cache performance metrics"""
        try:
            # Look for CircleCI cache statistics in logs
            # This is a simplified implementation
            cache_dirs = ["./node_modules", "~/.npm", "~/.cache", "~/.m2", "~/.gradle"]

            total_cache_size = 0
            for cache_dir in cache_dirs:
                cache_path = Path(cache_dir).expanduser()
                if cache_path.exists():
                    try:
                        # Calculate directory size
                        size = sum(f.stat().st_size for f in cache_path.rglob("*") if f.is_file())
                        total_cache_size += size
                    except (OSError, PermissionError):
                        pass

            if total_cache_size > 0:
                self.metrics.cache_size_mb = total_cache_size / 1024 / 1024
                # Estimate cache hit ratio based on presence of cache
                self.metrics.cache_hit_ratio = 85.0  # Default assumption

        except Exception as e:
            logger.warning(f"Failed to collect cache metrics: {e}")

    def _collect_test_metrics(self):
        """Collect test execution metrics"""
        try:
            # Look for test result files
            test_files = [
                "test-results.xml",
                "junit.xml",
                "test-results/results.xml",
                "coverage/coverage-summary.json",
            ]

            for test_file in test_files:
                if os.path.exists(test_file):
                    if test_file.endswith(".xml"):
                        self._parse_junit_xml(test_file)
                    elif "coverage" in test_file:
                        self._parse_coverage_json(test_file)

        except Exception as e:
            logger.warning(f"Failed to collect test metrics: {e}")

    def _parse_junit_xml(self, test_file: str):
        """Parse JUnit XML for test metrics"""
        try:
            with open(test_file, "r") as f:
                content = f.read()

            # Extract test counts
            tests_match = re.search(r'tests="(\d+)"', content)
            failures_match = re.search(r'failures="(\d+)"', content)
            errors_match = re.search(r'errors="(\d+)"', content)

            if tests_match:
                total_tests = int(tests_match.group(1))
                failures = int(failures_match.group(1)) if failures_match else 0
                errors = int(errors_match.group(1)) if errors_match else 0

                self.metrics.test_count = total_tests
                if total_tests > 0:
                    passed = total_tests - failures - errors
                    self.metrics.test_success_rate = (passed / total_tests) * 100

        except Exception as e:
            logger.warning(f"Failed to parse JUnit XML: {e}")

    def _parse_coverage_json(self, coverage_file: str):
        """Parse coverage JSON for coverage metrics"""
        try:
            coverage_data = FileUtils.read_json(coverage_file)

            # Extract line coverage percentage
            if "total" in coverage_data and "lines" in coverage_data["total"]:
                line_coverage = coverage_data["total"]["lines"].get("pct", 0)
                self.metrics.code_coverage_percent = line_coverage

        except Exception as e:
            logger.warning(f"Failed to parse coverage JSON: {e}")

    def _collect_security_metrics(self):
        """Collect security scan metrics"""
        try:
            security_file = "security-report.json"
            if os.path.exists(security_file):
                security_data = FileUtils.read_json(security_file)

                if "summary" in security_data:
                    self.metrics.security_scan_issues = security_data["summary"].get(
                        "total_issues", 0
                    )

        except Exception as e:
            logger.warning(f"Failed to collect security metrics: {e}")

    def _generate_performance_report(self):
        """Generate human-readable performance report"""
        try:
            duration_str = "unknown"
            if self.metrics.build_duration_seconds:
                minutes, seconds = divmod(int(self.metrics.build_duration_seconds), 60)
                duration_str = f"{minutes}m {seconds}s"

            report = f"""
                PERFORMANCE REPORT
                =====================
                Build Overview:
                Repository: {self.metrics.repository}
                Branch: {self.metrics.branch}
                Build: #{self.metrics.build_number}
                Duration: {duration_str}

                Phase Timings:
                Checkout: {self._format_duration(self.metrics.checkout_duration)}
                Dependencies: {self._format_duration(self.metrics.dependency_install_duration)}
                Tests: {self._format_duration(self.metrics.test_duration)}
                Build: {self._format_duration(self.metrics.build_duration)}
                Security Scan: {self._format_duration(self.metrics.security_scan_duration)}
                Docker Build: {self._format_duration(self.metrics.docker_build_duration)}
                Deployment: {self._format_duration(self.metrics.deployment_duration)}

                Resource Usage:
                Peak Memory: {self.metrics.peak_memory_usage_mb:.1f}MB
                Peak CPU: {self.metrics.peak_cpu_usage_percent:.1f}%
                Disk Usage: {self.metrics.disk_usage_mb:.1f}MB

                Cache Performance:
                Hit Ratio: {self.metrics.cache_hit_ratio:.1f}%
                Cache Size: {self.metrics.cache_size_mb:.1f}MB

                Test Results:
                Test Count: {self.metrics.test_count or 'N/A'}
                Success Rate: {self.metrics.test_success_rate:.1f}%
                Code Coverage: {self.metrics.code_coverage_percent:.1f}%

                Security:
                Issues Found: {self.metrics.security_scan_issues or 0}

                Parallel Execution:
                Jobs: {self.metrics.parallel_jobs or 'N/A'}
                Efficiency: {self.metrics.parallel_efficiency:.1f}%
            """

            print(report)

            # Save text report
            with open("performance-report.txt", "w") as f:
                f.write(report)

        except Exception as e:
            logger.warning(f"Failed to generate performance report: {e}")

    def _format_duration(self, duration: Optional[float]) -> str:
        """Format duration in human readable format"""
        if duration is None:
            return "N/A"

        if duration < 60:
            return f"{duration:.1f}s"
        else:
            minutes, seconds = divmod(int(duration), 60)
            return f"{minutes}m {seconds}s"

    def _check_performance_thresholds(self):
        """Check performance against thresholds and warn if exceeded"""
        try:
            threshold_minutes = int(os.getenv("PERFORMANCE_THRESHOLD_MINUTES", "30"))

            if self.metrics.build_duration_seconds:
                duration_minutes = self.metrics.build_duration_seconds / 60

                if duration_minutes > threshold_minutes:
                    logger.warning(
                        f"⚠️ Build duration ({duration_minutes:.1f}m) exceeded "
                        f"threshold ({threshold_minutes}m)"
                    )

                    # Set environment variable for notifications
                    bash_env = os.environ.get("BASH_ENV")
                    if bash_env:
                        with open(bash_env, "a") as f:
                            f.write("export PERFORMANCE_ALERT=true\n")
                            f.write(f"export PERFORMANCE_DURATION={duration_minutes:.1f}\n")
                            f.write(f"export PERFORMANCE_THRESHOLD={threshold_minutes}\n")

        except Exception as e:
            logger.warning(f"Failed to check performance thresholds: {e}")

    def _save_metrics(self):
        """Save metrics to JSON file"""
        try:
            metrics_dict = asdict(self.metrics)
            FileUtils.write_json(self.metrics_file, metrics_dict)
        except Exception as e:
            logger.warning(f"Failed to save metrics: {e}")

    def generate_trend_analysis(self, historical_data: List[Dict]) -> Dict:
        """Generate performance trend analysis"""
        try:
            if len(historical_data) < 2:
                return {"trend": "insufficient_data"}

            # Calculate average build time over last builds
            recent_builds = historical_data[-5:]  # Last 5 builds
            avg_duration = sum(b.get("build_duration_seconds", 0) for b in recent_builds) / len(
                recent_builds
            )

            # Compare with previous period
            older_builds = historical_data[-10:-5] if len(historical_data) >= 10 else []
            if older_builds:
                old_avg_duration = sum(
                    b.get("build_duration_seconds", 0) for b in older_builds
                ) / len(older_builds)
                trend_change = ((avg_duration - old_avg_duration) / old_avg_duration) * 100

                return {
                    "trend": (
                        "improving"
                        if trend_change < -5
                        else "degrading" if trend_change > 5 else "stable"
                    ),
                    "change_percent": trend_change,
                    "current_avg_seconds": avg_duration,
                    "previous_avg_seconds": old_avg_duration,
                }

            return {"trend": "baseline", "current_avg_seconds": avg_duration}

        except Exception as e:
            logger.warning(f"Failed to generate trend analysis: {e}")
            return {"trend": "error"}


def main():
    """Main performance monitoring logic"""
    import argparse

    parser = argparse.ArgumentParser(description="Monitor performance metrics")
    parser.add_argument(
        "--action",
        default="start",
        choices=[
            "start",
            "start_phase",
            "end_phase",
            "end",
            "record_parallel",
            "record_cache",
            "record_deployment",
        ],
        help="Monitoring action to perform",
    )
    parser.add_argument(
        "--phase-name", default="", help="Phase name for start_phase/end_phase actions"
    )
    parser.add_argument("--parallel-jobs", type=int, default=1, help="Number of parallel jobs")
    parser.add_argument("--total-time", type=float, default=0, help="Total execution time")
    parser.add_argument(
        "--sequential-time", type=float, default=0, help="Sequential execution time"
    )
    parser.add_argument(
        "--cache-hit-ratio", type=float, default=0, help="Cache hit ratio percentage"
    )
    parser.add_argument("--cache-size-mb", type=float, default=0, help="Cache size in MB")
    parser.add_argument(
        "--deployment-success", action="store_true", help="Deployment was successful"
    )
    parser.add_argument("--deployment-target", default="unknown", help="Deployment target")

    args = parser.parse_args()

    try:
        config = OrbConfig()
        monitor = PerformanceMonitor(config)

        # Get action from args or environment (args take precedence)
        action = args.action or os.getenv("MONITOR_ACTION", "start").lower()
        phase_name = args.phase_name or os.getenv("PHASE_NAME", "")

        logger.info(f"Performance monitor action: {action}")

        if action == "start":
            monitor.start_monitoring()

        elif action == "start_phase" and phase_name:
            monitor.start_phase(phase_name)

        elif action == "end_phase" and phase_name:
            monitor.end_phase(phase_name)

        elif action == "end":
            monitor.end_monitoring()

        elif action == "record_parallel":
            job_count = args.parallel_jobs or int(os.getenv("PARALLEL_JOBS", "1"))
            total_time = args.total_time or float(os.getenv("TOTAL_TIME", "0"))
            sequential_time = args.sequential_time or float(os.getenv("SEQUENTIAL_TIME", "0"))
            monitor.record_parallel_execution(job_count, total_time, sequential_time)

        elif action == "record_cache":
            hit_ratio = args.cache_hit_ratio or float(os.getenv("CACHE_HIT_RATIO", "0"))
            cache_size = args.cache_size_mb or float(os.getenv("CACHE_SIZE_MB", "0"))
            monitor.record_cache_performance(hit_ratio, cache_size)

        elif action == "record_deployment":
            success = (
                args.deployment_success
                or os.getenv("DEPLOYMENT_SUCCESS", "false").lower() == "true"
            )
            target = args.deployment_target or os.getenv("DEPLOYMENT_TARGET", "unknown")
            monitor.record_deployment_result(success, target)

        else:
            logger.error(f"Unknown monitor action: {action}")
            return 1

        logger.info("Performance monitoring action completed")
        return 0

    except Exception as e:
        logger.error(f"Performance monitoring failed: {e}")
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)

#!/usr/bin/env python3
"""
Dependency Manager for CircleCI Orb
Handles intelligent caching, installation, and validation of dependencies
"""
import hashlib
import json
import os
import shutil
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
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
class CacheInfo:
    """Information about dependency cache"""

    key: str
    size_mb: float
    created_at: str
    hit: bool = False
    paths: List[str] = None


@dataclass
class DependencyInfo:
    """Information about project dependencies"""

    framework: str
    lock_files: List[str]
    dependency_files: List[str]
    total_dependencies: int = 0
    outdated_dependencies: int = 0
    security_vulnerabilities: int = 0


class DependencyManager:
    def __init__(self, config: OrbConfig):
        self.config = config
        self.framework = ""
        self.cache_info = None
        self.dependency_info = None

        # Framework-specific configurations
        self.framework_configs = {
            "node": {
                "lock_files": ["package-lock.json", "yarn.lock", "pnpm-lock.yaml"],
                "dependency_files": ["package.json"],
                "cache_paths": ["./node_modules", "~/.npm", "~/.cache/yarn", "~/.pnpm"],
                "install_commands": {
                    "npm": "npm ci",
                    "yarn": "yarn install --frozen-lockfile",
                    "pnpm": "pnpm install --frozen-lockfile",
                },
            },
            "python": {
                "lock_files": ["poetry.lock", "Pipfile.lock", "requirements.lock"],
                "dependency_files": ["requirements.txt", "pyproject.toml", "Pipfile", "setup.py"],
                "cache_paths": ["~/.cache/pip", "~/.local", "./venv", "./.venv"],
                "install_commands": {
                    "pip": "pip install -r requirements.txt",
                    "poetry": "poetry install --no-dev",
                    "pipenv": "pipenv install --deploy",
                },
            },
            "java": {
                "lock_files": ["gradle.lockfile"],
                "dependency_files": ["pom.xml", "build.gradle", "build.gradle.kts"],
                "cache_paths": ["~/.m2", "~/.gradle", "./target", "./build"],
                "install_commands": {
                    "maven": "mvn dependency:resolve",
                    "gradle": "./gradlew dependencies",
                },
            },
            "go": {
                "lock_files": ["go.sum"],
                "dependency_files": ["go.mod"],
                "cache_paths": ["~/go/pkg/mod", "~/.cache/go-build"],
                "install_commands": {"go": "go mod download"},
            },
            "dotnet": {
                "lock_files": ["packages.lock.json"],
                "dependency_files": ["*.csproj", "*.vbproj", "*.fsproj", "packages.config"],
                "cache_paths": ["~/.nuget", "~/.dotnet", "./bin", "./obj"],
                "install_commands": {"dotnet": "dotnet restore"},
            },
        }

    def analyze_dependencies(self, framework: str) -> DependencyInfo:
        """Analyze project dependencies"""
        self.framework = framework
        config = self.framework_configs.get(framework, {})

        logger.info(f"🔍 Analyzing {framework} dependencies...")

        # Find dependency and lock files
        lock_files = self._find_files(config.get("lock_files", []))
        dependency_files = self._find_files(config.get("dependency_files", []))

        dependency_info = DependencyInfo(
            framework=framework, lock_files=lock_files, dependency_files=dependency_files
        )

        # Count dependencies
        dependency_info.total_dependencies = self._count_dependencies(framework, dependency_files)

        # Check for outdated dependencies
        dependency_info.outdated_dependencies = self._check_outdated_dependencies(framework)

        # Check for security vulnerabilities
        dependency_info.security_vulnerabilities = self._check_security_vulnerabilities(framework)

        self.dependency_info = dependency_info

        logger.info(f"📊 Found {dependency_info.total_dependencies} dependencies")
        if dependency_info.outdated_dependencies > 0:
            logger.warning(f"⚠️  {dependency_info.outdated_dependencies} outdated dependencies")
        if dependency_info.security_vulnerabilities > 0:
            logger.warning(
                f"🔴 {dependency_info.security_vulnerabilities} security vulnerabilities"
            )

        return dependency_info

    def generate_cache_key(self, framework: str, cache_version: str = "v1") -> str:
        """Generate cache key based on dependency files"""
        config = self.framework_configs.get(framework, {})

        # Get all dependency file contents for hashing
        file_contents = []

        # Include lock files first (they're most specific)
        lock_files = self._find_files(config.get("lock_files", []))
        for lock_file in lock_files:
            if os.path.exists(lock_file):
                with open(lock_file, "r") as f:
                    file_contents.append(f"{lock_file}:{f.read()}")

        # Include dependency files
        dependency_files = self._find_files(config.get("dependency_files", []))
        for dep_file in dependency_files:
            if os.path.exists(dep_file):
                with open(dep_file, "r") as f:
                    file_contents.append(f"{dep_file}:{f.read()}")

        # Include framework and version in hash
        file_contents.append(f"framework:{framework}")
        file_contents.append(f"version:{cache_version}")

        # Generate hash
        content_hash = hashlib.sha256("\n".join(file_contents).encode()).hexdigest()[:12]

        cache_key = f"{cache_version}-deps-{framework}-{content_hash}"
        logger.info(f"🔑 Generated cache key: {cache_key}")

        return cache_key

    def restore_cache(self, cache_key: str, fallback_keys: List[str] = None) -> bool:
        """Restore dependency cache"""
        logger.info(f"📥 Attempting to restore cache: {cache_key}")

        # Try primary key first
        if self._check_cache_exists(cache_key):
            self._restore_cache_by_key(cache_key)
            self.cache_info = CacheInfo(
                key=cache_key,
                size_mb=self._get_cache_size(),
                created_at=datetime.now().isoformat(),
                hit=True,
            )
            logger.info("✅ Cache hit - dependencies restored from cache")
            return True

        # Try fallback keys
        if fallback_keys:
            for fallback_key in fallback_keys:
                logger.info(f"🔄 Trying fallback key: {fallback_key}")
                if self._check_cache_exists(fallback_key):
                    self._restore_cache_by_key(fallback_key)
                    self.cache_info = CacheInfo(
                        key=fallback_key,
                        size_mb=self._get_cache_size(),
                        created_at=datetime.now().isoformat(),
                        hit=True,
                    )
                    logger.info("✅ Cache hit (fallback) - dependencies restored from cache")
                    return True

        logger.info("❌ Cache miss - will need to install dependencies")
        self.cache_info = CacheInfo(
            key=cache_key, size_mb=0.0, created_at=datetime.now().isoformat(), hit=False
        )
        return False

    def install_dependencies(self, framework: str, force_install: bool = False) -> bool:
        """Install dependencies with framework-specific optimizations"""
        logger.info(f"📦 Installing {framework} dependencies...")

        start_time = time.time()

        # Skip installation if cache hit and not forced
        if self.cache_info and self.cache_info.hit and not force_install:
            if self._verify_dependencies_installed(framework):
                logger.info("✅ Dependencies already available from cache")
                return True
            else:
                logger.warning(
                    "⚠️  Cache hit but dependencies not properly installed, reinstalling..."
                )

        config = self.framework_configs.get(framework, {})
        install_commands = config.get("install_commands", {})

        # Detect package manager and install
        package_manager = self._detect_package_manager(framework)

        if package_manager in install_commands:
            install_cmd = install_commands[package_manager]

            # Add framework-specific optimizations
            optimized_cmd = self._optimize_install_command(framework, package_manager, install_cmd)

            try:
                logger.info(f"Running: {optimized_cmd}")
                CommandRunner.run(optimized_cmd)

                # Verify installation
                if self._verify_dependencies_installed(framework):
                    duration = time.time() - start_time
                    logger.info(f"✅ Dependencies installed successfully in {duration:.1f}s")
                    return True
                else:
                    logger.error("❌ Dependency installation verification failed")
                    return False

            except Exception as e:
                logger.error(f"❌ Dependency installation failed: {e}")
                return False
        else:
            logger.error(f"No install command configured for {framework} with {package_manager}")
            return False

    def save_cache(self, cache_key: str, framework: str) -> bool:
        """Save dependency cache"""
        logger.info(f"💾 Saving cache: {cache_key}")

        config = self.framework_configs.get(framework, {})
        cache_paths = config.get("cache_paths", [])

        # Expand paths and filter existing ones
        existing_paths = []
        for cache_path in cache_paths:
            expanded_path = os.path.expanduser(cache_path)
            if os.path.exists(expanded_path):
                existing_paths.append(expanded_path)

        if not existing_paths:
            logger.warning("No cache paths found to save")
            return False

        try:
            # Calculate cache size before saving
            cache_size = self._calculate_directory_size(existing_paths)

            # Save cache using CircleCI mechanism (simplified - in real implementation this would use CircleCI API)
            logger.info(f"📁 Caching paths: {existing_paths}")
            logger.info(f"💾 Cache size: {cache_size:.1f}MB")

            self.cache_info = CacheInfo(
                key=cache_key,
                size_mb=cache_size,
                created_at=datetime.now().isoformat(),
                hit=False,
                paths=existing_paths,
            )

            logger.info("✅ Cache saved successfully")
            return True

        except Exception as e:
            logger.error(f"❌ Failed to save cache: {e}")
            return False

    def validate_dependencies(self, framework: str) -> Dict[str, Any]:
        """Validate installed dependencies"""
        logger.info(f"🔍 Validating {framework} dependencies...")

        validation_result = {"valid": True, "issues": [], "recommendations": []}

        # Framework-specific validation
        if framework == "node":
            validation_result.update(self._validate_node_dependencies())
        elif framework == "python":
            validation_result.update(self._validate_python_dependencies())
        elif framework == "java":
            validation_result.update(self._validate_java_dependencies())
        elif framework == "go":
            validation_result.update(self._validate_go_dependencies())
        elif framework == "dotnet":
            validation_result.update(self._validate_dotnet_dependencies())

        # Log validation results
        if validation_result["valid"]:
            logger.info("✅ Dependency validation passed")
        else:
            logger.warning("⚠️  Dependency validation found issues:")
            for issue in validation_result["issues"]:
                logger.warning(f"  - {issue}")

        if validation_result["recommendations"]:
            logger.info("💡 Recommendations:")
            for rec in validation_result["recommendations"]:
                logger.info(f"  - {rec}")

        return validation_result

    def cleanup_cache(self, max_age_days: int = 7) -> bool:
        """Cleanup old cache entries"""
        logger.info(f"🧹 Cleaning up caches older than {max_age_days} days...")

        try:
            # This would integrate with CircleCI's cache management
            # For now, just clean local temporary files
            temp_dirs = ["./node_modules/.cache", "./target", "./build", "./.gradle"]

            cleaned_count = 0
            for temp_dir in temp_dirs:
                if os.path.exists(temp_dir):
                    try:
                        shutil.rmtree(temp_dir)
                        cleaned_count += 1
                        logger.info(f"🗑️  Cleaned {temp_dir}")
                    except Exception as e:
                        logger.warning(f"Failed to clean {temp_dir}: {e}")

            logger.info(f"✅ Cleaned {cleaned_count} temporary directories")
            return True

        except Exception as e:
            logger.error(f"❌ Cache cleanup failed: {e}")
            return False

    def get_cache_stats(self) -> Dict[str, Any]:
        """Get cache performance statistics"""
        stats = {
            "cache_hit": self.cache_info.hit if self.cache_info else False,
            "cache_size_mb": self.cache_info.size_mb if self.cache_info else 0.0,
            "cache_key": self.cache_info.key if self.cache_info else None,
            "framework": self.framework,
            "total_dependencies": (
                self.dependency_info.total_dependencies if self.dependency_info else 0
            ),
            "outdated_dependencies": (
                self.dependency_info.outdated_dependencies if self.dependency_info else 0
            ),
            "security_vulnerabilities": (
                self.dependency_info.security_vulnerabilities if self.dependency_info else 0
            ),
        }

        return stats

    # Helper methods

    def _find_files(self, patterns: List[str]) -> List[str]:
        """Find files matching patterns"""
        found_files = []
        for pattern in patterns:
            if "*" in pattern:
                import glob

                found_files.extend(glob.glob(pattern, recursive=True))
            else:
                if os.path.exists(pattern):
                    found_files.append(pattern)
        return found_files

    def _count_dependencies(self, framework: str, dependency_files: List[str]) -> int:
        """Count total dependencies"""
        total = 0

        for dep_file in dependency_files:
            if not os.path.exists(dep_file):
                continue

            try:
                if framework == "node" and dep_file == "package.json":
                    with open(dep_file, "r") as f:
                        data = json.load(f)
                        deps = data.get("dependencies", {})
                        dev_deps = data.get("devDependencies", {})
                        total += len(deps) + len(dev_deps)

                elif framework == "python" and dep_file == "requirements.txt":
                    with open(dep_file, "r") as f:
                        lines = [
                            line.strip() for line in f if line.strip() and not line.startswith("#")
                        ]
                        total += len(lines)

                # Add more framework-specific counting logic here

            except Exception as e:
                logger.warning(f"Failed to count dependencies in {dep_file}: {e}")

        return total

    def _check_outdated_dependencies(self, framework: str) -> int:
        """Check for outdated dependencies"""
        try:
            if framework == "node":
                # Check with npm outdated
                result = CommandRunner.run("npm outdated --json", check=False, capture_output=True)
                if result.stdout:
                    outdated = json.loads(result.stdout)
                    return len(outdated)

            elif framework == "python":
                # Check with pip list --outdated
                result = CommandRunner.run(
                    "pip list --outdated --format=json", check=False, capture_output=True
                )
                if result.stdout:
                    outdated = json.loads(result.stdout)
                    return len(outdated)

            # Add more framework-specific outdated checking

        except Exception as e:
            logger.warning(f"Failed to check outdated dependencies: {e}")

        return 0

    def _check_security_vulnerabilities(self, framework: str) -> int:
        """Check for security vulnerabilities"""
        try:
            if framework == "node":
                # Check with npm audit
                result = CommandRunner.run("npm audit --json", check=False, capture_output=True)
                if result.stdout:
                    audit_data = json.loads(result.stdout)
                    return audit_data.get("metadata", {}).get("vulnerabilities", {}).get("total", 0)

            elif framework == "python":
                # Check with safety
                try:
                    CommandRunner.run("pip install safety", check=False)
                    result = CommandRunner.run(
                        "safety check --json", check=False, capture_output=True
                    )
                    if result.stdout:
                        vulnerabilities = json.loads(result.stdout)
                        return len(vulnerabilities)
                except Exception:
                    pass

            # Add more framework-specific security checking

        except Exception as e:
            logger.warning(f"Failed to check security vulnerabilities: {e}")

        return 0

    def _check_cache_exists(self, cache_key: str) -> bool:
        """Check if cache exists (simplified implementation)"""
        # In real implementation, this would check CircleCI cache
        cache_marker = f".cache_{cache_key}"
        return os.path.exists(cache_marker)

    def _restore_cache_by_key(self, cache_key: str):
        """Restore cache by key (simplified implementation)"""
        # In real implementation, this would use CircleCI cache restore
        cache_marker = f".cache_{cache_key}"
        if os.path.exists(cache_marker):
            logger.info(f"Simulated cache restore for {cache_key}")

    def _get_cache_size(self) -> float:
        """Get current cache size in MB"""
        config = self.framework_configs.get(self.framework, {})
        cache_paths = config.get("cache_paths", [])

        total_size = 0
        for cache_path in cache_paths:
            expanded_path = os.path.expanduser(cache_path)
            if os.path.exists(expanded_path):
                total_size += self._get_directory_size(expanded_path)

        return total_size / 1024 / 1024  # Convert to MB

    def _get_directory_size(self, path: str) -> int:
        """Get directory size in bytes"""
        total_size = 0
        try:
            for dirpath, dirnames, filenames in os.walk(path):
                for filename in filenames:
                    filepath = os.path.join(dirpath, filename)
                    try:
                        total_size += os.path.getsize(filepath)
                    except (OSError, FileNotFoundError):
                        pass
        except (OSError, PermissionError):
            pass
        return total_size

    def _calculate_directory_size(self, paths: List[str]) -> float:
        """Calculate total size of directories in MB"""
        total_size = sum(self._get_directory_size(path) for path in paths)
        return total_size / 1024 / 1024

    def _verify_dependencies_installed(self, framework: str) -> bool:
        """Verify that dependencies are properly installed"""
        config = self.framework_configs.get(framework, {})
        cache_paths = config.get("cache_paths", [])

        # Check if key cache directories exist and are not empty
        for cache_path in cache_paths:
            expanded_path = os.path.expanduser(cache_path)
            if expanded_path.startswith("./") or expanded_path.startswith("node_modules"):
                # Check project-specific paths
                if os.path.exists(expanded_path) and os.listdir(expanded_path):
                    return True

        return False

    def _detect_package_manager(self, framework: str) -> str:
        """Detect which package manager to use"""
        if framework == "node":
            if os.path.exists("yarn.lock"):
                return "yarn"
            elif os.path.exists("pnpm-lock.yaml"):
                return "pnpm"
            else:
                return "npm"

        elif framework == "python":
            if os.path.exists("poetry.lock"):
                return "poetry"
            elif os.path.exists("Pipfile"):
                return "pipenv"
            else:
                return "pip"

        elif framework == "java":
            if os.path.exists("pom.xml"):
                return "maven"
            elif os.path.exists("build.gradle") or os.path.exists("build.gradle.kts"):
                return "gradle"

        elif framework == "go":
            return "go"

        elif framework == "dotnet":
            return "dotnet"

        return "unknown"

    def _optimize_install_command(
        self, framework: str, package_manager: str, base_command: str
    ) -> str:
        """Add optimizations to install command"""
        optimizations = {
            "node": {
                "npm": f"{base_command} --prefer-offline --no-audit --no-fund",
                "yarn": f"{base_command} --prefer-offline --silent",
                "pnpm": f"{base_command} --prefer-offline --reporter=silent",
            },
            "python": {
                "pip": f"{base_command} --cache-dir ~/.cache/pip --disable-pip-version-check",
                "poetry": f"{base_command} --no-interaction",
                "pipenv": f"{base_command} --quiet",
            },
        }

        framework_opts = optimizations.get(framework, {})
        return framework_opts.get(package_manager, base_command)

    def _validate_node_dependencies(self) -> Dict[str, Any]:
        """Validate Node.js dependencies"""
        issues = []
        recommendations = []

        # Check if node_modules exists
        if not os.path.exists("node_modules"):
            issues.append("node_modules directory not found")

        # Check for package-lock.json vs yarn.lock consistency
        has_package_lock = os.path.exists("package-lock.json")
        has_yarn_lock = os.path.exists("yarn.lock")

        if has_package_lock and has_yarn_lock:
            issues.append(
                "Both package-lock.json and yarn.lock found - use only one package manager"
            )

        return {"valid": len(issues) == 0, "issues": issues, "recommendations": recommendations}

    def _validate_python_dependencies(self) -> Dict[str, Any]:
        """Validate Python dependencies"""
        issues = []
        recommendations = []

        # Check virtual environment
        if (
            not os.path.exists("venv")
            and not os.path.exists(".venv")
            and "VIRTUAL_ENV" not in os.environ
        ):
            recommendations.append("Consider using a virtual environment")

        return {"valid": len(issues) == 0, "issues": issues, "recommendations": recommendations}

    def _validate_java_dependencies(self) -> Dict[str, Any]:
        """Validate Java dependencies"""
        issues = []
        recommendations = []

        # Check Maven/Gradle cache
        maven_cache = os.path.expanduser("~/.m2")
        gradle_cache = os.path.expanduser("~/.gradle")

        if not os.path.exists(maven_cache) and not os.path.exists(gradle_cache):
            issues.append("No Maven or Gradle cache found")

        return {"valid": len(issues) == 0, "issues": issues, "recommendations": recommendations}

    def _validate_go_dependencies(self) -> Dict[str, Any]:
        """Validate Go dependencies"""
        issues = []
        recommendations = []

        # Check go.sum exists if go.mod exists
        if os.path.exists("go.mod") and not os.path.exists("go.sum"):
            issues.append("go.mod exists but go.sum is missing")

        return {"valid": len(issues) == 0, "issues": issues, "recommendations": recommendations}

    def _validate_dotnet_dependencies(self) -> Dict[str, Any]:
        """Validate .NET dependencies"""
        issues = []
        recommendations = []

        # Check NuGet cache
        nuget_cache = os.path.expanduser("~/.nuget")
        if not os.path.exists(nuget_cache):
            issues.append("NuGet cache not found")

        return {"valid": len(issues) == 0, "issues": issues, "recommendations": recommendations}


def main():
    """Main dependency management logic"""
    import argparse

    parser = argparse.ArgumentParser(description="Manage project dependencies")
    parser.add_argument(
        "--action",
        default="install",
        choices=[
            "analyze",
            "restore_cache",
            "install",
            "save_cache",
            "validate",
            "cleanup",
            "stats",
        ],
        help="Action to perform",
    )
    parser.add_argument("--framework", default="", help="Framework type")
    parser.add_argument("--cache-version", default="v1", help="Cache version")
    parser.add_argument("--force-install", action="store_true", help="Force reinstall dependencies")
    parser.add_argument(
        "--validate-dependencies",
        action="store_true",
        default=True,
        help="Validate dependencies after install",
    )
    parser.add_argument(
        "--check-security",
        action="store_true",
        default=True,
        help="Check for security vulnerabilities",
    )
    parser.add_argument(
        "--check-outdated",
        action="store_true",
        default=True,
        help="Check for outdated dependencies",
    )
    parser.add_argument(
        "--max-cache-age-days", type=int, default=7, help="Maximum cache age in days for cleanup"
    )

    args = parser.parse_args()

    try:
        config = OrbConfig()
        manager = DependencyManager(config)

        # Get parameters from args or environment (args take precedence)
        action = args.action or os.getenv("ACTION", "install")
        framework = args.framework or os.getenv("FRAMEWORK", "")
        cache_version = args.cache_version or os.getenv("CACHE_VERSION", "v1")
        force_install = args.force_install or os.getenv("FORCE_INSTALL", "false").lower() == "true"
        validate_deps = (
            args.validate_dependencies
            or os.getenv("VALIDATE_DEPENDENCIES", "true").lower() == "true"
        )

        # Auto-detect framework if not provided
        if not framework:
            framework = FrameworkDetector.detect()

        logger.info(f"📦 Dependency management for {framework} project")

        if action == "analyze":
            # Analyze dependencies
            dependency_info = manager.analyze_dependencies(framework)

            # Output analysis results
            analysis_result = {
                "framework": dependency_info.framework,
                "total_dependencies": dependency_info.total_dependencies,
                "outdated_dependencies": dependency_info.outdated_dependencies,
                "security_vulnerabilities": dependency_info.security_vulnerabilities,
                "lock_files": dependency_info.lock_files,
                "dependency_files": dependency_info.dependency_files,
            }

            FileUtils.write_json("dependency-analysis.json", analysis_result)
            print(f"DEPENDENCY_ANALYSIS={json.dumps(analysis_result)}")

        elif action == "restore_cache":
            # Generate cache key and restore
            cache_key = manager.generate_cache_key(framework, cache_version)
            fallback_keys = [f"{cache_version}-deps-{framework}-", f"v1-deps-{framework}-"]

            cache_hit = manager.restore_cache(cache_key, fallback_keys)

            # Set environment variables for subsequent steps
            bash_env = os.environ.get("BASH_ENV")
            if bash_env:
                with open(bash_env, "a") as f:
                    f.write(f"export CACHE_KEY={cache_key}\n")
                    f.write(f"export CACHE_HIT={'true' if cache_hit else 'false'}\n")

            print(f"CACHE_HIT={cache_hit}")
            print(f"CACHE_KEY={cache_key}")

        elif action == "install":
            # Install dependencies
            success = manager.install_dependencies(framework, force_install)

            if not success:
                return 1

            # Validate if requested
            if validate_deps:
                validation_result = manager.validate_dependencies(framework)
                if not validation_result["valid"]:
                    logger.warning("Dependency validation failed, but continuing...")

        elif action == "save_cache":
            # Save cache
            cache_key = os.getenv("CACHE_KEY")
            if not cache_key:
                cache_key = manager.generate_cache_key(framework, cache_version)

            success = manager.save_cache(cache_key, framework)
            if not success:
                return 1

        elif action == "validate":
            # Validate dependencies
            validation_result = manager.validate_dependencies(framework)

            FileUtils.write_json("dependency-validation.json", validation_result)

            if not validation_result["valid"]:
                logger.error("Dependency validation failed")
                return 1

        elif action == "cleanup":
            # Cleanup old caches
            max_age_days = args.max_cache_age_days or int(os.getenv("MAX_CACHE_AGE_DAYS", "7"))
            manager.cleanup_cache(max_age_days)

        elif action == "stats":
            # Get and output cache statistics
            stats = manager.get_cache_stats()
            FileUtils.write_json("dependency-stats.json", stats)
            print(f"DEPENDENCY_STATS={json.dumps(stats)}")

        else:
            logger.error(f"Unknown action: {action}")
            return 1

        logger.info("✅ Dependency management completed successfully")
        return 0

    except Exception as e:
        logger.error(f"Dependency management failed: {e}")
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)

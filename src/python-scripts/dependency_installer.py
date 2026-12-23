#!/usr/bin/env python3
"""
Dependency Installer for CircleCI Orb
Advanced package manager handling with framework detection and optimization
"""
import argparse
import json
import os
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

# Import utilities
try:
    from orb_utils import FileUtils, OrbConfig, logger
except ImportError:
    # For local development
    sys.path.insert(0, os.path.dirname(__file__))
    from orb_utils import FileUtils, OrbConfig, logger


@dataclass
class FrameworkConfig:
    """Framework-specific configuration"""

    name: str
    detection_files: List[str]
    package_managers: List[str]
    dependency_files: List[str]
    install_commands: Dict[str, List[str]]
    verify_commands: List[str] = field(default_factory=list)
    cache_paths: List[str] = field(default_factory=list)


@dataclass
class InstallationResult:
    """Installation result summary"""

    framework: str
    package_manager: str
    success: bool
    installed_packages: int = 0
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    execution_time: float = 0.0


class DependencyInstaller:
    def __init__(self, config: OrbConfig):
        self.config = config

        # Framework configurations with sophisticated detection
        self.frameworks = {
            "nodejs": FrameworkConfig(
                name="nodejs",
                detection_files=["package.json"],
                package_managers=["pnpm", "yarn", "npm"],
                dependency_files=[
                    "package.json",
                    "package-lock.json",
                    "yarn.lock",
                    "pnpm-lock.yaml",
                ],
                install_commands={
                    "pnpm": ["pnpm", "install", "--frozen-lockfile"],
                    "yarn": ["yarn", "install", "--frozen-lockfile"],
                    "npm": ["npm", "ci"],
                    "npm-fallback": ["npm", "install"],
                },
                verify_commands=["npm", "ls", "--depth=0"],
                cache_paths=["~/.npm", "~/.yarn", "~/.pnpm-store", "node_modules"],
            ),
            "python": FrameworkConfig(
                name="python",
                detection_files=["requirements.txt", "setup.py", "pyproject.toml", "Pipfile"],
                package_managers=["pipenv", "poetry", "pip"],
                dependency_files=[
                    "requirements.txt",
                    "dev-requirements.txt",
                    "setup.py",
                    "pyproject.toml",
                    "Pipfile",
                ],
                install_commands={
                    "poetry": ["poetry", "install"],
                    "pipenv": ["pipenv", "install", "--dev"],
                    "pip": ["pip", "install", "-r", "requirements.txt"],
                    "pip-dev": ["pip", "install", "-r", "dev-requirements.txt"],
                    "pip-editable": ["pip", "install", "-e", "."],
                },
                verify_commands=["pip", "check"],
                cache_paths=["~/.cache/pip", "~/.cache/pypoetry"],
            ),
            "java": FrameworkConfig(
                name="java",
                detection_files=["pom.xml", "build.gradle", "build.gradle.kts"],
                package_managers=["gradle", "maven"],
                dependency_files=["pom.xml", "build.gradle", "build.gradle.kts"],
                install_commands={
                    "maven": ["mvn", "dependency:resolve"],
                    "maven-sources": ["mvn", "dependency:resolve-sources"],
                    "gradle": ["./gradlew", "dependencies"],
                    "gradle-build": ["./gradlew", "build", "--no-daemon"],
                },
                cache_paths=["~/.m2", "~/.gradle"],
            ),
            "go": FrameworkConfig(
                name="go",
                detection_files=["go.mod"],
                package_managers=["go"],
                dependency_files=["go.mod", "go.sum"],
                install_commands={
                    "go": ["go", "mod", "download"],
                    "go-verify": ["go", "mod", "verify"],
                },
                verify_commands=["go", "mod", "verify"],
                cache_paths=["~/go/pkg/mod"],
            ),
            "rust": FrameworkConfig(
                name="rust",
                detection_files=["Cargo.toml"],
                package_managers=["cargo"],
                dependency_files=["Cargo.toml", "Cargo.lock"],
                install_commands={
                    "cargo": ["cargo", "fetch"],
                    "cargo-build": ["cargo", "build", "--release"],
                },
                cache_paths=["~/.cargo", "target"],
            ),
            "php": FrameworkConfig(
                name="php",
                detection_files=["composer.json"],
                package_managers=["composer"],
                dependency_files=["composer.json", "composer.lock"],
                install_commands={
                    "composer": ["composer", "install", "--no-dev", "--optimize-autoloader"]
                },
                cache_paths=["~/.composer", "vendor"],
            ),
            "ruby": FrameworkConfig(
                name="ruby",
                detection_files=["Gemfile"],
                package_managers=["bundler"],
                dependency_files=["Gemfile", "Gemfile.lock"],
                install_commands={"bundler": ["bundle", "install"]},
                cache_paths=["vendor/bundle", "~/.bundle"],
            ),
            "dotnet": FrameworkConfig(
                name="dotnet",
                detection_files=["*.csproj", "*.sln", "*.fsproj", "*.vbproj"],
                package_managers=["dotnet"],
                dependency_files=["*.csproj", "packages.config"],
                install_commands={
                    "dotnet": ["dotnet", "restore"],
                    "dotnet-build": ["dotnet", "build", "--no-restore"],
                },
                cache_paths=["~/.nuget", "obj", "bin"],
            ),
        }

    def detect_framework(self, project_path: str = ".") -> Optional[str]:
        """Detect project framework based on files present"""
        project_path = Path(project_path)

        logger.info(f"🔍 Detecting framework in {project_path.absolute()}...")

        # Score each framework based on detection files found
        framework_scores = {}

        for framework_name, framework_config in self.frameworks.items():
            score = 0
            found_files = []

            for detection_file in framework_config.detection_files:
                if "*" in detection_file:
                    # Handle glob patterns
                    matches = list(project_path.glob(detection_file))
                    if matches:
                        score += 2  # Higher score for glob matches
                        found_files.extend([m.name for m in matches])
                else:
                    # Check regular file
                    if (project_path / detection_file).exists():
                        score += 1
                        found_files.append(detection_file)

            if score > 0:
                framework_scores[framework_name] = (score, found_files)
                logger.debug(f"Framework {framework_name}: score={score}, files={found_files}")

        if not framework_scores:
            logger.warning("⚠️  No framework detected")
            return None

        # Return framework with highest score
        best_framework = max(framework_scores.keys(), key=lambda x: framework_scores[x][0])
        score, files = framework_scores[best_framework]

        logger.info(f"✅ Detected framework: {best_framework} (score: {score}, files: {files})")
        return best_framework

    def detect_package_manager(self, framework: str, project_path: str = ".") -> str:
        """Detect the best package manager for a framework"""
        project_path = Path(project_path)
        framework_config = self.frameworks.get(framework)

        if not framework_config:
            return "unknown"

        # Framework-specific package manager detection
        if framework == "nodejs":
            if (project_path / "pnpm-lock.yaml").exists():
                return "pnpm"
            elif (project_path / "yarn.lock").exists():
                return "yarn"
            elif (project_path / "package-lock.json").exists():
                return "npm"
            else:
                return "npm"

        elif framework == "python":
            if (project_path / "pyproject.toml").exists():
                # Check if it's a Poetry project
                try:
                    pyproject_content = FileUtils.read_file(str(project_path / "pyproject.toml"))
                    if "[tool.poetry]" in pyproject_content:
                        return "poetry"
                except:
                    pass
            if (project_path / "Pipfile").exists():
                return "pipenv"
            return "pip"

        elif framework == "java":
            if (project_path / "build.gradle").exists() or (
                project_path / "build.gradle.kts"
            ).exists():
                return "gradle"
            elif (project_path / "pom.xml").exists():
                return "maven"

        # Default to first package manager
        return (
            framework_config.package_managers[0] if framework_config.package_managers else "unknown"
        )

    def check_tool_availability(self, tool: str) -> bool:
        """Check if a tool is available in the system"""
        try:
            result = subprocess.run(["which", tool], capture_output=True, text=True, timeout=5)
            return result.returncode == 0
        except:
            return False

    def install_tool_if_missing(self, tool: str, framework: str) -> bool:
        """Install package manager tool if missing"""
        if self.check_tool_availability(tool):
            return True

        logger.info(f"📦 Installing missing tool: {tool}")

        installation_commands = {
            "yarn": ["npm", "install", "-g", "yarn"],
            "pnpm": ["npm", "install", "-g", "pnpm"],
            "pipenv": ["pip", "install", "pipenv"],
            "poetry": ["pip", "install", "poetry"],
            "bundler": ["gem", "install", "bundler"],
            "composer": self._install_composer_commands(),
        }

        commands = installation_commands.get(tool)
        if not commands:
            logger.error(f"❌ Don't know how to install {tool}")
            return False

        try:
            for command in commands:
                if isinstance(command, list):
                    result = subprocess.run(command, check=True, capture_output=True, text=True)
                else:
                    result = subprocess.run(
                        command, shell=True, check=True, capture_output=True, text=True
                    )

            logger.info(f"✅ Successfully installed {tool}")
            return True

        except subprocess.CalledProcessError as e:
            logger.error(f"❌ Failed to install {tool}: {e}")
            return False

    def _install_composer_commands(self) -> List[str]:
        """Get commands to install Composer"""
        return [
            "curl -sS https://getcomposer.org/installer | php",
            "sudo mv composer.phar /usr/local/bin/composer",
        ]

    def run_install_command(self, command: List[str], timeout: int = 600) -> Tuple[bool, str, str]:
        """Run installation command with proper error handling"""
        logger.info(f"🔧 Running: {' '.join(command)}")

        try:
            result = subprocess.run(
                command, capture_output=True, text=True, timeout=timeout, cwd="."
            )

            success = result.returncode == 0
            if success:
                logger.info(f"✅ Command completed successfully")
            else:
                logger.error(f"❌ Command failed with exit code {result.returncode}")

            return success, result.stdout, result.stderr

        except subprocess.TimeoutExpired:
            logger.error(f"❌ Command timed out after {timeout} seconds")
            return False, "", "Command timed out"
        except Exception as e:
            logger.error(f"❌ Command failed: {e}")
            return False, "", str(e)

    def install_dependencies(
        self,
        framework: Optional[str] = None,
        package_manager: Optional[str] = None,
        global_packages: Optional[List[str]] = None,
        verify_installation: bool = True,
        clean_cache: bool = False,
        install_dev_dependencies: bool = True,
        timeout: int = 600,
    ) -> InstallationResult:
        """Install project dependencies with advanced error handling"""

        import time

        start_time = time.time()

        # Auto-detect framework if not provided
        if not framework:
            framework = self.detect_framework()
            if not framework:
                return InstallationResult(
                    framework="unknown",
                    package_manager="unknown",
                    success=False,
                    errors=["Could not detect project framework"],
                )

        # Get framework configuration
        framework_config = self.frameworks.get(framework)
        if not framework_config:
            return InstallationResult(
                framework=framework,
                package_manager="unknown",
                success=False,
                errors=[f"Unsupported framework: {framework}"],
            )

        # Auto-detect package manager if not provided
        if not package_manager:
            package_manager = self.detect_package_manager(framework)

        logger.info(f"🚀 Installing dependencies for {framework} using {package_manager}")

        result = InstallationResult(
            framework=framework, package_manager=package_manager, success=True
        )

        # Ensure package manager is available
        if not self.install_tool_if_missing(package_manager, framework):
            result.success = False
            result.errors.append(f"Failed to install package manager: {package_manager}")
            return result

        # Get installation commands for this package manager
        install_commands = framework_config.install_commands
        commands_to_run = []

        # Determine which commands to run based on framework and package manager
        if framework == "nodejs":
            if package_manager == "pnpm" and "pnpm" in install_commands:
                commands_to_run.append(install_commands["pnpm"])
            elif package_manager == "yarn" and "yarn" in install_commands:
                commands_to_run.append(install_commands["yarn"])
            elif package_manager == "npm":
                if Path("package-lock.json").exists():
                    commands_to_run.append(install_commands["npm"])
                else:
                    commands_to_run.append(install_commands["npm-fallback"])

        elif framework == "python":
            if package_manager == "poetry" and "poetry" in install_commands:
                commands_to_run.append(install_commands["poetry"])
            elif package_manager == "pipenv" and "pipenv" in install_commands:
                commands_to_run.append(install_commands["pipenv"])
            elif package_manager == "pip":
                # Install pip upgrade first
                commands_to_run.append(["python", "-m", "pip", "install", "--upgrade", "pip"])

                # Install main dependencies
                if Path("requirements.txt").exists():
                    commands_to_run.append(install_commands["pip"])

                # Install dev dependencies if requested
                if install_dev_dependencies and Path("dev-requirements.txt").exists():
                    commands_to_run.append(install_commands["pip-dev"])

                # Install in editable mode if setup.py or pyproject.toml exists
                if Path("setup.py").exists() or Path("pyproject.toml").exists():
                    commands_to_run.append(install_commands["pip-editable"])

        elif framework == "java":
            if package_manager == "maven":
                commands_to_run.append(install_commands["maven"])
                if install_dev_dependencies:
                    commands_to_run.append(install_commands["maven-sources"])
            elif package_manager == "gradle":
                commands_to_run.append(install_commands["gradle"])

        elif framework == "go":
            commands_to_run.append(install_commands["go"])
            commands_to_run.append(install_commands["go-verify"])

        elif framework == "rust":
            commands_to_run.append(install_commands["cargo"])

        elif framework == "php":
            commands_to_run.append(install_commands["composer"])

        elif framework == "ruby":
            commands_to_run.append(install_commands["bundler"])

        elif framework == "dotnet":
            commands_to_run.append(install_commands["dotnet"])

        # Execute installation commands
        for command in commands_to_run:
            success, stdout, stderr = self.run_install_command(command, timeout)

            if not success:
                result.success = False
                result.errors.append(f"Command failed: {' '.join(command)}")
                if stderr:
                    result.errors.append(stderr)
            else:
                # Try to extract package count from output
                if "installed" in stdout.lower():
                    result.installed_packages += self._extract_package_count(stdout)

        # Install global packages if specified
        if global_packages and framework == "nodejs":
            self._install_global_packages(global_packages, package_manager, result)

        # Verify installation if requested
        if verify_installation and result.success:
            self._verify_installation(framework_config, result)

        # Clean cache if requested
        if clean_cache:
            self._clean_package_cache(framework, package_manager, result)

        result.execution_time = time.time() - start_time

        if result.success:
            logger.info(f"✅ Dependencies installed successfully in {result.execution_time:.1f}s")
        else:
            logger.error(f"❌ Dependency installation failed after {result.execution_time:.1f}s")

        return result

    def _extract_package_count(self, output: str) -> int:
        """Extract number of installed packages from command output"""
        try:
            # Try to find patterns like "installed 25 packages"
            import re

            patterns = [
                r"installed (\d+) packages?",
                r"added (\d+) packages?",
                r"(\d+) packages? installed",
            ]

            for pattern in patterns:
                match = re.search(pattern, output, re.IGNORECASE)
                if match:
                    return int(match.group(1))
        except:
            pass
        return 0

    def _install_global_packages(
        self, packages: List[str], package_manager: str, result: InstallationResult
    ):
        """Install global packages for Node.js"""
        logger.info(f"📦 Installing global packages: {packages}")

        for package in packages:
            if package_manager == "yarn":
                command = ["yarn", "global", "add", package]
            else:  # npm or pnpm
                command = [package_manager, "install", "-g", package]

            success, stdout, stderr = self.run_install_command(command)
            if not success:
                result.warnings.append(f"Failed to install global package: {package}")

    def _verify_installation(self, framework_config: FrameworkConfig, result: InstallationResult):
        """Verify installation was successful"""
        if not framework_config.verify_commands:
            return

        logger.info("🔍 Verifying installation...")

        try:
            subprocess.run(
                framework_config.verify_commands,
                check=True,
                capture_output=True,
                text=True,
                timeout=30,
            )
            logger.info("✅ Installation verification successful")
        except subprocess.CalledProcessError as e:
            result.warnings.append("Installation verification failed")
            logger.warning(f"⚠️  Verification failed: {e}")
        except Exception as e:
            result.warnings.append(f"Could not verify installation: {e}")

    def _clean_package_cache(
        self, framework: str, package_manager: str, result: InstallationResult
    ):
        """Clean package manager caches"""
        logger.info("🧹 Cleaning package caches...")

        cache_commands = {
            "npm": ["npm", "cache", "clean", "--force"],
            "yarn": ["yarn", "cache", "clean"],
            "pnpm": ["pnpm", "store", "prune"],
            "pip": ["pip", "cache", "purge"],
            "poetry": ["poetry", "cache", "clear", ".", "--all"],
            "maven": ["mvn", "dependency:purge-local-repository"],
            "gradle": ["./gradlew", "clean"],
        }

        command = cache_commands.get(package_manager)
        if command:
            try:
                subprocess.run(command, check=True, capture_output=True, timeout=60)
                logger.info("✅ Cache cleaned successfully")
            except Exception as e:
                result.warnings.append(f"Cache cleanup failed: {e}")
                logger.warning(f"⚠️  Cache cleanup failed: {e}")


def main():
    """Main dependency installer logic"""
    parser = argparse.ArgumentParser(
        description="Install project dependencies with advanced package manager handling"
    )
    parser.add_argument("--framework", help="Project framework (auto-detected if not provided)")
    parser.add_argument(
        "--package-manager", help="Package manager to use (auto-detected if not provided)"
    )
    parser.add_argument(
        "--global-packages", help="Comma-separated list of global packages to install"
    )
    parser.add_argument(
        "--verify-installation",
        action="store_true",
        default=True,
        help="Verify installation after completion",
    )
    parser.add_argument(
        "--no-verify",
        dest="verify_installation",
        action="store_false",
        help="Skip installation verification",
    )
    parser.add_argument(
        "--clean-cache", action="store_true", help="Clean package manager caches after installation"
    )
    parser.add_argument(
        "--no-dev-dependencies",
        dest="install_dev_dependencies",
        action="store_false",
        default=True,
        help="Skip development dependencies",
    )
    parser.add_argument("--timeout", type=int, default=600, help="Installation timeout in seconds")
    parser.add_argument(
        "--output-format", choices=["text", "json"], default="text", help="Output format"
    )

    args = parser.parse_args()

    try:
        config = OrbConfig()
        installer = DependencyInstaller(config)

        # Parse global packages
        global_packages = None
        if args.global_packages:
            global_packages = [pkg.strip() for pkg in args.global_packages.split(",")]

        # Install dependencies
        result = installer.install_dependencies(
            framework=args.framework,
            package_manager=args.package_manager,
            global_packages=global_packages,
            verify_installation=args.verify_installation,
            clean_cache=args.clean_cache,
            install_dev_dependencies=args.install_dev_dependencies,
            timeout=args.timeout,
        )

        # Output results
        if args.output_format == "json":
            output = {
                "framework": result.framework,
                "package_manager": result.package_manager,
                "success": result.success,
                "installed_packages": result.installed_packages,
                "execution_time": result.execution_time,
                "warnings": result.warnings,
                "errors": result.errors,
            }
            print(json.dumps(output, indent=2))
        else:
            print(f"Framework: {result.framework}")
            print(f"Package Manager: {result.package_manager}")
            print(f"Success: {result.success}")
            if result.installed_packages > 0:
                print(f"Installed Packages: {result.installed_packages}")
            print(f"Execution Time: {result.execution_time:.1f}s")

            if result.warnings:
                print(f"Warnings: {len(result.warnings)}")
                for warning in result.warnings:
                    print(f"  - {warning}")

            if result.errors:
                print(f"Errors: {len(result.errors)}")
                for error in result.errors:
                    print(f"  - {error}")

        return 0 if result.success else 1

    except Exception as e:
        logger.error(f"Dependency installer failed: {e}")
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)

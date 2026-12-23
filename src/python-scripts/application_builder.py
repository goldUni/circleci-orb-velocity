#!/usr/bin/env python3
"""
Application Builder for CircleCI Orb
Builds applications based on detected framework with intelligent defaults
"""
import argparse
import json
import os
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# Import utilities
try:
    from orb_utils import CommandRunner, FileUtils, FrameworkDetector, OrbConfig, logger
except ImportError:
    # For local development
    sys.path.insert(0, os.path.dirname(__file__))
    from orb_utils import CommandRunner, FileUtils, FrameworkDetector, OrbConfig, logger


@dataclass
class BuildResult:
    """Build execution result"""

    success: bool
    framework: str
    build_time_seconds: float
    artifacts_created: List[str]
    build_command_used: str
    output_directory: str
    build_logs: str
    error_message: Optional[str] = None


class ApplicationBuilder:
    def __init__(self, config: OrbConfig):
        self.config = config
        self.build_configs = {
            "nodejs": {
                "detection_files": ["package.json"],
                "build_directories": ["dist", "build", "out", ".next"],
                "build_commands": ["npm run build", "npm run compile", "yarn build", "pnpm build"],
                "install_commands": {
                    "npm": "npm ci",
                    "yarn": "yarn install --frozen-lockfile",
                    "pnpm": "pnpm install --frozen-lockfile",
                },
                "optimization_flags": {
                    "production": "NODE_ENV=production",
                    "webpack": "--mode=production",
                    "vite": "--mode=production",
                },
            },
            "python": {
                "detection_files": ["requirements.txt", "setup.py", "pyproject.toml", "Pipfile"],
                "build_directories": ["dist", "build", "wheelhouse"],
                "build_commands": [
                    "python setup.py build",
                    "python -m build",
                    "poetry build",
                    "pip wheel .",
                ],
                "install_commands": {
                    "pip": "pip install -r requirements.txt",
                    "poetry": "poetry install --no-dev",
                    "pipenv": "pipenv install --deploy",
                },
            },
            "java": {
                "detection_files": ["pom.xml", "build.gradle", "build.gradle.kts"],
                "build_directories": ["target", "build"],
                "build_commands": [
                    "mvn clean compile package -DskipTests",
                    "./gradlew build -x test",
                    "gradle build -x test",
                ],
                "optimization_flags": {"maven": "-Doptimize=true", "gradle": "--build-cache"},
            },
            "go": {
                "detection_files": ["go.mod", "go.sum"],
                "build_directories": ["dist", "bin"],
                "build_commands": [
                    "go build -o dist/app .",
                    "go build -ldflags='-s -w' -o dist/app .",
                    "make build",
                ],
                "optimization_flags": {
                    "production": "-ldflags='-s -w'",
                    "static": "-a -installsuffix cgo",
                },
            },
            "rust": {
                "detection_files": ["Cargo.toml"],
                "build_directories": ["target"],
                "build_commands": ["cargo build --release", "cargo build"],
            },
            "dotnet": {
                "detection_files": ["*.csproj", "*.vbproj", "*.fsproj"],
                "build_directories": ["bin", "obj"],
                "build_commands": [
                    "dotnet build --configuration Release",
                    "dotnet publish --configuration Release",
                ],
            },
            "php": {
                "detection_files": ["composer.json"],
                "build_directories": ["vendor", "build"],
                "build_commands": [
                    "composer install --optimize-autoloader --no-dev",
                    "composer build",
                ],
            },
            "ruby": {
                "detection_files": ["Gemfile"],
                "build_directories": ["vendor"],
                "build_commands": ["bundle install --deployment", "rake build"],
            },
        }

    def detect_framework(self) -> str:
        """Detect application framework"""
        logger.info("🔍 Detecting application framework...")

        framework = FrameworkDetector.detect()
        if framework != "unknown":
            logger.info(f"✅ Detected framework: {framework}")
            return framework

        # Fallback to manual detection
        for fw_name, fw_config in self.build_configs.items():
            for detection_file in fw_config["detection_files"]:
                if "*" in detection_file:
                    # Handle glob patterns
                    import glob

                    if glob.glob(detection_file):
                        logger.info(f"✅ Detected framework: {fw_name} (via {detection_file})")
                        return fw_name
                else:
                    if Path(detection_file).exists():
                        logger.info(f"✅ Detected framework: {fw_name} (via {detection_file})")
                        return fw_name

        logger.warning("⚠️  Could not detect framework, using 'unknown'")
        return "unknown"

    def get_package_manager(self, framework: str) -> Optional[str]:
        """Detect package manager for the framework"""
        if framework == "nodejs":
            if Path("yarn.lock").exists():
                return "yarn"
            elif Path("pnpm-lock.yaml").exists():
                return "pnpm"
            else:
                return "npm"
        elif framework == "python":
            if Path("poetry.lock").exists():
                return "poetry"
            elif Path("Pipfile").exists():
                return "pipenv"
            else:
                return "pip"
        elif framework == "java":
            if Path("pom.xml").exists():
                return "maven"
            elif Path("build.gradle").exists() or Path("build.gradle.kts").exists():
                return "gradle"

        return None

    def find_build_command(self, framework: str, custom_command: Optional[str] = None) -> str:
        """Find appropriate build command"""
        if custom_command:
            logger.info(f"Using custom build command: {custom_command}")
            return custom_command

        if framework not in self.build_configs:
            return "echo 'No build command for unknown framework'"

        config = self.build_configs[framework]

        # Check for framework-specific build indicators
        for command in config.get("build_commands", []):
            if self._is_command_available(command, framework):
                logger.info(f"Selected build command: {command}")
                return command

        # Fallback command
        fallback = (
            f"mkdir -p dist && echo 'Build completed at {datetime.now()}' > dist/build-info.txt"
        )
        logger.warning(f"No specific build command found, using fallback: {fallback}")
        return fallback

    def _is_command_available(self, command: str, framework: str) -> bool:
        """Check if a build command is available/appropriate"""
        base_command = command.split()[0]

        # Framework-specific availability checks
        if framework == "nodejs":
            if base_command in ["npm", "yarn", "pnpm"]:
                return self._check_command_exists(base_command)
            elif "npm run" in command:
                return self._check_npm_script_exists(command.split()[-1])
        elif framework == "python":
            if "setup.py" in command:
                return Path("setup.py").exists()
            elif "pyproject.toml" in command:
                return Path("pyproject.toml").exists()
            elif base_command == "poetry":
                return self._check_command_exists("poetry") and Path("poetry.lock").exists()
        elif framework == "java":
            if base_command == "mvn":
                return Path("pom.xml").exists()
            elif base_command in ["./gradlew", "gradle"]:
                return Path("build.gradle").exists() or Path("build.gradle.kts").exists()

        return self._check_command_exists(base_command)

    def _check_command_exists(self, command: str) -> bool:
        """Check if command exists in PATH"""
        try:
            subprocess.run([command, "--version"], capture_output=True, check=False)
            return True
        except FileNotFoundError:
            return False

    def _check_npm_script_exists(self, script_name: str) -> bool:
        """Check if npm script exists in package.json"""
        try:
            if Path("package.json").exists():
                package_json = FileUtils.read_json("package.json")
                return script_name in package_json.get("scripts", {})
        except Exception:
            pass
        return False

    def optimize_build_command(
        self, command: str, framework: str, enable_optimization: bool
    ) -> str:
        """Add optimization flags to build command"""
        if not enable_optimization:
            return command

        config = self.build_configs.get(framework, {})
        optimization_flags = config.get("optimization_flags", {})

        # Add framework-specific optimization flags
        if framework == "nodejs" and "NODE_ENV" not in command:
            command = f"NODE_ENV=production {command}"
        elif framework == "go" and "--release" not in command and "ldflags" not in command:
            command = command.replace("go build", "go build -ldflags='-s -w'")
        elif framework == "rust" and "--release" not in command:
            command = command.replace("cargo build", "cargo build --release")
        elif framework == "java":
            if "mvn" in command and "-Doptimize=true" not in command:
                command += " -Doptimize=true"
            elif "gradle" in command and "--build-cache" not in command:
                command += " --build-cache"

        return command

    def build_application(
        self,
        framework: Optional[str] = None,
        custom_command: Optional[str] = None,
        enable_optimization: bool = True,
        generate_artifacts: bool = True,
    ) -> BuildResult:
        """Build the application"""
        start_time = time.time()

        try:
            # Detect framework if not provided
            if not framework:
                framework = self.detect_framework()

            logger.info(f"🔨 Building {framework} application...")

            # Find and optimize build command
            build_command = self.find_build_command(framework, custom_command)
            if enable_optimization:
                build_command = self.optimize_build_command(
                    build_command, framework, enable_optimization
                )

            # Ensure output directory exists
            output_dir = self._get_output_directory(framework)
            Path(output_dir).mkdir(parents=True, exist_ok=True)

            # Execute build
            logger.info(f"Executing: {build_command}")
            result = CommandRunner.run(build_command, capture_output=True)

            build_time = time.time() - start_time

            # Collect artifacts
            artifacts = []
            if generate_artifacts:
                artifacts = self._collect_build_artifacts(framework)

            # Create build info
            build_info = {
                "framework": framework,
                "build_command": build_command,
                "build_time_seconds": build_time,
                "timestamp": datetime.now().isoformat(),
                "artifacts": artifacts,
                "success": True,
            }

            FileUtils.write_json(f"{output_dir}/build-info.json", build_info)

            return BuildResult(
                success=True,
                framework=framework,
                build_time_seconds=build_time,
                artifacts_created=artifacts,
                build_command_used=build_command,
                output_directory=output_dir,
                build_logs=result.stdout,
            )

        except subprocess.CalledProcessError as e:
            error_msg = f"Build failed: {e.stderr}"
            logger.error(error_msg)

            return BuildResult(
                success=False,
                framework=framework or "unknown",
                build_time_seconds=time.time() - start_time,
                artifacts_created=[],
                build_command_used=build_command if "build_command" in locals() else "",
                output_directory="",
                build_logs=e.stdout,
                error_message=error_msg,
            )
        except Exception as e:
            error_msg = f"Build error: {str(e)}"
            logger.error(error_msg)

            return BuildResult(
                success=False,
                framework=framework or "unknown",
                build_time_seconds=time.time() - start_time,
                artifacts_created=[],
                build_command_used="",
                output_directory="",
                build_logs="",
                error_message=error_msg,
            )

    def _get_output_directory(self, framework: str) -> str:
        """Get the output directory for the framework"""
        config = self.build_configs.get(framework, {})
        build_dirs = config.get("build_directories", ["dist"])

        # Return first existing directory or default to "dist"
        for build_dir in build_dirs:
            if Path(build_dir).exists():
                return build_dir

        return "dist"

    def _collect_build_artifacts(self, framework: str) -> List[str]:
        """Collect build artifacts"""
        artifacts = []

        config = self.build_configs.get(framework, {})
        build_dirs = config.get("build_directories", ["dist"])

        for build_dir in build_dirs:
            build_path = Path(build_dir)
            if build_path.exists():
                for artifact in build_path.rglob("*"):
                    if artifact.is_file():
                        artifacts.append(str(artifact))

        return artifacts


def main():
    """Main application builder logic"""
    parser = argparse.ArgumentParser(description="Build applications based on detected framework")
    parser.add_argument("--framework", help="Override framework detection")
    parser.add_argument("--build-command", help="Custom build command")
    parser.add_argument(
        "--enable-optimization",
        action="store_true",
        default=True,
        help="Enable build optimizations",
    )
    parser.add_argument(
        "--generate-artifacts", action="store_true", default=True, help="Generate artifact list"
    )
    parser.add_argument(
        "--output-format", default="json", choices=["json", "text"], help="Output format"
    )

    args = parser.parse_args()

    try:
        config = OrbConfig()
        builder = ApplicationBuilder(config)

        # Get parameters from args or environment
        framework = args.framework or os.getenv("FRAMEWORK")
        custom_command = args.build_command or os.getenv("BUILD_COMMAND")
        enable_optimization = (
            args.enable_optimization or os.getenv("ENABLE_OPTIMIZATION", "true").lower() == "true"
        )
        generate_artifacts = (
            args.generate_artifacts or os.getenv("GENERATE_ARTIFACTS", "true").lower() == "true"
        )

        # Build application
        result = builder.build_application(
            framework=framework,
            custom_command=custom_command,
            enable_optimization=enable_optimization,
            generate_artifacts=generate_artifacts,
        )

        # Output results
        if args.output_format == "json":
            print(
                json.dumps(
                    {
                        "success": result.success,
                        "framework": result.framework,
                        "build_time_seconds": result.build_time_seconds,
                        "artifacts_created": result.artifacts_created,
                        "build_command_used": result.build_command_used,
                        "output_directory": result.output_directory,
                        "error_message": result.error_message,
                    },
                    indent=2,
                )
            )
        else:
            if result.success:
                logger.info(f"✅ Build completed successfully in {result.build_time_seconds:.2f}s")
                logger.info(f"Framework: {result.framework}")
                logger.info(f"Output directory: {result.output_directory}")
                logger.info(f"Artifacts created: {len(result.artifacts_created)}")
            else:
                logger.error(f"❌ Build failed: {result.error_message}")

        return 0 if result.success else 1

    except Exception as e:
        logger.error(f"Application builder failed: {e}")
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)

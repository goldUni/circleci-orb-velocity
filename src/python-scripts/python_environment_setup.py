#!/usr/bin/env python3
"""
Python Environment Setup for CircleCI Orb
Advanced Python environment configuration with version management and optimization
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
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
class PythonEnvironmentConfig:
    """Python environment configuration"""

    python_version: str = "3.9"
    install_pip: bool = True
    upgrade_pip: bool = True
    install_setuptools: bool = True
    install_wheel: bool = True
    extra_packages: List[str] = field(default_factory=list)
    virtual_env: bool = False
    virtual_env_name: str = "venv"
    pip_cache_dir: Optional[str] = None
    python_path_additions: List[str] = field(default_factory=list)
    enable_user_site: bool = True
    optimization_level: str = "standard"  # minimal, standard, full


@dataclass
class SetupResult:
    """Environment setup result"""

    success: bool
    python_version: str
    pip_version: str
    installed_packages: List[str] = field(default_factory=list)
    virtual_env_path: Optional[str] = None
    python_executable: str = ""
    pip_executable: str = ""
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)


class PythonEnvironmentSetup:
    def __init__(self, config: OrbConfig):
        self.config = config

        # Default package sets for different optimization levels
        self.optimization_packages = {
            "minimal": [],
            "standard": ["wheel", "setuptools", "pip-tools"],
            "full": ["wheel", "setuptools", "pip-tools", "pipenv", "virtualenv", "twine", "build"],
        }

        # Common development packages
        self.dev_packages = {
            "testing": ["pytest", "pytest-cov", "coverage"],
            "linting": ["flake8", "black", "isort", "mypy"],
            "security": ["safety", "bandit"],
            "documentation": ["sphinx", "mkdocs"],
        }

    def detect_current_python(self) -> Tuple[str, str]:
        """Detect current Python version and executable"""
        try:
            # Try python3 first
            result = subprocess.run(
                ["python3", "--version"], capture_output=True, text=True, check=True
            )
            version = result.stdout.strip().replace("Python ", "")
            return "python3", version
        except (subprocess.CalledProcessError, FileNotFoundError):
            pass

        try:
            # Fallback to python
            result = subprocess.run(
                ["python", "--version"], capture_output=True, text=True, check=True
            )
            version = result.stdout.strip().replace("Python ", "")
            return "python", version
        except (subprocess.CalledProcessError, FileNotFoundError):
            return "", ""

    def check_python_version_compatibility(
        self, required_version: str, current_version: str
    ) -> bool:
        """Check if current Python version meets requirements"""
        try:
            required_parts = [int(x) for x in required_version.split(".")]
            current_parts = [int(x) for x in current_version.split(".")]

            # Pad shorter version with zeros
            max_length = max(len(required_parts), len(current_parts))
            required_parts.extend([0] * (max_length - len(required_parts)))
            current_parts.extend([0] * (max_length - len(current_parts)))

            return current_parts >= required_parts
        except (ValueError, AttributeError):
            return False

    def install_python_version(self, version: str) -> bool:
        """Install specific Python version using pyenv or system package manager"""
        logger.info(f"🐍 Installing Python {version}...")

        # Check if pyenv is available
        if self._check_command_exists("pyenv"):
            return self._install_with_pyenv(version)

        # Check if deadsnakes PPA is available (Ubuntu)
        if self._check_command_exists("apt-get"):
            return self._install_with_apt(version)

        # Check if brew is available (macOS)
        if self._check_command_exists("brew"):
            return self._install_with_brew(version)

        logger.warning(f"⚠️  Cannot install Python {version} - no supported package manager found")
        return False

    def _check_command_exists(self, command: str) -> bool:
        """Check if command exists in PATH"""
        try:
            subprocess.run(["which", command], check=True, capture_output=True)
            return True
        except subprocess.CalledProcessError:
            return False

    def _install_with_pyenv(self, version: str) -> bool:
        """Install Python using pyenv"""
        try:
            logger.info(f"📦 Installing Python {version} with pyenv...")
            subprocess.run(["pyenv", "install", "-s", version], check=True)
            subprocess.run(["pyenv", "global", version], check=True)
            logger.info(f"✅ Python {version} installed with pyenv")
            return True
        except subprocess.CalledProcessError as e:
            logger.error(f"❌ Failed to install Python {version} with pyenv: {e}")
            return False

    def _install_with_apt(self, version: str) -> bool:
        """Install Python using apt (Ubuntu/Debian)"""
        try:
            # Add deadsnakes PPA if not already added
            subprocess.run(
                ["sudo", "add-apt-repository", "-y", "ppa:deadsnakes/ppa"],
                check=True,
                capture_output=True,
            )

            subprocess.run(["sudo", "apt-get", "update"], check=True, capture_output=True)

            # Install Python and dev packages
            python_package = f"python{version}"
            dev_package = f"python{version}-dev"

            subprocess.run(
                ["sudo", "apt-get", "install", "-y", python_package, dev_package], check=True
            )

            logger.info(f"✅ Python {version} installed with apt")
            return True
        except subprocess.CalledProcessError as e:
            logger.error(f"❌ Failed to install Python {version} with apt: {e}")
            return False

    def _install_with_brew(self, version: str) -> bool:
        """Install Python using Homebrew (macOS)"""
        try:
            # Homebrew typically installs latest Python 3.x
            subprocess.run(["brew", "install", "python"], check=True)
            logger.info(f"✅ Python installed with Homebrew")
            return True
        except subprocess.CalledProcessError as e:
            logger.error(f"❌ Failed to install Python with brew: {e}")
            return False

    def setup_virtual_environment(self, env_config: PythonEnvironmentConfig) -> Optional[str]:
        """Set up Python virtual environment"""
        if not env_config.virtual_env:
            return None

        env_path = Path(env_config.virtual_env_name).absolute()

        logger.info(f"🌐 Creating virtual environment: {env_path}")

        try:
            # Create virtual environment
            subprocess.run(["python3", "-m", "venv", str(env_path)], check=True)

            # Activate virtual environment by updating PATH
            bin_path = env_path / "bin"
            if bin_path.exists():
                current_path = os.environ.get("PATH", "")
                os.environ["PATH"] = f"{bin_path}:{current_path}"

                logger.info(f"✅ Virtual environment created and activated: {env_path}")
                return str(env_path)
            else:
                logger.error(f"❌ Virtual environment bin directory not found: {bin_path}")
                return None

        except subprocess.CalledProcessError as e:
            logger.error(f"❌ Failed to create virtual environment: {e}")
            return None

    def upgrade_pip(self, pip_executable: str = "pip3") -> bool:
        """Upgrade pip to latest version"""
        logger.info("📦 Upgrading pip...")

        try:
            subprocess.run(
                [pip_executable, "install", "--upgrade", "pip"], check=True, capture_output=True
            )

            logger.info("✅ pip upgraded successfully")
            return True
        except subprocess.CalledProcessError as e:
            logger.error(f"❌ Failed to upgrade pip: {e}")
            return False

    def install_base_packages(
        self, env_config: PythonEnvironmentConfig, pip_executable: str = "pip3"
    ) -> List[str]:
        """Install base Python packages"""
        packages_to_install = []
        installed_packages = []

        # Add optimization-level packages
        packages_to_install.extend(
            self.optimization_packages.get(env_config.optimization_level, [])
        )

        # Add extra packages
        packages_to_install.extend(env_config.extra_packages)

        if not packages_to_install:
            return installed_packages

        logger.info(f"📦 Installing packages: {packages_to_install}")

        for package in packages_to_install:
            try:
                subprocess.run(
                    [pip_executable, "install", package], check=True, capture_output=True
                )

                installed_packages.append(package)
                logger.info(f"✅ Installed: {package}")
            except subprocess.CalledProcessError as e:
                logger.warning(f"⚠️  Failed to install {package}: {e}")

        return installed_packages

    def configure_pip(self, env_config: PythonEnvironmentConfig) -> bool:
        """Configure pip settings"""
        config_dir = Path.home() / ".pip"
        config_dir.mkdir(exist_ok=True)

        config_file = config_dir / "pip.conf"

        pip_config = "[global]\n"

        if env_config.pip_cache_dir:
            pip_config += f"cache-dir = {env_config.pip_cache_dir}\n"

        if not env_config.enable_user_site:
            pip_config += "user = false\n"

        # Add timeout and retries for reliability
        pip_config += "timeout = 60\n"
        pip_config += "retries = 3\n"

        try:
            with open(config_file, "w") as f:
                f.write(pip_config)

            logger.info(f"✅ pip configuration written to {config_file}")
            return True
        except Exception as e:
            logger.warning(f"⚠️  Failed to write pip config: {e}")
            return False

    def set_python_environment_variables(
        self, env_config: PythonEnvironmentConfig, setup_result: SetupResult
    ):
        """Set Python-related environment variables"""

        # Set PYTHONPATH additions
        if env_config.python_path_additions:
            current_pythonpath = os.environ.get("PYTHONPATH", "")
            new_pythonpath = ":".join(env_config.python_path_additions)
            if current_pythonpath:
                new_pythonpath = f"{new_pythonpath}:{current_pythonpath}"
            os.environ["PYTHONPATH"] = new_pythonpath

        # Set other Python environment variables
        os.environ["PYTHONUNBUFFERED"] = "1"  # Unbuffered output
        os.environ["PYTHONDONTWRITEBYTECODE"] = "1"  # Don't write .pyc files

        if not env_config.enable_user_site:
            os.environ["PYTHONNOUSERSITE"] = "1"

        # Set pip configuration
        if env_config.pip_cache_dir:
            os.environ["PIP_CACHE_DIR"] = env_config.pip_cache_dir

        logger.info("✅ Python environment variables configured")

    def get_package_versions(self, pip_executable: str = "pip3") -> Dict[str, str]:
        """Get versions of installed packages"""
        try:
            result = subprocess.run(
                [pip_executable, "list", "--format=json"],
                capture_output=True,
                text=True,
                check=True,
            )

            packages = json.loads(result.stdout)
            return {pkg["name"]: pkg["version"] for pkg in packages}
        except (subprocess.CalledProcessError, json.JSONDecodeError):
            return {}

    def setup_python_environment(
        self,
        python_version: str = "3.9",
        install_extra_packages: Optional[List[str]] = None,
        virtual_env: bool = False,
        virtual_env_name: str = "venv",
        optimization_level: str = "standard",
    ) -> SetupResult:
        """Main method to set up Python environment"""

        logger.info(f"🐍 Setting up Python environment (version: {python_version})...")

        # Create configuration
        env_config = PythonEnvironmentConfig(
            python_version=python_version,
            extra_packages=install_extra_packages or [],
            virtual_env=virtual_env,
            virtual_env_name=virtual_env_name,
            optimization_level=optimization_level,
        )

        result = SetupResult(success=False, python_version="", pip_version="")

        try:
            # Detect current Python
            python_executable, current_version = self.detect_current_python()

            if not python_executable:
                # No Python found, try to install
                if self.install_python_version(python_version):
                    python_executable, current_version = self.detect_current_python()

                if not python_executable:
                    result.errors.append("Could not find or install Python")
                    return result

            # Check version compatibility
            if not self.check_python_version_compatibility(python_version, current_version):
                logger.warning(
                    f"⚠️  Current Python {current_version} may not meet requirements {python_version}"
                )
                result.warnings.append(
                    f"Python version mismatch: {current_version} vs {python_version}"
                )

            result.python_executable = python_executable
            result.python_version = current_version

            # Set up virtual environment if requested
            if env_config.virtual_env:
                venv_path = self.setup_virtual_environment(env_config)
                if venv_path:
                    result.virtual_env_path = venv_path
                    # Update executables to use virtual environment
                    python_executable = f"{venv_path}/bin/python"
                    pip_executable = f"{venv_path}/bin/pip"
                else:
                    result.warnings.append("Failed to create virtual environment")
                    pip_executable = "pip3"
            else:
                pip_executable = "pip3"

            result.pip_executable = pip_executable

            # Upgrade pip if requested
            if env_config.upgrade_pip:
                if not self.upgrade_pip(pip_executable):
                    result.warnings.append("Failed to upgrade pip")

            # Get pip version
            try:
                pip_result = subprocess.run(
                    [pip_executable, "--version"], capture_output=True, text=True, check=True
                )
                result.pip_version = pip_result.stdout.strip()
            except subprocess.CalledProcessError:
                result.pip_version = "unknown"

            # Configure pip
            self.configure_pip(env_config)

            # Install base packages
            installed_packages = self.install_base_packages(env_config, pip_executable)
            result.installed_packages = installed_packages

            # Set environment variables
            self.set_python_environment_variables(env_config, result)

            result.success = True
            logger.info(f"✅ Python environment setup completed successfully")
            logger.info(f"🐍 Python: {result.python_version}")
            logger.info(f"📦 pip: {result.pip_version}")
            if result.installed_packages:
                logger.info(f"📦 Installed packages: {', '.join(result.installed_packages)}")

        except Exception as e:
            result.errors.append(str(e))
            logger.error(f"❌ Python environment setup failed: {e}")

        return result

    def generate_environment_report(self, result: SetupResult, output_dir: str = "."):
        """Generate comprehensive environment report"""

        report_text = f"""# Python Environment Setup Report

## Environment Configuration
- Python Version: {result.python_version}
- Python Executable: {result.python_executable}
- pip Version: {result.pip_version}
- pip Executable: {result.pip_executable}
- Virtual Environment: {result.virtual_env_path or "None"}

## Installed Packages
{chr(10).join(f"- {pkg}" for pkg in result.installed_packages)}

## Warnings
{chr(10).join(f"- {warning}" for warning in result.warnings)}

## Errors
{chr(10).join(f"- {error}" for error in result.errors)}

## Environment Variables
- PYTHONPATH: {os.environ.get('PYTHONPATH', 'Not set')}
- PYTHONUNBUFFERED: {os.environ.get('PYTHONUNBUFFERED', 'Not set')}
- PYTHONDONTWRITEBYTECODE: {os.environ.get('PYTHONDONTWRITEBYTECODE', 'Not set')}
- PIP_CACHE_DIR: {os.environ.get('PIP_CACHE_DIR', 'Not set')}

Generated: {__import__('datetime').datetime.now().isoformat()}
"""

        # Write text report
        report_file = Path(output_dir) / "python-environment-report.txt"
        with open(report_file, "w") as f:
            f.write(report_text)

        # Write JSON report
        report_json = {
            "python_version": result.python_version,
            "python_executable": result.python_executable,
            "pip_version": result.pip_version,
            "pip_executable": result.pip_executable,
            "virtual_env_path": result.virtual_env_path,
            "installed_packages": result.installed_packages,
            "warnings": result.warnings,
            "errors": result.errors,
            "success": result.success,
            "environment_variables": {
                "PYTHONPATH": os.environ.get("PYTHONPATH"),
                "PYTHONUNBUFFERED": os.environ.get("PYTHONUNBUFFERED"),
                "PYTHONDONTWRITEBYTECODE": os.environ.get("PYTHONDONTWRITEBYTECODE"),
                "PIP_CACHE_DIR": os.environ.get("PIP_CACHE_DIR"),
            },
        }

        FileUtils.write_json(str(Path(output_dir) / "python-environment-report.json"), report_json)

        logger.info(f"📄 Environment report generated: {report_file}")


def main():
    """Main Python environment setup logic"""
    parser = argparse.ArgumentParser(
        description="Set up Python environment with advanced configuration"
    )
    parser.add_argument("--python-version", default="3.9", help="Python version to install/use")
    parser.add_argument(
        "--install-extra-packages", help="Comma-separated list of extra packages to install"
    )
    parser.add_argument("--virtual-env", action="store_true", help="Create virtual environment")
    parser.add_argument("--virtual-env-name", default="venv", help="Virtual environment name")
    parser.add_argument(
        "--optimization-level",
        choices=["minimal", "standard", "full"],
        default="standard",
        help="Package optimization level",
    )
    parser.add_argument(
        "--output-format", choices=["text", "json"], default="text", help="Output format"
    )

    args = parser.parse_args()

    try:
        config = OrbConfig()
        setup = PythonEnvironmentSetup(config)

        # Parse extra packages
        extra_packages = []
        if args.install_extra_packages:
            extra_packages = [pkg.strip() for pkg in args.install_extra_packages.split(",")]

        # Set up Python environment
        result = setup.setup_python_environment(
            python_version=args.python_version,
            install_extra_packages=extra_packages,
            virtual_env=args.virtual_env,
            virtual_env_name=args.virtual_env_name,
            optimization_level=args.optimization_level,
        )

        # Generate report
        setup.generate_environment_report(result)

        # Output results
        if args.output_format == "json":
            output = {
                "success": result.success,
                "python_version": result.python_version,
                "pip_version": result.pip_version,
                "installed_packages": result.installed_packages,
                "virtual_env_path": result.virtual_env_path,
                "warnings": result.warnings,
                "errors": result.errors,
            }
            print(json.dumps(output, indent=2))
        else:
            print(f"Success: {result.success}")
            print(f"Python Version: {result.python_version}")
            print(f"pip Version: {result.pip_version}")
            if result.installed_packages:
                print(f"Installed Packages: {', '.join(result.installed_packages)}")
            if result.virtual_env_path:
                print(f"Virtual Environment: {result.virtual_env_path}")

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
        logger.error(f"Python environment setup failed: {e}")
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)

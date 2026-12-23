"""
Shared utilities for CircleCI Orb operations
"""

import json
import logging
import os
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


@dataclass
class OrbConfig:
    """Configuration management for orb operations"""

    framework: Optional[str] = None
    build_number: Optional[str] = None
    commit_sha: Optional[str] = None
    branch: Optional[str] = None
    project_name: Optional[str] = None

    def __post_init__(self):
        # Auto-populate from CircleCI environment
        self.build_number = os.getenv("CIRCLE_BUILD_NUM")
        self.commit_sha = os.getenv("CIRCLE_SHA1", "")[:7]
        self.branch = os.getenv("CIRCLE_BRANCH")
        self.project_name = os.getenv("CIRCLE_PROJECT_REPONAME")


class CommandRunner:
    """Safely execute shell commands with proper error handling"""

    @staticmethod
    def run(
        command: str, check: bool = True, capture_output: bool = True
    ) -> subprocess.CompletedProcess:
        """Run shell command with error handling"""
        try:
            logger.info(f"Executing: {command}")
            result = subprocess.run(
                command, shell=True, check=check, capture_output=capture_output, text=True
            )
            if result.stdout:
                logger.debug(f"STDOUT: {result.stdout}")
            if result.stderr:
                logger.warning(f"STDERR: {result.stderr}")
            return result
        except subprocess.CalledProcessError as e:
            logger.error(f"Command failed: {command}")
            logger.error(f"Exit code: {e.returncode}")
            logger.error(f"STDERR: {e.stderr}")
            raise

    @staticmethod
    def run_with_retry(
        command: str, max_attempts: int = 3, delay: int = 5
    ) -> subprocess.CompletedProcess:
        """Run command with retry logic"""
        for attempt in range(max_attempts):
            try:
                return CommandRunner.run(command)
            except subprocess.CalledProcessError as e:
                if attempt == max_attempts - 1:
                    raise
                logger.warning(f"Attempt {attempt + 1} failed, retrying in {delay}s...")
                time.sleep(delay)


class FileUtils:
    """File system utilities"""

    @staticmethod
    def write_json(file_path: str, data: Dict) -> None:
        """Write data to JSON file"""
        with open(file_path, "w") as f:
            json.dump(data, f, indent=2)
        logger.info(f"Written JSON data to {file_path}")

    @staticmethod
    def read_json(file_path: str) -> Dict:
        """Read JSON file"""
        if not Path(file_path).exists():
            logger.warning(f"File not found: {file_path}")
            return {}

        with open(file_path, "r") as f:
            return json.load(f)

    @staticmethod
    def find_files(pattern: str, directory: str = ".") -> List[str]:
        """Find files matching pattern"""
        path = Path(directory)
        return [str(f) for f in path.rglob(pattern)]


class FrameworkDetector:
    """Framework detection utilities"""

    DETECTORS = {
        "node": ["package.json", "yarn.lock", "package-lock.json"],
        "python": ["requirements.txt", "pyproject.toml", "setup.py", "Pipfile"],
        "java": ["pom.xml", "build.gradle", "build.gradle.kts", "gradlew"],
        "go": ["go.mod", "go.sum"],
        "dotnet": ["*.csproj", "*.sln", "*.vbproj", "*.fsproj"],
    }

    @classmethod
    def detect(cls) -> str:
        """Detect framework based on project files"""
        logger.info("Detecting framework...")

        for framework, files in cls.DETECTORS.items():
            for file_pattern in files:
                if "*" in file_pattern:
                    # Handle glob patterns
                    matches = FileUtils.find_files(file_pattern)
                    if matches:
                        logger.info(f"Detected {framework} (found: {matches[0]})")
                        return framework
                else:
                    # Handle exact file names
                    if Path(file_pattern).exists():
                        logger.info(f"Detected {framework} (found: {file_pattern})")
                        return framework

        logger.warning("Could not detect framework")
        return "unknown"


class SecurityUtils:
    """Security scanning utilities"""

    @staticmethod
    def install_security_tools():
        """Install required security tools"""
        tools = {
            "semgrep": "pip install semgrep",
            "safety": "pip install safety",
            "bandit": "pip install bandit",
        }

        for tool, install_cmd in tools.items():
            try:
                CommandRunner.run(f"which {tool}", check=False)
                logger.info(f"{tool} already installed")
            except subprocess.CalledProcessError:
                logger.info(f"Installing {tool}...")
                CommandRunner.run(install_cmd)

    @staticmethod
    def parse_semgrep_results(results_file: str) -> Dict:
        """Parse Semgrep JSON results"""
        if not Path(results_file).exists():
            return {"high": 0, "medium": 0, "low": 0, "results": []}

        data = FileUtils.read_json(results_file)
        results = data.get("results", [])

        severity_count = {"high": 0, "medium": 0, "low": 0}

        for result in results:
            severity = result.get("extra", {}).get("severity", "UNKNOWN").lower()
            if severity == "error":
                severity_count["high"] += 1
            elif severity == "warning":
                severity_count["medium"] += 1
            elif severity == "info":
                severity_count["low"] += 1

        return {
            "high": severity_count["high"],
            "medium": severity_count["medium"],
            "low": severity_count["low"],
            "results": results,
        }


class DockerUtils:
    """Docker utilities"""

    @staticmethod
    def generate_dockerfile(framework: str, output_path: str = "Dockerfile") -> bool:
        """Generate Dockerfile for framework"""

        dockerfiles = {
            "node": """
                FROM node:18-alpine
                WORKDIR /app
                COPY package*.json ./
                RUN npm ci --only=production && npm cache clean --force
                COPY . .
                RUN addgroup -g 1001 -S nodejs && adduser -S nextjs -u 1001
                USER nextjs
                EXPOSE 3000
                CMD ["npm", "start"]
            """,
            "python": """
                FROM python:3.11-slim
                WORKDIR /app
                COPY requirements.txt .
                RUN pip install --no-cache-dir -r requirements.txt && \
                    adduser --disabled-password --gecos '' --uid 1001 appuser
                COPY . .
                USER appuser
                EXPOSE 8000
                CMD ["python", "app.py"]
            """,
            "java": """
                FROM openjdk:17-jre-slim
                WORKDIR /app
                COPY target/*.jar app.jar
                RUN addgroup --system --gid 1001 javagroup && \
                    adduser --system --uid 1001 --gid 1001 javauser
                USER javauser
                EXPOSE 8080
                CMD ["java", "-jar", "app.jar"]
            """,
            "go": """
                FROM golang:1.21-alpine AS builder
                WORKDIR /app
                COPY go.mod go.sum ./
                RUN go mod download
                COPY . .
                RUN CGO_ENABLED=0 GOOS=linux go build -a -installsuffix cgo -o main .

                FROM alpine:latest
                RUN apk --no-cache add ca-certificates && \
                    addgroup -S appgroup && adduser -S appuser -G appgroup
                WORKDIR /root/
                COPY --from=builder /app/main .
                USER appuser
                EXPOSE 8080
                CMD ["./main"]
            """,
            "dotnet": """
                FROM mcr.microsoft.com/dotnet/aspnet:8.0 AS base
                WORKDIR /app
                EXPOSE 80

                FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
                WORKDIR /src
                COPY *.csproj .
                RUN dotnet restore
                COPY . .
                RUN dotnet build -c Release -o /app/build

                FROM build AS publish
                RUN dotnet publish -c Release -o /app/publish

                FROM base AS final
                WORKDIR /app
                COPY --from=publish /app/publish .
                RUN adduser --disabled-password --gecos '' --uid 1001 dotnetuser
                USER dotnetuser
                ENTRYPOINT ["dotnet", "app.dll"]
            """,
        }

        if framework not in dockerfiles:
            logger.error(f"No Dockerfile template for framework: {framework}")
            return False

        try:
            with open(output_path, "w") as f:
                f.write(dockerfiles[framework])
            logger.info(f"Generated Dockerfile for {framework} at {output_path}")
            return True
        except Exception as e:
            logger.error(f"Failed to generate Dockerfile: {e}")
            return False

    @staticmethod
    def build_image(
        image_name: str, tag: str, dockerfile_path: str = "Dockerfile", build_args: Dict = None
    ) -> bool:
        """Build Docker image"""
        build_cmd = f"docker build -t {image_name}:{tag} -f {dockerfile_path}"

        if build_args:
            for key, value in build_args.items():
                build_cmd += f" --build-arg {key}={value}"

        build_cmd += " ."

        try:
            CommandRunner.run(build_cmd)
            logger.info(f"Successfully built image: {image_name}:{tag}")
            return True
        except subprocess.CalledProcessError:
            logger.error(f"Failed to build image: {image_name}:{tag}")
            return False


class NotificationSender:
    """Send notifications to various platforms"""

    @staticmethod
    def send_slack(
        webhook_url: str, message: str, status: str = "info", config: OrbConfig = None
    ) -> bool:
        """Send Slack notification"""
        colors = {
            "success": "#36a64f",
            "failure": "#ff0000",
            "warning": "#ffaa00",
            "info": "#0099cc",
        }

        config = config or OrbConfig()

        payload = {
            "attachments": [
                {
                    "color": colors.get(status, "#0099cc"),
                    "title": message,
                    "fields": [
                        {"title": "Project", "value": config.project_name, "short": True},
                        {"title": "Branch", "value": config.branch, "short": True},
                        {"title": "Build", "value": config.build_number, "short": True},
                        {"title": "Commit", "value": config.commit_sha, "short": True},
                    ],
                    "footer": "CircleCI Orb",
                    "ts": int(time.time()),
                }
            ]
        }

        try:
            response = requests.post(webhook_url, json=payload, timeout=10)
            response.raise_for_status()
            logger.info("Slack notification sent successfully")
            return True
        except Exception as e:
            logger.error(f"Failed to send Slack notification: {e}")
            return False


# Export main classes for easy importing
__all__ = [
    "OrbConfig",
    "CommandRunner",
    "FileUtils",
    "FrameworkDetector",
    "SecurityUtils",
    "DockerUtils",
    "NotificationSender",
    "logger",
]

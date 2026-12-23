#!/usr/bin/env python3
"""
Docker Builder for CircleCI Orb
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, "/tmp")

from orb_utils import CommandRunner, FileUtils, FrameworkDetector, OrbConfig, logger


class DockerBuilder:
    def __init__(self, config: OrbConfig):
        self.config = config

    def generate_dockerfile(self, framework: str, output_path: str) -> bool:
        """Generate optimized Dockerfile for framework"""

        dockerfiles = {
            "node": """
                # Multi-stage Node.js Dockerfile
                FROM node:18-alpine AS dependencies
                WORKDIR /app
                COPY package*.json ./
                RUN npm ci --only=production && npm cache clean --force

                FROM node:18-alpine AS build
                WORKDIR /app
                COPY package*.json ./
                RUN npm ci
                COPY . .
                RUN npm run build 2>/dev/null || echo "No build script found"

                FROM node:18-alpine AS runtime
                WORKDIR /app
                RUN addgroup -g 1001 -S nodejs && adduser -S nextjs -u 1001
                COPY --from=dependencies --chown=nextjs:nodejs /app/node_modules ./node_modules
                COPY --from=build --chown=nextjs:nodejs /app/dist ./dist 2>/dev/null || true
                COPY --from=build --chown=nextjs:nodejs /app/build ./build 2>/dev/null || true
                COPY --chown=nextjs:nodejs . .
                USER nextjs
                EXPOSE 3000
                HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
                CMD curl -f http://localhost:3000/health || exit 1
                CMD ["npm", "start"]
            """,
            "python": """
                # Multi-stage Python Dockerfile
                FROM python:3.11-slim AS base
                WORKDIR /app
                RUN apt-get update && apt-get install -y --no-install-recommends \
                    gcc \
                    && rm -rf /var/lib/apt/lists/*

                FROM base AS dependencies
                COPY requirements.txt .
                RUN pip install --no-cache-dir --user -r requirements.txt

                FROM base AS runtime
                RUN adduser --disabled-password --gecos '' --uid 1001 appuser
                COPY --from=dependencies /root/.local /home/appuser/.local
                COPY --chown=appuser:appuser . .
                USER appuser
                ENV PATH=/home/appuser/.local/bin:$PATH
                EXPOSE 8000
                HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
                CMD curl -f http://localhost:8000/health || exit 1
                CMD ["python", "app.py"]
            """,
            "java": """
                # Multi-stage Java Dockerfile
                FROM openjdk:17-jdk-slim AS build
                WORKDIR /app
                COPY pom.xml . 2>/dev/null || true
                COPY build.gradle* . 2>/dev/null || true
                COPY gradle/ gradle/ 2>/dev/null || true
                COPY gradlew . 2>/dev/null || true
                COPY src src/
                RUN if [ -f "pom.xml" ]; then \
                    apt-get update && apt-get install -y maven && \
                    mvn clean package -DskipTests; \
                    elif [ -f "build.gradle" ]; then \
                    ./gradlew build -x test; \
                    fi

                FROM openjdk:17-jre-slim AS runtime
                WORKDIR /app
                RUN addgroup --system --gid 1001 javagroup && \
                    adduser --system --uid 1001 --gid 1001 javauser
                COPY --from=build --chown=javauser:javagroup /app/target/*.jar app.jar 2>/dev/null || \
                    COPY --from=build --chown=javauser:javagroup /app/build/libs/*.jar app.jar
                USER javauser
                EXPOSE 8080
                HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
                CMD curl -f http://localhost:8080/health || exit 1
                CMD ["java", "-jar", "app.jar"]
            """,
            "go": """
                # Multi-stage Go Dockerfile
                FROM golang:1.21-alpine AS build
                WORKDIR /app
                RUN apk add --no-cache git
                COPY go.mod go.sum ./
                RUN go mod download
                COPY . .
                RUN CGO_ENABLED=0 GOOS=linux go build -a -installsuffix cgo -ldflags '-extldflags "-static"' -o main .

                FROM alpine:latest AS runtime
                RUN apk --no-cache add ca-certificates tzdata && \
                    addgroup -S appgroup && adduser -S appuser -G appgroup
                WORKDIR /home/appuser/
                COPY --from=build --chown=appuser:appgroup /app/main .
                USER appuser
                EXPOSE 8080
                HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
                CMD wget --no-verbose --tries=1 --spider http://localhost:8080/health || exit 1
                CMD ["./main"]
            """,
            "dotnet": """
                # Multi-stage .NET Dockerfile
                FROM mcr.microsoft.com/dotnet/aspnet:8.0 AS base
                WORKDIR /app
                EXPOSE 80
                EXPOSE 443

                FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
                WORKDIR /src
                COPY *.csproj .
                RUN dotnet restore
                COPY . .
                RUN dotnet build -c Release -o /app/build

                FROM build AS publish
                RUN dotnet publish -c Release -o /app/publish /p:UseAppHost=false

                FROM base AS final
                WORKDIR /app
                RUN adduser --disabled-password --gecos '' --uid 1001 dotnetuser
                COPY --from=publish --chown=dotnetuser:dotnetuser /app/publish .
                USER dotnetuser
                HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
                CMD curl -f http://localhost:80/health || exit 1
                ENTRYPOINT ["dotnet", "app.dll"]
            """,
        }

        if framework not in dockerfiles:
            logger.error(f"No Dockerfile template for framework: {framework}")
            return False

        try:
            with open(output_path, "w") as f:
                f.write(dockerfiles[framework])
            logger.info(f"Generated optimized Dockerfile for {framework} at {output_path}")
            return True
        except Exception as e:
            logger.error(f"Failed to generate Dockerfile: {e}")
            return False

    def build_image(
        self,
        image_name: str,
        tag: str,
        dockerfile_path: str,
        build_args: dict = None,
        multi_platform: bool = False,
        platforms: str = "linux/amd64,linux/arm64",
    ) -> bool:
        """Build Docker image with advanced options"""

        full_image_name = f"{image_name}:{tag}"

        # Prepare build command
        if multi_platform:
            # Setup buildx for multi-platform builds
            setup_commands = [
                "docker buildx create --use --name multiarch || true",
                "docker buildx inspect --bootstrap",
            ]

            for cmd in setup_commands:
                try:
                    CommandRunner.run(cmd)
                except Exception as e:
                    logger.warning(f"Buildx setup warning: {e}")

            build_cmd = f"docker buildx build --platform {platforms} -t {full_image_name}"
        else:
            build_cmd = f"docker build -t {full_image_name}"

        # Add dockerfile path
        build_cmd += f" -f {dockerfile_path}"

        # Add build arguments
        if build_args:
            for key, value in build_args.items():
                build_cmd += f" --build-arg {key}={value}"

        # Add context
        build_cmd += " ."

        # Add push for multi-platform (required)
        if multi_platform:
            build_cmd += " --push"

        try:
            logger.info(f"Building image: {full_image_name}")
            CommandRunner.run(build_cmd)

            if not multi_platform:
                # Tag as latest
                CommandRunner.run(f"docker tag {full_image_name} {image_name}:latest")

            logger.info(f"Successfully built image: {full_image_name}")
            return True

        except Exception as e:
            logger.error(f"Failed to build image: {e}")
            return False

    def assume_iam_role(self, role_arn: str) -> bool:
        """Assume IAM role for ECR access using AWS CLI"""
        try:
            logger.info(f"Assuming IAM role: {role_arn}")
            
            # Generate session name
            session_name = f"velocity-orb-docker-{os.getenv('CIRCLE_BUILD_NUM', 'local')}"
            
            # Assume the role using AWS CLI
            cmd = f"aws sts assume-role --role-arn {role_arn} --role-session-name {session_name} --output json"
            exit_code, response, stderr = CommandRunner.run_with_output(cmd)
            
            if exit_code != 0:
                logger.error(f"Failed to assume IAM role: {stderr}")
                return False
            
            # Parse JSON response and set environment variables
            import json
            credentials_data = json.loads(response)
            credentials = credentials_data['Credentials']
            
            os.environ['AWS_ACCESS_KEY_ID'] = credentials['AccessKeyId']
            os.environ['AWS_SECRET_ACCESS_KEY'] = credentials['SecretAccessKey']
            os.environ['AWS_SESSION_TOKEN'] = credentials['SessionToken']
            
            logger.info("Successfully assumed IAM role")
            return True
            
        except Exception as e:
            logger.error(f"Failed to assume IAM role: {e}")
            return False

    def authenticate_ecr(self, aws_account_id: str, aws_region: str) -> tuple[bool, str]:
        """Authenticate with ECR and return registry URL"""
        try:
            # Construct ECR registry URL
            registry_url = f"{aws_account_id}.dkr.ecr.{aws_region}.amazonaws.com"
            
            logger.info(f"Authenticating with ECR registry: {registry_url}")
            
            # Get ECR login token
            cmd = f"aws ecr get-login-password --region {aws_region}"
            exit_code, password, stderr = CommandRunner.run_with_output(cmd)
            
            if exit_code != 0:
                logger.error(f"Failed to get ECR login token: {stderr}")
                return False, registry_url
            
            # Docker login to ECR
            login_cmd = f"echo '{password.strip()}' | docker login --username AWS --password-stdin {registry_url}"
            exit_code, stdout, stderr = CommandRunner.run_with_output(login_cmd)
            
            if exit_code != 0:
                logger.error(f"Failed to login to ECR: {stderr}")
                return False, registry_url
            
            logger.info("Successfully authenticated with ECR")
            return True, registry_url
            
        except Exception as e:
            logger.error(f"ECR authentication failed: {e}")
            return False, ""

    def create_ecr_repository(self, repository_name: str, aws_region: str, lifecycle_policy: str = "") -> bool:
        """Create ECR repository if it doesn't exist"""
        try:
            logger.info(f"Checking if ECR repository exists: {repository_name}")
            
            # Check if repository exists
            check_cmd = f"aws ecr describe-repositories --repository-names {repository_name} --region {aws_region}"
            exit_code, _, _ = CommandRunner.run_with_output(check_cmd)
            
            if exit_code == 0:
                logger.info(f"ECR repository {repository_name} already exists")
                return True
            
            # Create repository
            logger.info(f"Creating ECR repository: {repository_name}")
            create_cmd = f"aws ecr create-repository --repository-name {repository_name} --region {aws_region}"
            exit_code, stdout, stderr = CommandRunner.run_with_output(create_cmd)
            
            if exit_code != 0:
                logger.error(f"Failed to create ECR repository: {stderr}")
                return False
            
            logger.info(f"Successfully created ECR repository: {repository_name}")
            
            # Apply lifecycle policy if provided
            if lifecycle_policy:
                logger.info("Applying ECR lifecycle policy...")
                policy_cmd = f"aws ecr put-lifecycle-policy --repository-name {repository_name} --region {aws_region} --lifecycle-policy-text '{lifecycle_policy}'"
                exit_code, _, stderr = CommandRunner.run_with_output(policy_cmd)
                
                if exit_code != 0:
                    logger.warning(f"Failed to apply lifecycle policy: {stderr}")
                else:
                    logger.info("Successfully applied ECR lifecycle policy")
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to create ECR repository: {e}")
            return False


def main():
    """Main Docker building logic"""
    import argparse

    parser = argparse.ArgumentParser(description="Build Docker images")
    parser.add_argument("--image-name", required=True, help="Docker image name")
    parser.add_argument("--image-tag", default="latest", help="Docker image tag")
    parser.add_argument("--registry", default="docker.io", help="Docker registry")
    parser.add_argument("--dockerfile-path", default="./Dockerfile", help="Path to Dockerfile")
    parser.add_argument("--auto-generate", action="store_true", help="Auto-generate Dockerfile")
    parser.add_argument("--framework", default="", help="Application framework")
    parser.add_argument("--build-args", default="", help="Build arguments (comma-separated)")
    parser.add_argument("--multi-platform", action="store_true", help="Multi-platform build")
    parser.add_argument("--platforms", default="linux/amd64,linux/arm64", help="Target platforms")
    
    # ECR-specific arguments
    parser.add_argument("--enable-ecr", action="store_true", help="Enable ECR authentication")
    parser.add_argument("--aws-account-id", default="", help="AWS Account ID for ECR")
    parser.add_argument("--aws-region", default="", help="AWS Region for ECR")
    parser.add_argument("--ecr-repository-name", default="", help="ECR repository name")
    parser.add_argument("--iam-role-arn", default="", help="IAM role ARN to assume")
    parser.add_argument("--create-repository", action="store_true", help="Create ECR repository if missing")
    parser.add_argument("--repository-lifecycle-policy", default="", help="ECR lifecycle policy JSON")

    # Also check environment variables for backward compatibility
    args = parser.parse_args()

    try:
        config = OrbConfig()
        builder = DockerBuilder(config)

        # Get parameters from args or environment
        image_name = args.image_name or os.getenv("IMAGE_NAME")
        image_tag = args.image_tag or os.getenv("IMAGE_TAG", config.commit_sha or "latest")
        registry = args.registry or os.getenv("REGISTRY", "docker.io")
        dockerfile_path = args.dockerfile_path or os.getenv("DOCKERFILE_PATH", "./Dockerfile")
        auto_generate = args.auto_generate or os.getenv("AUTO_GENERATE", "false").lower() == "true"
        framework = args.framework or os.getenv("FRAMEWORK", "")
        build_args_str = args.build_args or os.getenv("BUILD_ARGS", "")
        multi_platform = (
            args.multi_platform or os.getenv("MULTI_PLATFORM", "false").lower() == "true"
        )
        platforms = args.platforms or os.getenv("PLATFORMS", "linux/amd64,linux/arm64")
        
        # ECR-specific parameters
        enable_ecr = args.enable_ecr or os.getenv("ENABLE_ECR", "false").lower() == "true"
        aws_account_id = args.aws_account_id or os.getenv("AWS_ACCOUNT_ID", "")
        aws_region = args.aws_region or os.getenv("AWS_REGION", "")
        ecr_repository_name = args.ecr_repository_name or os.getenv("ECR_REPOSITORY_NAME", "") or image_name
        iam_role_arn = args.iam_role_arn or os.getenv("IAM_ROLE_ARN", "")
        create_repository = args.create_repository or os.getenv("CREATE_REPOSITORY", "true").lower() == "true"
        repository_lifecycle_policy = args.repository_lifecycle_policy or os.getenv("REPOSITORY_LIFECYCLE_POLICY", "")

        if not image_name:
            logger.error("IMAGE_NAME is required")
            return 1

        # Handle ECR authentication if enabled
        if enable_ecr:
            if not aws_account_id or not aws_region:
                logger.error("AWS_ACCOUNT_ID and AWS_REGION are required when ENABLE_ECR is true")
                return 1
            
            # Assume IAM role if specified
            if iam_role_arn:
                if not builder.assume_iam_role(iam_role_arn):
                    return 1
            
            # Authenticate with ECR
            auth_success, ecr_registry_url = builder.authenticate_ecr(aws_account_id, aws_region)
            if not auth_success:
                return 1
            
            # Create ECR repository if requested
            if create_repository:
                if not builder.create_ecr_repository(ecr_repository_name, aws_region, repository_lifecycle_policy):
                    logger.warning("Failed to create ECR repository, continuing...")
            
            # Override registry with ECR URL
            registry = ecr_registry_url
            logger.info(f"Using ECR registry: {registry}")

        # Add registry prefix if not present
        if registry and registry != "docker.io" and "/" not in image_name:
            full_image_name = f"{registry}/{image_name}"
        else:
            full_image_name = image_name

        # Detect framework if not provided
        if not framework:
            framework = FrameworkDetector.detect()

        logger.info(f"Building Docker image for {framework} project")
        logger.info(f"Image: {full_image_name}:{image_tag}")

        # Auto-generate Dockerfile if requested and missing
        if auto_generate and not Path(dockerfile_path).exists():
            logger.info("Auto-generating Dockerfile...")
            if not builder.generate_dockerfile(framework, dockerfile_path):
                return 1

        # Check if Dockerfile exists
        if not Path(dockerfile_path).exists():
            logger.error(f"Dockerfile not found at {dockerfile_path}")
            return 1

        # Parse build arguments
        build_args = {}
        if build_args_str:
            for arg in build_args_str.split(","):
                if "=" in arg:
                    key, value = arg.split("=", 1)
                    build_args[key.strip()] = value.strip()

        # Build image
        success = builder.build_image(
            full_image_name, image_tag, dockerfile_path, build_args, multi_platform, platforms
        )

        if success:
            # Set environment variables for subsequent steps
            with open(os.environ.get("BASH_ENV", "/dev/null"), "a") as f:
                f.write(f"export DOCKER_IMAGE_FULL={full_image_name}:{image_tag}\n")
                f.write(f"export DOCKER_IMAGE_LATEST={full_image_name}:latest\n")

            print(f"DOCKER_IMAGE_BUILT={full_image_name}:{image_tag}")
            return 0
        else:
            return 1

    except Exception as e:
        logger.error(f"Docker build failed: {e}")
        return 1


if __name__ == "__main__":
    EXIT_CODE = main()
    sys.exit(EXIT_CODE)

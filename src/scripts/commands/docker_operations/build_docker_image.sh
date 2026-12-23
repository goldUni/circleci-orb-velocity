#!/bin/bash
set -e

echo "Building Docker image..."

# Get parameters from environment variables (set by CircleCI command)
echo "Docker operation: $OPERATION"
echo "Image: $IMAGE_NAME:$IMAGE_TAG"
echo "Dockerfile: $DOCKERFILE_PATH"

# Debug: Check if Python scripts directory exists
echo "Debug: Checking for Python scripts directory..."
echo "CIRCLE_WORKING_DIRECTORY: ${CIRCLE_WORKING_DIRECTORY}"
echo "Current directory: $(pwd)"
ls -la ${CIRCLE_WORKING_DIRECTORY}/src/ || echo "src directory not found"
ls -la ${CIRCLE_WORKING_DIRECTORY}/src/python-scripts/ || echo "python-scripts directory not found"

echo "Calling Docker builder Python script..."

# Call the Python script (extracted by setup_orb_environment)
python3 ${CIRCLE_WORKING_DIRECTORY}/src/python-scripts/docker_builder.py \
    --image-name "$IMAGE_NAME" \
    --image-tag "$IMAGE_TAG" \
    --dockerfile-path "$DOCKERFILE_PATH" \
    --registry "$REGISTRY_URL" \
    ${MULTI_PLATFORM:+--multi-platform} \
    ${BUILD_ARGS:+--build-args "$BUILD_ARGS"} \
    ${ENABLE_ECR:+--enable-ecr} \
    ${AWS_ACCOUNT_ID:+--aws-account-id "$AWS_ACCOUNT_ID"} \
    ${AWS_REGION:+--aws-region "$AWS_REGION"} \
    ${ECR_REPOSITORY_NAME:+--ecr-repository-name "$ECR_REPOSITORY_NAME"} \
    ${IAM_ROLE_ARN:+--iam-role-arn "$IAM_ROLE_ARN"} \
    ${CREATE_REPOSITORY:+--create-repository} \
    ${REPOSITORY_LIFECYCLE_POLICY:+--repository-lifecycle-policy "$REPOSITORY_LIFECYCLE_POLICY"}

echo "✓ Docker operation completed"
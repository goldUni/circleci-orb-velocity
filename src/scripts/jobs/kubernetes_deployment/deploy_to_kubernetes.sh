#!/bin/bash
set -e

# shellcheck disable=SC2050

echo "Deploying to Kubernetes cluster..."
echo "Cluster context: << parameters.cluster_context >>"
echo "Namespace: << parameters.namespace >>"
echo "Docker image: << parameters.docker_image >>"
echo "Replicas: << parameters.replicas >>"

# Set kubectl context if specified
# shellcheck disable=SC2157
if [ -n "<< parameters.cluster_context >>" ]; then
    echo "Setting kubectl context to << parameters.cluster_context >>"
    kubectl config use-context "<< parameters.cluster_context >>"
fi

# Create namespace if it doesn't exist
kubectl create namespace "<< parameters.namespace >>" --dry-run=client -o yaml | kubectl apply -f -

# Apply deployment manifest
if [ -f "<< parameters.deployment_file >>" ]; then
    echo "Applying deployment manifest: << parameters.deployment_file >>"
    kubectl apply -f "<< parameters.deployment_file >>" -n "<< parameters.namespace >>"
else
    echo "Deployment file not found: << parameters.deployment_file >>"
    exit 1
fi

# Apply service manifest
if [ -f "<< parameters.service_file >>" ]; then
    echo "Applying service manifest: << parameters.service_file >>"
    kubectl apply -f "<< parameters.service_file >>" -n "<< parameters.namespace >>"
else
    echo "Service file not found: << parameters.service_file >>"
    exit 1
fi

# Apply ingress manifest if enabled
# shellcheck disable=SC2050
if [ "<< parameters.enable_ingress >>" = "true" ]; then
    if [ -f "<< parameters.ingress_file >>" ]; then
        echo "Applying ingress manifest: << parameters.ingress_file >>"
        kubectl apply -f "<< parameters.ingress_file >>" -n "<< parameters.namespace >>"
    else
        echo "Ingress file not found: << parameters.ingress_file >>"
        exit 1
    fi
fi

# Wait for deployment rollout
echo "Waiting for deployment rollout to complete..."
kubectl rollout status deployment --timeout=5m -n "<< parameters.namespace >>"

# Show deployment status
echo "Deployment status:"
kubectl get deployments -n "<< parameters.namespace >>"
kubectl get pods -n "<< parameters.namespace >>"
kubectl get services -n "<< parameters.namespace >>"

echo "Kubernetes deployment completed successfully"
#!/bin/bash
# Deploy FOG services to k3s
# This script deploys the runnable fog pipeline including analytics and alerting

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
K3S_MINIMAL_DIR="$PROJECT_ROOT/kubernetes/k3s-minimal"
NAMESPACE="fog-system"

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}  FOG System - k3s Deployment${NC}"
echo -e "${BLUE}  6 pods (hardware ESP32 publishers):${NC}"
echo -e "${BLUE}    - mosquitto (MQTT broker)${NC}"
echo -e "${BLUE}    - data-collector${NC}"
echo -e "${BLUE}    - preprocessor${NC}"
echo -e "${BLUE}    - cloud-forwarder${NC}"
echo -e "${BLUE}    - ml-inference${NC}"
echo -e "${BLUE}========================================${NC}"
echo ""

# Check kubectl
if ! command -v kubectl &> /dev/null; then
    echo -e "${RED}Error: kubectl not found${NC}"
    exit 1
fi

# Check k3s cluster
if ! kubectl cluster-info &> /dev/null; then
    echo -e "${RED}Error: Cannot connect to k3s cluster${NC}"
    exit 1
fi

echo -e "${YELLOW}Step 1: Building Docker images...${NC}"
echo -e "${BLUE}Image 1: fog-data-collector${NC}"
docker build -f "$PROJECT_ROOT/services/data-collector/Dockerfile" -t fog-data-collector:latest "$PROJECT_ROOT/services/data-collector"

echo -e "${BLUE}Image 2: fog-preprocessor${NC}"
docker build -f "$PROJECT_ROOT/services/preprocessor/Dockerfile" -t fog-preprocessor:latest "$PROJECT_ROOT/services/preprocessor"

echo -e "${BLUE}Image 3: fog-cloud-forwarder${NC}"
docker build -f "$PROJECT_ROOT/services/cloud-forwarder/Dockerfile" -t fog-cloud-forwarder:latest "$PROJECT_ROOT/services/cloud-forwarder"

echo -e "${BLUE}Image 4: fog-ml-inference${NC}"
docker build -f "$PROJECT_ROOT/services/ml-inference/Dockerfile" -t fog-ml-inference:latest "$PROJECT_ROOT"

echo -e "${GREEN}✓ Images built${NC}"
echo ""

echo -e "${YELLOW}Step 2: Deploying to k3s...${NC}"
kubectl apply -f "$K3S_MINIMAL_DIR/00-namespace.yaml"
sleep 2

# Ensure simulator resources are removed for hardware-only operation.
kubectl delete deployment esp32-simulator-1 esp32-simulator-2 -n ${NAMESPACE} --ignore-not-found=true
kubectl delete configmap esp32-simulator-1-config esp32-simulator-2-config -n ${NAMESPACE} --ignore-not-found=true

kubectl apply -f "$K3S_MINIMAL_DIR/01-mosquitto-configmap.yaml"
kubectl apply -f "$K3S_MINIMAL_DIR/01-data-collector-configmap.yaml"
kubectl apply -f "$K3S_MINIMAL_DIR/01-preprocessor-configmap.yaml"
kubectl apply -f "$K3S_MINIMAL_DIR/01-cloud-forwarder-configmap.yaml"
kubectl apply -f "$K3S_MINIMAL_DIR/01-ml-inference-configmap.yaml"

kubectl apply -f "$K3S_MINIMAL_DIR/02-mosquitto.yaml"
sleep 3

kubectl apply -f "$K3S_MINIMAL_DIR/03-data-collector.yaml"
sleep 2

kubectl apply -f "$K3S_MINIMAL_DIR/04-preprocessor.yaml"
sleep 2

kubectl apply -f "$K3S_MINIMAL_DIR/05-cloud-forwarder.yaml"
sleep 2

kubectl apply -f "$K3S_MINIMAL_DIR/08-ml-inference.yaml"
sleep 2

echo -e "${GREEN}✓ Services deployed${NC}"
echo ""

echo -e "${YELLOW}Step 3: Waiting for pods to be ready...${NC}"
kubectl wait --for=condition=available --timeout=60s deployment/mosquitto -n ${NAMESPACE} || true
kubectl wait --for=condition=available --timeout=60s deployment/data-collector -n ${NAMESPACE} || true
kubectl wait --for=condition=available --timeout=60s deployment/preprocessor -n ${NAMESPACE} || true
kubectl wait --for=condition=available --timeout=60s deployment/cloud-forwarder -n ${NAMESPACE} || true
kubectl wait --for=condition=available --timeout=60s deployment/ml-inference -n ${NAMESPACE} || true

sleep 3

echo -e "${BLUE}--- Current Pods ---${NC}"
kubectl get pods -n ${NAMESPACE}

echo ""
echo -e "${BLUE}--- Services ---${NC}"
kubectl get svc -n ${NAMESPACE}

echo ""
echo -e "${GREEN}✓ Deployment complete!${NC}"
echo ""
echo -e "${YELLOW}Useful commands:${NC}"
echo "  kubectl logs -f deployment/mosquitto -n ${NAMESPACE}"
echo "  kubectl logs -f deployment/data-collector -n ${NAMESPACE}"
echo "  kubectl logs -f deployment/preprocessor -n ${NAMESPACE}"
echo "  kubectl logs -f deployment/cloud-forwarder -n ${NAMESPACE}"
echo "  kubectl logs -f deployment/ml-inference -n ${NAMESPACE}"
echo ""
echo "  kubectl port-forward svc/mosquitto 1883:1883 -n ${NAMESPACE}"
echo "  kubectl port-forward svc/data-collector 5000:5000 -n ${NAMESPACE}"
echo "  kubectl port-forward svc/preprocessor 5001:5001 -n ${NAMESPACE}"
echo "  kubectl port-forward svc/cloud-forwarder 5004:5004 -n ${NAMESPACE}"
echo "  kubectl port-forward svc/ml-inference 5002:5002 -n ${NAMESPACE}"
echo "  kubectl port-forward svc/alert-manager 5003:5003 -n ${NAMESPACE}"

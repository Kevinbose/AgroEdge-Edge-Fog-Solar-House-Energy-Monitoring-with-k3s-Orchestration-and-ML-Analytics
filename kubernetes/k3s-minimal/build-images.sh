#!/bin/bash
# Build Docker images for k3s deployment

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}  Building Docker Images for k3s${NC}"
echo -e "${BLUE}========================================${NC}"
echo ""

# Check Docker
if ! command -v docker &> /dev/null; then
    echo -e "${RED}Error: Docker not found${NC}"
    exit 1
fi

echo -e "${YELLOW}Building images...${NC}"
echo ""

echo -e "${BLUE}1. fog-data-collector${NC}"
docker build \
  -f "$PROJECT_ROOT/services/data-collector/Dockerfile" \
  -t fog-data-collector:latest \
  "$PROJECT_ROOT/services/data-collector"

echo -e "${BLUE}2. fog-preprocessor${NC}"
docker build \
  -f "$PROJECT_ROOT/services/preprocessor/Dockerfile" \
  -t fog-preprocessor:latest \
  "$PROJECT_ROOT/services/preprocessor"

echo -e "${BLUE}3. fog-cloud-forwarder${NC}"
docker build \
  -f "$PROJECT_ROOT/services/cloud-forwarder/Dockerfile" \
  -t fog-cloud-forwarder:latest \
  "$PROJECT_ROOT/services/cloud-forwarder"

echo -e "${BLUE}4. fog-ml-inference${NC}"
docker build \
  -f "$PROJECT_ROOT/services/ml-inference/Dockerfile" \
  -t fog-ml-inference:latest \
  "$PROJECT_ROOT"

echo ""
echo -e "${GREEN}✓ All images built successfully!${NC}"
echo ""
echo -e "${YELLOW}Images:${NC}"
docker images | grep fog-

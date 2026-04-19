#!/bin/bash
# Delete FOG services from k3s

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

NAMESPACE="fog-system"

echo -e "${RED}Warning: This will delete all FOG services from k3s${NC}"
echo -e "${YELLOW}Type 'yes' to confirm: ${NC}"
read -r confirmation

if [ "$confirmation" != "yes" ]; then
    echo -e "${YELLOW}Cancelled${NC}"
    exit 0
fi

echo -e "${YELLOW}Deleting namespace ${NAMESPACE}...${NC}"
kubectl delete namespace ${NAMESPACE} --ignore-not-found=true

echo -e "${GREEN}✓ Deleted${NC}"

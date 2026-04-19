#!/bin/bash

# ESP32 Hardware Integration - Kubernetes Setup & Verification Script
# Run this after ESP32s are configured to remove simulators and verify setup

set -e

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}"
echo "╔════════════════════════════════════════════════════════╗"
echo "║   ESP32 Hardware Integration Verification Script      ║"
echo "╚════════════════════════════════════════════════════════╝"
echo -e "${NC}"

# Function to print status
print_status() {
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✓ $1${NC}"
    else
        echo -e "${RED}✗ $1${NC}"
    fi
}

print_info() {
    echo -e "${BLUE}ℹ $1${NC}"
}

# Check prerequisites
echo ""
echo -e "${YELLOW}Step 1: Checking Prerequisites...${NC}"

# Check kubectl
kubectl version --client > /dev/null 2>&1
print_status "kubectl installed"

# Check fog-system namespace exists
kubectl get namespace fog-system > /dev/null 2>&1
print_status "fog-system namespace exists"

# Check if mosquitto is running
kubectl get pod -n fog-system -l app=mosquitto > /dev/null 2>&1
print_status "Mosquitto MQTT broker running"

# Remove Simulator Pods
echo ""
echo -e "${YELLOW}Step 2: Removing ESP32 Simulator Pods...${NC}"

# Check if simulators exist before deleting
if kubectl get deployment -n fog-system -l app in (esp32-simulator-1,esp32-simulator-2) 2>/dev/null | grep -q "esp32"; then
    echo "Removing ESP32 simulator deployments..."
    kubectl delete deployment esp32-simulator-1 -n fog-system 2>/dev/null || true
    kubectl delete deployment esp32-simulator-2 -n fog-system 2>/dev/null || true
    kubectl delete configmap esp32-simulator-1-config -n fog-system 2>/dev/null || true
    kubectl delete configmap esp32-simulator-2-config -n fog-system 2>/dev/null || true
    print_status "Removed simulator pods"
    sleep 3
else
    echo -e "${GREEN}ℹ Simulator pods already removed${NC}"
fi

# Restart FOG System
echo ""
echo -e "${YELLOW}Step 3: Restarting FOG System Services...${NC}"

print_info "Scaling deployments to start (replicas=1)..."
kubectl scale deployment -n fog-system cloud-forwarder data-collector ml-inference preprocessor mosquitto --replicas=1 2>/dev/null || true

# Wait for pods to start
echo "Waiting for pods to initialize..."
sleep 10

# Check pod status
echo ""
echo -e "${YELLOW}Step 4: Verifying Pod Status...${NC}"

kubectl get pods -n fog-system

# Count running pods
RUNNING_PODS=$(kubectl get pods -n fog-system --no-headers 2>/dev/null | grep -c "Running" || echo "0")

echo ""
print_info "Running pods: $RUNNING_PODS/5"

if [ "$RUNNING_PODS" -ge 5 ]; then
    echo -e "${GREEN}✓ All services running${NC}"
else
    echo -e "${YELLOW}⚠ Some services still starting...${NC}"
fi

# Test MQTT Connection
echo ""
echo -e "${YELLOW}Step 5: Testing MQTT Configuration...${NC}"

MOSQUITTO_IP=$(kubectl get pod -n fog-system -l app=mosquitto -o jsonpath='{.items[0].status.podIP}' 2>/dev/null)
print_info "Mosquitto Pod IP: $MOSQUITTO_IP"

# Check if port forwarding info
print_info "To connect ESP32s locally, use: kubectl port-forward svc/mosquitto -n fog-system 1883:1883"

# Display Connection Info
echo ""
echo -e "${YELLOW}Step 6: ESP32 Configuration Summary...${NC}"

echo -e "${GREEN}"
cat << EOF

╔══════════════════════════════════════════════════════════╗
║              ESP32 MQTT Connection Settings             ║
╚══════════════════════════════════════════════════════════╝

MQTT Broker Details:
  • In-cluster address: mosquitto.fog-system.svc.cluster.local:1883
  • Kubernetes service: mosquitto:1883
  • For local access (port-forward):
    kubectl port-forward svc/mosquitto -n fog-system 1883:1883
    Then connect to: 127.0.0.1:1883 or localhost:1883

MQTT Topics Configured:
  • ESP32-1 (Solar):    sensors/esp32-1/pv_power
  • ESP32-2 (Load):     sensors/esp32-2/load_power

Expected Data Format:
  {
    "device_id": "esp32-1",
    "pv_power": 100.50,
    "timestamp": "2014-12-11T12:30:00+00:00",
    "data_type": "NORMAL"
  }

Data Send Cycles:
  • ESP32-1 (Solar): Every 60 seconds
  • ESP32-2 (Load):  Every 120 seconds

Button Functionality:
  • Press GPIO35 button to toggle NORMAL ↔ ANOMALY

┌──────────────────────────────────────────────────────────┐
│               VERIFICATION COMMANDS                      │
└──────────────────────────────────────────────────────────┘

1. Monitor Data Collector (check incoming MQTT messages):
   kubectl logs deployment/data-collector -n fog-system -f --tail=30

2. Monitor ML Inference (check predictions):
   kubectl logs deployment/ml-inference -n fog-system -f --tail=20

3. Monitor Cloud Forwarder (check S3 uploads):
   kubectl logs deployment/cloud-forwarder -n fog-system -f --tail=20

4. Subscribe to All MQTT Topics:
   kubectl port-forward svc/mosquitto -n fog-system 1883:1883 &
   mosquitto_sub -h 127.0.0.1 -t "sensors/#" -v

5. Check System Status:
   kubectl get pods -n fog-system
   kubectl get svc -n fog-system

┌──────────────────────────────────────────────────────────┐
│                  NEXT STEPS                              │
└──────────────────────────────────────────────────────────┘

1. Verify ESP32 devices are connected via WiFi
2. Watch Serial Monitor on Arduino IDE for status messages
3. Monitor Real-Time Logs:
   - Data Collector: Incoming MQTT messages
   - ML Inference: Anomaly detection & predictions
   - Cloud Forwarder: S3 storage activity

4. Test Manual Operations:
   - Press button on ESP32-1 to toggle solar data
   - Press button on ESP32-2 to toggle load data
   - Watch logs for "ANOMALY" messages

5. Monitor S3 Uploads:
   aws s3 ls s3://fog-goated-ani/raw/sensor_data/ --recursive

EOF
echo -e "${NC}"

# Final summary
echo ""
echo -e "${YELLOW}Step 7: System Summary...${NC}"

SYSTEM_READY=true

# Check all critical deployments
CRITICAL_SERVICES=("data-collector" "ml-inference" "cloud-forwarder" "preprocessor" "mosquitto")

for service in "${CRITICAL_SERVICES[@]}"; do
    STATUS=$(kubectl get deployment $service -n fog-system -o jsonpath='{.status.readyReplicas}' 2>/dev/null)
    if [ "$STATUS" == "1" ]; then
        echo -e "${GREEN}✓ $service${NC}"
    else
        echo -e "${YELLOW}⚠ $service (starting)${NC}"
        SYSTEM_READY=false
    fi
done

echo ""
if [ "$SYSTEM_READY" = true ]; then
    echo -e "${GREEN}═══════════════════════════════════════════════════════${NC}"
    echo -e "${GREEN}✓ System is ready for ESP32 hardware connection!${NC}"
    echo -e "${GREEN}═══════════════════════════════════════════════════════${NC}"
else
    echo -e "${YELLOW}═══════════════════════════════════════════════════════${NC}"
    echo -e "${YELLOW}⚠ System is initializing. Check status in 30 seconds.${NC}"
    echo -e "${YELLOW}═══════════════════════════════════════════════════════${NC}"
fi

echo ""
echo -e "${BLUE}For detailed help, see: ESP32_SETUP/README.md${NC}"
echo ""

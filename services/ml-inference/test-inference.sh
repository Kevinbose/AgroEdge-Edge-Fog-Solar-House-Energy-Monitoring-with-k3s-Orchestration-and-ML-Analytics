#!/bin/bash
# Test script for ML Inference Service
# Sends sample data to the inference service and displays results

set -e

# Configuration
SERVICE_URL="${1:-http://localhost:5002}"
NUM_SAMPLES="${2:-5}"
DELAY_SECONDS="${3:-2}"

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${BLUE}═══════════════════════════════════════════════════════════════${NC}"
echo -e "${BLUE}ML Inference Service Test Script${NC}"
echo -e "${BLUE}═══════════════════════════════════════════════════════════════${NC}"
echo "Service URL: $SERVICE_URL"
echo "Number of samples: $NUM_SAMPLES"
echo "Delay between samples: $DELAY_SECONDS seconds"
echo ""

# Check if service is accessible
echo -e "${YELLOW}[1/3] Checking service health...${NC}"
if ! health_response=$(curl -s -w "\n%{http_code}" "$SERVICE_URL/health"); then
    echo -e "${RED}✗ Service is not accessible at $SERVICE_URL${NC}"
    echo "Make sure the service is running:"
    echo "  kubectl port-forward -n fog-system svc/ml-inference 5002:5002"
    exit 1
fi

http_code=$(echo "$health_response" | tail -n 1)
if [ "$http_code" = "200" ]; then
    echo -e "${GREEN}✓ Service is healthy${NC}"
    echo "$health_response" | head -n -1 | python3 -m json.tool
else
    echo -e "${RED}✗ Service returned HTTP $http_code${NC}"
    exit 1
fi

echo ""

# Get model information
echo -e "${YELLOW}[2/3] Fetching model information...${NC}"
if ! models_response=$(curl -s -w "\n%{http_code}" "$SERVICE_URL/models"); then
    echo -e "${RED}✗ Failed to fetch models${NC}"
    exit 1
fi

http_code=$(echo "$models_response" | tail -n 1)
if [ "$http_code" = "200" ]; then
    echo -e "${GREEN}✓ Models information retrieved${NC}"
    echo "$models_response" | head -n -1 | python3 -m json.tool
else
    echo -e "${RED}✗ Failed to fetch models (HTTP $http_code)${NC}"
fi

echo ""

# Send test samples
echo -e "${YELLOW}[3/3] Sending $NUM_SAMPLES test samples...${NC}"
echo ""

for i in $(seq 1 "$NUM_SAMPLES"); do
    # Generate sample data with realistic power values
    PV_POWER=$(awk -v seed="$i" "BEGIN {srand(seed); printf \"%.1f\", 1000 + rand() * 2000}")
    LOAD_POWER=$(awk -v seed="$((i+100))" "BEGIN {srand(seed); printf \"%.1f\", 1000 + rand() * 1500}")
    TEMPERATURE=$(awk -v seed="$((i+200))" "BEGIN {srand(seed); printf \"%.1f\", 20 + rand() * 15}")
    TIMESTAMP=$(date -u +%Y-%m-%dT%H:%M:%SZ)
    
    # Create JSON payload
    PAYLOAD=$(cat <<EOF
{
  "timestamp": "$TIMESTAMP",
  "sensors": {
    "pv_power": $PV_POWER,
    "load_power": $LOAD_POWER,
    "solar_power": $PV_POWER
  },
  "processed": {
    "temperature": $TEMPERATURE,
    "humidity": 65.0
  }
}
EOF
)
    
    echo -e "${BLUE}Sample $i/$NUM_SAMPLES${NC}"
    echo "Payload:"
    echo "$PAYLOAD" | python3 -m json.tool | sed 's/^/  /'
    echo ""
    
    # Send request
    if response=$(curl -s -w "\n%{http_code}" -X POST "$SERVICE_URL/predict" \
        -H "Content-Type: application/json" \
        -d "$PAYLOAD"); then
        
        http_code=$(echo "$response" | tail -n 1)
        response_body=$(echo "$response" | head -n -1)
        
        if [ "$http_code" = "200" ]; then
            echo -e "${GREEN}✓ Prediction processed (HTTP $http_code)${NC}"
        else
            echo -e "${YELLOW}⚠ HTTP $http_code${NC}"
        fi
        echo "Response: $response_body" | python3 -m json.tool 2>/dev/null || echo "Response: $response_body"
    else
        echo -e "${RED}✗ Failed to send prediction${NC}"
    fi
    
    echo ""
    
    # Wait before next sample
    if [ "$i" -lt "$NUM_SAMPLES" ]; then
        echo "Waiting $DELAY_SECONDS seconds before next sample..."
        sleep "$DELAY_SECONDS"
        echo ""
    fi
done

echo -e "${BLUE}═══════════════════════════════════════════════════════════════${NC}"
echo -e "${GREEN}✓ Test completed!${NC}"
echo -e "${BLUE}═══════════════════════════════════════════════════════════════${NC}"
echo ""
echo "To view logs from the ML inference pod:"
echo "  kubectl logs -f -n fog-system deployment/ml-inference"
echo ""
echo "To search for prediction logs:"
echo "  kubectl logs -n fog-system deployment/ml-inference | grep 'ANOMALY\|FORECAST'"
echo ""

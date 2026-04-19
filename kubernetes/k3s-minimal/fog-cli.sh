#!/bin/bash
# FOG System Kubernetes Quick Reference Guide
# All commands to build, deploy, monitor, and test the FOG system

set -e

# Colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
K3S_DIR="$SCRIPT_DIR/kubernetes/k3s-minimal"
NAMESPACE="fog-system"

# Display help
show_help() {
    cat << EOF
${BLUE}╔════════════════════════════════════════════════════════════════╗${NC}
${BLUE}║          FOG SYSTEM - KUBERNETES OPERATIONS GUIDE              ║${NC}
${BLUE}╚════════════════════════════════════════════════════════════════╝${NC}

${YELLOW}USAGE:${NC}
  $0 [command] [options]

${YELLOW}COMMANDS:${NC}

  ${GREEN}build${NC}              Build all Docker images
  ${GREEN}deploy${NC}             Deploy FOG system to k3s
  ${GREEN}delete${NC}             Delete FOG deployment
  ${GREEN}status${NC}             Check deployment status
  
  ${GREEN}logs [service]${NC}     View logs from a service
  ${GREEN}port-forward${NC}       Start port forwarding for all services
  
  ${GREEN}test-ml${NC}            Test ML inference service
  ${GREEN}test-data${NC}         Test data flow
  
  ${GREEN}health-check${NC}       Health check all pods
  ${GREEN}restart [service]${NC}  Restart a specific service
  
  ${GREEN}help${NC}               Show this help message

${YELLOW}SERVICES:${NC}
  • mosquitto          (MQTT broker)
  • data-collector     (Sensor aggregation)
  • preprocessor       (Data cleaning)
  • ml-inference       (ML predictions)
  • alert-manager      (Alert management)
  • cloud-forwarder    (AWS integration)
  • esp32-simulator-1  (Environmental data)
  • esp32-simulator-2  (Energy data)

${YELLOW}EXAMPLES:${NC}
  $0 build
  $0 deploy
  $0 status
  $0 logs ml-inference
  $0 logs cloud-forwarder
  $0 test-ml
  $0 health-check
  $0 port-forward

${YELLOW}MONITORING:${NC}
  View predictions:
    kubectl logs -f deployment/ml-inference -n fog-system | grep -E "ANOMALY|FORECAST"
  
  View S3 pushes:
    kubectl logs -f deployment/cloud-forwarder -n fog-system | grep -i "s3\|flush"
  
  View pod status:
    kubectl get pods -n fog-system -o wide

${BLUE}────────────────────────────────────────────────────────────────${NC}
EOF
}

# Build images
build_images() {
    echo -e "${BLUE}Building Docker images...${NC}"
    "$K3S_DIR/build-images.sh"
    echo -e "${GREEN}✓ Images built${NC}"
}

# Deploy system
deploy_system() {
    echo -e "${BLUE}Deploying FOG system to Kubernetes...${NC}"
    "$K3S_DIR/deploy-k3s.sh"
    echo -e "${GREEN}✓ Deployment complete${NC}"
}

# Delete system
delete_system() {
    echo -e "${RED}Deleting FOG system from Kubernetes...${NC}"
    "$K3S_DIR/delete-k3s.sh"
    echo -e "${GREEN}✓ Deletion complete${NC}"
}

# Check status
check_status() {
    echo -e "${BLUE}Checking FOG system status...${NC}"
    "$K3S_DIR/status.sh"
}

# View logs
view_logs() {
    local service="$1"
    
    if [ -z "$service" ]; then
        echo -e "${YELLOW}Available services:${NC}"
        echo "  mosquitto"
        echo "  data-collector"
        echo "  preprocessor"
        echo "  ml-inference"
        echo "  alert-manager"
        echo "  cloud-forwarder"
        echo "  esp32-simulator-1"
        echo "  esp32-simulator-2"
        echo ""
        echo "Usage: $0 logs [service]"
        return
    fi
    
    kubectl logs -f deployment/$service -n $NAMESPACE
}

# Port forward
start_port_forward() {
    echo -e "${BLUE}Starting port forwarding for all services...${NC}"
    echo -e "${YELLOW}Press Ctrl+C to stop port forwarding${NC}"
    echo ""
    
    echo -e "${GREEN}Services:${NC}"
    echo "  mosquitto:1883            → localhost:1883"
    echo "  data-collector:5000       → localhost:5000"
    echo "  preprocessor:5001         → localhost:5001"
    echo "  ml-inference:5002         → localhost:5002"
    echo "  alert-manager:5003        → localhost:5003"
    echo "  cloud-forwarder:5004      → localhost:5004"
    echo ""
    
    # Start port forwarding in background
    kubectl port-forward svc/mosquitto 1883:1883 -n $NAMESPACE > /dev/null 2>&1 &
    kubectl port-forward svc/data-collector 5000:5000 -n $NAMESPACE > /dev/null 2>&1 &
    kubectl port-forward svc/preprocessor 5001:5001 -n $NAMESPACE > /dev/null 2>&1 &
    kubectl port-forward svc/ml-inference 5002:5002 -n $NAMESPACE > /dev/null 2>&1 &
    kubectl port-forward svc/alert-manager 5003:5003 -n $NAMESPACE > /dev/null 2>&1 &
    kubectl port-forward svc/cloud-forwarder 5004:5004 -n $NAMESPACE > /dev/null 2>&1 &
    
    wait
}

# Test ML inference
test_ml_inference() {
    echo -e "${BLUE}Testing ML Inference service...${NC}"
    
    # Check if port forwarding is needed
    if ! curl -s http://localhost:5002/health > /dev/null 2>&1; then
        echo -e "${YELLOW}Port forwarding required. Starting...${NC}"
        kubectl port-forward svc/ml-inference 5002:5002 -n $NAMESPACE > /dev/null 2>&1 &
        PF_PID=$!
        sleep 2
    fi
    
    echo -e "${GREEN}Running test script...${NC}"
    cd "$SCRIPT_DIR/services/ml-inference"
    chmod +x test-inference.sh
    ./test-inference.sh http://localhost:5002 5 2
    
    # Kill port forwarding if we started it
    if [ ! -z "$PF_PID" ]; then
        kill $PF_PID 2>/dev/null || true
    fi
}

# Test data flow
test_data_flow() {
    echo -e "${BLUE}Testing data flow...${NC}"
    
    echo -e "${GREEN}Checking pod status:${NC}"
    kubectl get pods -n $NAMESPACE -o wide
    
    echo ""
    echo -e "${GREEN}Checking pod logs (last 5 lines):${NC}"
    
    for pod in mosquitto data-collector preprocessor ml-inference cloud-forwarder; do
        echo ""
        echo -e "${BLUE}$pod:${NC}"
        kubectl logs deployment/$pod -n $NAMESPACE --tail=5 | tail -5
    done
}

# Health check
health_check() {
    echo -e "${BLUE}Performing health checks...${NC}"
    echo ""
    
    services=(
        "mosquitto:no-health"
        "data-collector:5000"
        "preprocessor:5001"
        "ml-inference:5002"
        "alert-manager:5003"
        "cloud-forwarder:5004"
    )
    
    for service_info in "${services[@]}"; do
        IFS=':' read -r service port <<< "$service_info"
        
        echo -n "$service: "
        
        if [ "$port" = "no-health" ]; then
            # Just check if pod is running
            if kubectl get deployment $service -n $NAMESPACE > /dev/null 2>&1; then
                status=$(kubectl get deployment $service -n $NAMESPACE -o jsonpath='{.status.conditions[?(@.type=="Available")].status}')
                if [ "$status" = "True" ]; then
                    echo -e "${GREEN}✓${NC}"
                else
                    echo -e "${RED}✗${NC}"
                fi
            fi
        else
            # Check health endpoint
            if kubectl port-forward svc/$service $port:$port -n $NAMESPACE > /dev/null 2>&1 &
            then
                PF_PID=$!
                sleep 1
                if curl -s http://localhost:$port/health > /dev/null 2>&1; then
                    echo -e "${GREEN}✓${NC}"
                else
                    echo -e "${YELLOW}⚠ (pod may be starting)${NC}"
                fi
                kill $PF_PID 2>/dev/null || true
                wait $PF_PID 2>/dev/null || true
            else
                echo -e "${RED}✗${NC}"
            fi
        fi
    done
    
    echo ""
    echo -e "${BLUE}Pod Status:${NC}"
    kubectl get pods -n $NAMESPACE -o wide
}

# Restart service
restart_service() {
    local service="$1"
    
    if [ -z "$service" ]; then
        echo -e "${RED}Error: Please specify a service to restart${NC}"
        return 1
    fi
    
    echo -e "${BLUE}Restarting $service...${NC}"
    kubectl rollout restart deployment/$service -n $NAMESPACE
    echo -e "${GREEN}✓ $service restarted${NC}"
}

# Main
main() {
    case "$1" in
        build)
            build_images
            ;;
        deploy)
            build_images
            echo ""
            deploy_system
            ;;
        delete)
            delete_system
            ;;
        status)
            check_status
            ;;
        logs)
            view_logs "$2"
            ;;
        port-forward)
            start_port_forward
            ;;
        test-ml)
            test_ml_inference
            ;;
        test-data)
            test_data_flow
            ;;
        health-check)
            health_check
            ;;
        restart)
            restart_service "$2"
            ;;
        help|--help|-h|"")
            show_help
            ;;
        *)
            echo -e "${RED}Unknown command: $1${NC}"
            echo ""
            show_help
            exit 1
            ;;
    esac
}

main "$@"

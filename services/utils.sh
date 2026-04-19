#!/bin/bash

# Utility script for diagnostics and cleanup

usage() {
    echo "Usage: $0 [command]"
    echo ""
    echo "Commands:"
    echo "  cleanup       - Kill all fog services and clean up"
    echo "  status        - Check if services are running"
    echo "  ports         - Show which ports are in use"
    echo "  logs          - Show latest log files"
    echo "  s3            - List files in S3 bucket"
    echo "  iot           - Check AWS IoT credentials"
    echo "  locallog      - Show local log file"
    echo "  health        - Run full health check"
    echo ""
}

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

print_success() { echo -e "${GREEN}✅ $1${NC}"; }
print_error() { echo -e "${RED}❌ $1${NC}"; }
print_info() { echo -e "${BLUE}ℹ️  $1${NC}"; }
print_warning() { echo -e "${YELLOW}⚠️  $1${NC}"; }

# Commands
cleanup() {
    echo "🧹 Cleaning up Fog services..."
    
    pkill -f mosquitto && print_success "Killed mosquitto" || print_warning "mosquitto not running"
    pkill -f simulator.py && print_success "Killed ESP32 simulators" || print_warning "Simulators not running"
    pkill -f "data-collector/app.py" && print_success "Killed Data Collector" || print_warning "Data Collector not running"
    pkill -f "cloud-forwarder/app.py" && print_success "Killed Cloud Forwarder" || print_warning "Cloud Forwarder not running"
    pkill -f "preprocessor/app.py" && print_success "Killed Preprocessor" || print_warning "Preprocessor not running"
    
    rm -f /tmp/fog_services.pid && print_success "Cleaned up PID file" || true
    
    echo ""
    print_success "Cleanup complete!"
}

check_status() {
    echo "📊 Checking Service Status..."
    echo ""
    
    services=(
        "mosquitto:1883"
        "data-collector:5005"
        "cloud-forwarder:5004"
        "preprocessor:5001"
    )
    
    for service in "${services[@]}"; do
        name=${service%:*}
        port=${service#*:}
        
        if lsof -Pi :$port -sTCP:LISTEN -t >/dev/null 2>&1 ; then
            print_success "$name is running (port $port)"
        else
            print_error "$name is NOT running (port $port)"
        fi
    done
    
    # Check simulators (no ports)
    if pgrep -f "esp32-simulator-1" >/dev/null; then
        print_success "ESP32 Simulator 1 is running"
    else
        print_error "ESP32 Simulator 1 is NOT running"
    fi
    
    if pgrep -f "esp32-simulator-2" >/dev/null; then
        print_success "ESP32 Simulator 2 is running"
    else
        print_error "ESP32 Simulator 2 is NOT running"
    fi
}

check_ports() {
    echo "🔌 Checking Open Ports..."
    echo ""
    
    echo "MQTT Broker (1883):"
    lsof -i :1883 2>/dev/null | tail -1 || print_error "Port 1883 not in use"
    
    echo ""
    echo "Data Collector (5005):"
    lsof -i :5005 2>/dev/null | tail -1 || print_error "Port 5005 not in use"
    
    echo ""
    echo "Preprocessor (5001):"
    lsof -i :5001 2>/dev/null | tail -1 || print_error "Port 5001 not in use"
    
    echo ""
    echo "Cloud Forwarder (5004):"
    lsof -i :5004 2>/dev/null | tail -1 || print_error "Port 5004 not in use"
}

show_logs() {
    echo "📋 Recent Log Files..."
    echo ""
    
    if [ -d "/tmp/fog_logs" ]; then
        ls -lh /tmp/fog_logs/ 2>/dev/null
        echo ""
        echo "View logs with: tail -f /tmp/fog_logs/<filename>.log"
    else
        print_warning "Log directory /tmp/fog_logs not found"
        print_info "Run ./quick_start.sh first to create logs"
    fi
}

check_s3() {
    echo "📦 Checking S3 Bucket (fog-sensor-data-storing)..."
    echo ""
    
    if command -v aws &> /dev/null; then
        if aws s3 ls s3://fog-sensor-data-storing/ --recursive 2>&1 | head -5; then
            echo ""
            print_success "S3 bucket is accessible"
            count=$(aws s3 ls s3://fog-sensor-data-storing/ --recursive | wc -l)
            print_info "Total files in bucket: $count"
        else
            print_error "Cannot access S3 bucket"
            print_info "Check AWS credentials: echo $AWS_ACCESS_KEY_ID"
        fi
    else
        print_error "AWS CLI not installed"
        print_info "Install with: pip install awscli"
    fi
}

check_iot() {
    echo "🔐 Checking AWS IoT Credentials..."
    echo ""
    
    # Check environment variables
    if [ -n "$AWS_ACCESS_KEY_ID" ]; then
        print_success "AWS_ACCESS_KEY_ID is set"
    else
        print_error "AWS_ACCESS_KEY_ID not set"
    fi
    
    if [ -n "$AWS_SECRET_ACCESS_KEY" ]; then
        print_success "AWS_SECRET_ACCESS_KEY is set"
    else
        print_error "AWS_SECRET_ACCESS_KEY not set"
    fi
    
    if [ -n "$AWS_IOT_ENDPOINT" ]; then
        print_success "AWS_IOT_ENDPOINT is set: $AWS_IOT_ENDPOINT"
    else
        print_error "AWS_IOT_ENDPOINT not set"
    fi
    
    # Check certificates
    echo ""
    echo "Checking AWS IoT Certificates..."
    
    if [ -f "/Users/anirudh_44/aws-iot-certs/iot/device.pem.crt" ]; then
        print_success "Device certificate found"
    else
        print_error "Device certificate NOT found"
    fi
    
    if [ -f "/Users/anirudh_44/aws-iot-certs/iot/private.pem.key" ]; then
        print_success "Private key found"
    else
        print_error "Private key NOT found"
    fi
    
    if [ -f "/Users/anirudh_44/aws-iot-certs/iot/AmazonRootCA1.pem" ]; then
        print_success "CA certificate found"
    else
        print_error "CA certificate NOT found"
    fi
}

show_local_log() {
    echo "📄 Local Log File (cloud_data.jsonl)..."
    echo ""
    
    if [ -f "/app/data/cloud_data.jsonl" ]; then
        echo "File exists at /app/data/cloud_data.jsonl"
        echo ""
        echo "Last 5 entries:"
        tail -5 /app/data/cloud_data.jsonl | jq '.' 2>/dev/null || tail -5 /app/data/cloud_data.jsonl
        echo ""
        echo "Total lines: $(wc -l < /app/data/cloud_data.jsonl)"
    else
        print_warning "Local log file not found at /app/data/cloud_data.jsonl"
        print_info "Start services with ./quick_start.sh to create it"
    fi
}

health_check() {
    echo "💊 Full Health Check..."
    echo ""
    
    check_status
    echo ""
    check_ports
    echo ""
    check_iot
    echo ""
    
    # Summary
    echo ""
    echo "================================"
    if lsof -Pi :1883 -sTCP:LISTEN -t >/dev/null 2>&1 && \
    lsof -Pi :5005 -sTCP:LISTEN -t >/dev/null 2>&1 && \
       lsof -Pi :5004 -sTCP:LISTEN -t >/dev/null 2>&1; then
        print_success "All services are healthy! ✅"
    else
        print_warning "Some services are not running. Run: ./quick_start.sh"
    fi
}

# Main
case "${1:-help}" in
    cleanup)
        cleanup
        ;;
    status)
        check_status
        ;;
    ports)
        check_ports
        ;;
    logs)
        show_logs
        ;;
    s3)
        check_s3
        ;;
    iot)
        check_iot
        ;;
    locallog)
        show_local_log
        ;;
    health)
        health_check
        ;;
    help|"")
        usage
        ;;
    *)
        print_error "Unknown command: $1"
        usage
        exit 1
        ;;
esac

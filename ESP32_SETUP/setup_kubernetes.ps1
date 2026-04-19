# ESP32 Hardware Integration - Kubernetes Setup Script (PowerShell)
# Run this to remove simulators and verify the system for ESP32 hardware

param(
    [switch]$SkipPrompt = $false
)

$ErrorActionPreference = "Continue"

# Colors
function Write-Status {
    param([string]$Message, [string]$Type = "success")
    
    switch ($Type) {
        "success" { Write-Host "✓ $Message" -ForegroundColor Green }
        "error" { Write-Host "✗ $Message" -ForegroundColor Red }
        "warning" { Write-Host "⚠ $Message" -ForegroundColor Yellow }
        "info" { Write-Host "ℹ $Message" -ForegroundColor Cyan }
        default { Write-Host $Message }
    }
}

# Header
Write-Host ""
Write-Host "╔════════════════════════════════════════════════════════╗" -ForegroundColor Cyan
Write-Host "║   ESP32 Hardware Setup - Kubernetes Configuration     ║" -ForegroundColor Cyan
Write-Host "╚════════════════════════════════════════════════════════╝" -ForegroundColor Cyan
Write-Host ""

# Step 1: Verify Prerequisites
Write-Host "Step 1: Verifying Prerequisites..." -ForegroundColor Yellow

try {
    $kubectlVersion = kubectl version --client 2>&1
    Write-Status "kubectl installed"
} catch {
    Write-Status "kubectl not found" "error"
    exit 1
}

try {
    kubectl get namespace fog-system | Out-Null
    Write-Status "fog-system namespace exists"
} catch {
    Write-Status "fog-system namespace not found" "error"
    exit 1
}

try {
    kubectl get pod -n fog-system -l app=mosquitto 2>&1 | Out-Null
    Write-Status "Mosquitto MQTT broker available"
} catch {
    Write-Status "Mosquitto not found (will start when system scales)" "warning"
}

# Step 2: Confirmation
Write-Host ""
Write-Host "Step 2: Confirmation..." -ForegroundColor Yellow

if (-not $SkipPrompt) {
    Write-Host ""
    Write-Host "This script will:" -ForegroundColor White
    Write-Host "  1. Remove ESP32 simulator pods"
    Write-Host "  2. Remove simulator ConfigMaps"
    Write-Host "  3. Scale other services to active (replicas=1)"
    Write-Host "  4. Verify system status"
    Write-Host ""
    
    $response = Read-Host "Continue? (yes/no)"
    if ($response -ne "yes") {
        Write-Host "Cancelled." -ForegroundColor Yellow
        exit 0
    }
}

# Step 3: Remove Simulators
Write-Host ""
Write-Host "Step 3: Removing ESP32 Simulator Pods..." -ForegroundColor Yellow

$simDeployments = kubectl get deployment -n fog-system -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{end}' 2>&1 | Select-String "esp32-simulator"

if ($simDeployments.Count -gt 0) {
    Write-Host "Removing simulator deployments..."
    kubectl delete deployment esp32-simulator-1 -n fog-system 2>&1 | Out-Null
    kubectl delete deployment esp32-simulator-2 -n fog-system 2>&1 | Out-Null
    kubectl delete configmap esp32-simulator-1-config -n fog-system 2>&1 | Out-Null
    kubectl delete configmap esp32-simulator-2-config -n fog-system 2>&1 | Out-Null
    
    Write-Status "Simulator deployments removed"
    Start-Sleep -Seconds 3
} else {
    Write-Status "Simulator pods already removed" "info"
}

# Step 4: Restart Services
Write-Host ""
Write-Host "Step 4: Starting FOG System Services (replicas=1)..." -ForegroundColor Yellow

$services = @("cloud-forwarder", "data-collector", "ml-inference", "preprocessor", "mosquitto")

foreach ($service in $services) {
    kubectl scale deployment $service -n fog-system --replicas=1 2>&1 | Out-Null
    Write-Status "Scaling $service to 1 replica"
}

Write-Host ""
Write-Status "Waiting 15 seconds for pods to initialize..." "info"
Start-Sleep -Seconds 15

# Step 5: Check Pod Status
Write-Host ""
Write-Host "Step 5: Pod Status..." -ForegroundColor Yellow
Write-Host ""

$pods = kubectl get pods -n fog-system -o custom-columns=NAME:.metadata.name,STATUS:.status.phase,READY:.status.conditions[?(@.type=='Ready')].status

Write-Host $pods
Write-Host ""

$runningPods = kubectl get pods -n fog-system --no-headers 2>&1 | Select-String "Running" | Measure-Object | Select-Object -ExpandProperty Count

if ($runningPods -ge 5) {
    Write-Status "All services running ($runningPods pods)" "success"
} else {
    Write-Status "Some services still starting ($runningPods/5 running)" "warning"
}

# Step 6: Configuration Summary
Write-Host ""
Write-Host "Step 6: ESP32 Configuration Summary..." -ForegroundColor Yellow
Write-Host ""

$configText = @"
╔══════════════════════════════════════════════════════════╗
║         ESP32 MQTT Connection Information               ║
╚══════════════════════════════════════════════════════════╝

MQTT Broker Details:
  ★ In-cluster: mosquitto.fog-system.svc.cluster.local:1883
  ★ Service: mosquitto:1883
  ★ For local access:
    kubectl port-forward svc/mosquitto -n fog-system 1883:1883
    Connect to: 127.0.0.1:1883 or localhost:1883

MQTT Topics:
  ★ ESP32-1 (Solar):  sensors/esp32-1/pv_power
  ★ ESP32-2 (Load):   sensors/esp32-2/load_power

Data Format (JSON):
  {
    "device_id": "esp32-1",
    "pv_power": 100.50,
    "timestamp": "2014-12-11T12:30:00+00:00",
    "data_type": "NORMAL"
  }

Send Cycles:
  ★ ESP32-1: Every 60 seconds (1-minute)
  ★ ESP32-2: Every 120 seconds (2-minute)

Button Toggle (GPIO35):
  ★ Press to switch between NORMAL ← → ANOMALY data

┌──────────────────────────────────────────────────────────┐
│               LIVE MONITORING COMMANDS                   │
└──────────────────────────────────────────────────────────┘

# Check incoming MQTT data from ESP32s
kubectl logs deployment/data-collector -n fog-system -f --tail=30

# Check ML predictions and anomaly detection
kubectl logs deployment/ml-inference -n fog-system -f --tail=20

# Check S3 uploads
kubectl logs deployment/cloud-forwarder -n fog-system -f --tail=20

# Subscribe to all sensor topics (in another terminal)
kubectl port-forward svc/mosquitto -n fog-system 1883:1883 &
mosquitto_sub -h 127.0.0.1 -t "sensors/#" -v

# Check system overview
kubectl get pods -n fog-system
kubectl get svc -n fog-system

┌──────────────────────────────────────────────────────────┐
│                      NEXT STEPS                          │
└──────────────────────────────────────────────────────────┘

1. ✓ Upload ESP32_SOLAR_DATA.ino to ESP32-1 (GPIO35 button)
2. ✓ Upload ESP32_LOAD_DATA.ino to ESP32-2 (GPIO35 button)
3. ✓ Power on both ESP32 devices
4. ✓ Watch Serial Monitor (115200 baud) for connection status
5. ✓ Verify MQTT topics appear in logs
6. ✓ Press buttons to test normal/anomaly toggle
7. ✓ Monitor data flow through the system

"@

Write-Host $configText -ForegroundColor Green

# Step 7: Final Status
Write-Host ""
Write-Host "Step 7: System Status Summary..." -ForegroundColor Yellow
Write-Host ""

$allReady = $true
foreach ($service in $services) {
    $status = kubectl get deployment $service -n fog-system -o jsonpath='{.status.readyReplicas}' 2>&1
    
    if ($status -eq "1") {
        Write-Status "$service"
    } else {
        Write-Status "$service (initializing)" "warning"
        $allReady = $false
    }
}

Write-Host ""
if ($allReady) {
    Write-Host "═══════════════════════════════════════════════════════" -ForegroundColor Green
    Write-Host "✓ SYSTEM READY FOR ESP32 HARDWARE CONNECTION" -ForegroundColor Green
    Write-Host "═══════════════════════════════════════════════════════" -ForegroundColor Green
} else {
    Write-Host "═══════════════════════════════════════════════════════" -ForegroundColor Yellow
    Write-Host "⚠ System initializing. Check status in 30 seconds." -ForegroundColor Yellow
    Write-Host "═══════════════════════════════════════════════════════" -ForegroundColor Yellow
}

Write-Host ""
Write-Status "For more details: ESP32_SETUP/README.md" "info"
Write-Host ""

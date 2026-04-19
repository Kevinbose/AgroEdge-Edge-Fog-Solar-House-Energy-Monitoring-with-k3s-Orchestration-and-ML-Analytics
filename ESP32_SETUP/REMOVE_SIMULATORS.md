# Remove Simulators & Prepare System for ESP32

This file shows you exactly how to remove the simulator pods and prepare your Kubernetes system for real ESP32 hardware.

## Option 1: Automated Setup (Recommended)

### On Windows (PowerShell)

```powershell
# Navigate to the setup directory
cd ESP32_SETUP

# Run the setup script
.\setup_kubernetes.ps1
```

**Expected Output:**
```
✓ kubectl installed
✓ fog-system namespace exists
✓ Mosquitto MQTT broker available

This script will:
  1. Remove ESP32 simulator pods
  2. Remove simulator ConfigMaps
  3. Scale other services to active (replicas=1)
  4. Verify system status

Continue? (yes/no): yes

✓ Simulator deployments removed
✓ Scaling cloud-forwarder to 1 replica
✓ Scaling data-collector to 1 replica
✓ Scaling ml-inference to 1 replica
✓ Scaling preprocessor to 1 replica
✓ Scaling mosquitto to 1 replica

✓ All services running (5 pods)

═══════════════════════════════════════════════════════
✓ SYSTEM READY FOR ESP32 HARDWARE CONNECTION
═══════════════════════════════════════════════════════
```

### On Linux/macOS (Bash)

```bash
# Navigate to the setup directory
cd ESP32_SETUP

# Run the setup script
bash setup_kubernetes.sh
```

## Option 2: Manual Removal (Step-by-Step)

### Step 1: Remove Simulator Deployments

```powershell
# Delete the simulator pods
kubectl delete deployment esp32-simulator-1 -n fog-system
kubectl delete deployment esp32-simulator-2 -n fog-system

# Delete their configuration
kubectl delete configmap esp32-simulator-1-config -n fog-system
kubectl delete configmap esp32-simulator-2-config -n fog-system
```

### Step 2: Scale Services to Active

```powershell
# Start the core FOG services
kubectl scale deployment cloud-forwarder -n fog-system --replicas=1
kubectl scale deployment data-collector -n fog-system --replicas=1
kubectl scale deployment ml-inference -n fog-system --replicas=1
kubectl scale deployment preprocessor -n fog-system --replicas=1
kubectl scale deployment mosquitto -n fog-system --replicas=1
```

### Step 3: Wait for Pods to Initialize

```powershell
# Wait about 30 seconds, then check status
Start-Sleep -Seconds 30
kubectl get pods -n fog-system
```

**Expected Output:**
```
NAME                               READY   STATUS    RESTARTS   AGE
cloud-forwarder-7b8c9f4b9d-xxxx   1/1     Running   0          15s
data-collector-5d3e2f1a8c-xxxx    1/1     Running   0          15s
ml-inference-9b7e4c2a1f-xxxx      1/1     Running   0          15s
preprocessor-6c4b9f5d2e-xxxx      1/1     Running   0          15s
mosquitto-3a1f8e7b9c-xxxx         1/1     Running   0          15s
```

### Step 4: Verify MQTT Broker

```powershell
# Test MQTT connectivity
kubectl get svc -n fog-system | Select-String mosquitto
```

**Expected Output:**
```
mosquitto           ClusterIP   10.43.x.xx     <none>        1883/TCP   3h
```

## Verification: Is Your System Ready?

### Check 1: All Pods Running

```powershell
kubectl get pods -n fog-system --no-headers | Select-String "Running" | Measure-Object
```

Should show: **5 Running** (or more)

### Check 2: No Simulator Pods Exist

```powershell
kubectl get deployment -n fog-system | Select-String simulator
```

Should show: **No results** (empty output)

### Check 3: MQTT Broker Listening

```powershell
# Port-forward MQTT locally (run in separate Terminal)
kubectl port-forward svc/mosquitto -n fog-system 1883:1883
```

**Expected Output:**
```
Forwarding from 127.0.0.1:1883 -> 1883
```

### Check 4: Data Collector Ready

```powershell
# Check the data-collector pod logs
kubectl logs deployment/data-collector -n fog-system --tail=20
```

**Expected Output:** Shows service initialization (no errors)

## What Happens When ESP32s Connect?

Once your ESP32 devices are powered on and connected to WiFi, here's what you'll see:

### 1. Data Arrives at MQTT Broker

```powershell
# In a new terminal, subscribe to sensor data
kubectl port-forward svc/mosquitto -n fog-system 1883:1883

# In another terminal
mosquitto_sub -h 127.0.0.1 -t "sensors/#" -v

# Watch for messages like:
# sensors/esp32-1/pv_power {"device_id":"esp32-1","pv_power":100.50,"timestamp":"2024-01-15T10:30:00+00:00","data_type":"NORMAL"}
# sensors/esp32-2/load_power {"device_id":"esp32-2","load_power":45.25,"timestamp":"2024-01-15T10:31:00+00:00","data_type":"NORMAL"}
```

### 2. Data Collector Processes It

```powershell
kubectl logs deployment/data-collector -n fog-system -f --tail=30
```

**Expected Output:**
```
Received MQTT message from sensors/esp32-1/pv_power
Averaging with previous reading...
Processed data point: avg_power=100.75
Sending to preprocessor...
```

### 3. ML Inference Detects Anomalies

```powershell
kubectl logs deployment/ml-inference -n fog-system -f --tail=20
```

**Expected Output:**
```
Processing readings: [100.50, 102.25]
Average: 101.375
Prediction: NORMAL (confidence: 0.94)
```

### 4. Cloud Forwarder Uploads to S3

```powershell
kubectl logs deployment/cloud-forwarder -n fog-system -f --tail=20
```

**Expected Output:**
```
Received processed data from ml-inference
Uploading to S3 bucket: fog-data-output
Upload successful: s3://fog-data-output/raw_pv_power.csv
```

## Troubleshooting

### Issue: Pods don't start after deletion

**Solution:**
```powershell
# Force recreate all deployments
kubectl rollout restart deployment/data-collector -n fog-system
kubectl rollout restart deployment/ml-inference -n fog-system
kubectl rollout restart deployment/preprocessor -n fog-system
kubectl rollout restart deployment/cloud-forwarder -n fog-system
```

### Issue: Simulator pods still showing

**Solution:**
```powershell
# Force delete to remove immediately
kubectl delete pod -l app=esp32-simulator-1 -n fog-system --force --grace-period=0
kubectl delete pod -l app=esp32-simulator-2 -n fog-system --force --grace-period=0
```

### Issue: MQTT broker not responding

**Solution:**
```powershell
# Check if mosquitto pod is running
kubectl get pod -n fog-system -l app=mosquitto

# If not running, restart it
kubectl scale deployment mosquitto -n fog-system --replicas=0
Start-Sleep -Seconds 5
kubectl scale deployment mosquitto -n fog-system --replicas=1
```

### Issue: Port forward failing

**Solution:**
```powershell
# Kill any existing port-forwards
Get-Process kubectl | Where-Object { $_.CommandLine -match "port-forward" } | Stop-Process -Force

# Try again
kubectl port-forward svc/mosquitto -n fog-system 1883:1883
```

## Quick Reference

**Check System Status:**
```powershell
kubectl get pods -n fog-system
kubectl get svc -n fog-system
```

**View Real-time Logs:**
```powershell
# Data arriving
kubectl logs deployment/data-collector -n fog-system -f

# ML predictions
kubectl logs deployment/ml-inference -n fog-system -f

# S3 uploads
kubectl logs deployment/cloud-forwarder -n fog-system -f
```

**Monitor MQTT Topics:**
```powershell
kubectl port-forward svc/mosquitto -n fog-system 1883:1883 &
mosquitto_sub -h 127.0.0.1 -t "sensors/#" -v
```

## Next Steps

✓ Run the setup script (Option 1) or manual steps (Option 2)
✓ Verify all checks pass (Step 4)
✓ Power on ESP32-1 and ESP32-2 (see QUICK_START.md)
✓ Monitor data flow in the logs
✓ Press button on hardware to test normal/anomaly toggle

See [README.md](README.md) for complete documentation.

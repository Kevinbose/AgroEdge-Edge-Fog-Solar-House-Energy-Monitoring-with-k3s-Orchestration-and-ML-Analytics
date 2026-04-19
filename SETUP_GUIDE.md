# FOG Project - Getting Started Guide

## 🎯 Before You Deploy

### ✅ Verify All Components Are Ready

```bash
# 1. Check Docker images
docker images | grep fog-

# Expected Output:
# fog-ml-inference        latest    464c7396012c   Size: 4.33GB
# fog-cloud-forwarder     latest    d8410a47ab1f   Size: 164MB
# fog-preprocessor        latest    7ca897acf5bb   Size: 238MB
# fog-data-collector      latest    71fe8d795bf4   Size: 146MB

# 2. Check Kubernetes cluster
kubectl get nodes
kubectl get namespaces
```

---

## 🔌 ESP32 Hardware Setup

### Step 1: Update WiFi Credentials

Both `.ino` files need your WiFi information:

**File 1: `ESP32_SETUP/ESP32_SOLAR_DATA/ESP32_SOLAR_DATA.ino`**
```cpp
// Line ~23: Update WiFi settings
const char* ssid = "YOUR_WIFI_SSID";          // ← CHANGE THIS
const char* password = "YOUR_WIFI_PASSWORD";   // ← CHANGE THIS
const char* mqtt_server = "192.168.29.55";     // ← Verify this is your Kubernetes/PC IP
```

**File 2: `ESP32_SETUP/ESP32_LOAD_DATA/ESP32_LOAD_DATA.ino`**
```cpp
// Line ~23: Update WiFi settings
const char* ssid = "YOUR_WIFI_SSID";          // ← CHANGE THIS
const char* password = "YOUR_WIFI_PASSWORD";   // ← CHANGE THIS
const char* mqtt_server = "192.168.29.55";     // ← Verify this is your Kubernetes/PC IP
```

### Step 2: Arduino IDE Setup

1. **Install Arduino IDE 2.0+**
   - Download from: https://www.arduino.cc/en/software

2. **Add ESP32 Board Support**
   - Open Arduino IDE
   - Go to: `File → Preferences`
   - Add to "Additional Boards Manager URLs":
     ```
     https://raw.githubusercontent.com/espressif/arduino-esp32/gh-pages/package_esp32_index.json
     ```
   - Go to: `Tools → Board Manager`
   - Search for "ESP32"
   - Install latest version by Espressif Systems

3. **Install PubSubClient Library**
   - Go to: `Sketch → Include Library → Manage Libraries`
   - Search for "PubSubClient"
   - Install version by `Nick O'Leary`

### Step 3: Upload Code to ESP32 Boards

**For ESP32-1 (SOLAR):**
1. Connect ESP32-1 via USB
2. Open `ESP32_SETUP/ESP32_SOLAR_DATA/ESP32_SOLAR_DATA.ino`
3. Select: `Tools → Board → ESP32 → ESP32 Dev Module`
4. Select correct COM port: `Tools → Port → COM#`
5. Click Upload (or `Ctrl+U`)
6. Wait for success message

**For ESP32-2 (LOAD):**
1. Connect ESP32-2 via USB (different COM port)
2. Open `ESP32_SETUP/ESP32_LOAD_DATA/ESP32_LOAD_DATA.ino`
3. Repeat steps 3-5 above

### Step 4: Verify ESP32 is Transmitting

1. **Check Serial Monitor** (Arduino IDE)
   - Tools → Serial Monitor
   - Set baud: 115200
   - Should see connection logs:
     ```
     Connecting to WiFi: YOUR_WIFI_SSID
     WiFi connected!
     Connecting to MQTT...
     Connected to MQTT
     Publishing to sensors/esp32-1/pv_power
     ```

2. **Alternative: Use MQTT Client Tool**
   - Install: `mosquitto-clients`
   - Listen for messages:
     ```bash
     mosquitto_sub -h 192.168.29.55 -t "sensors/#"
     ```
   - Should see JSON messages like:
     ```json
     {"device_id":"esp32-1","pv_power":125.5,"timestamp":"2014-12-11 12:00:00+00:00"}
     {"device_id":"esp32-2","load_power":45.2,"timestamp":"2014-12-11 12:02:00+00:00"}
     ```

---

## 🐳 Docker Images Ready

All 4 Docker images have been built with correct versions:

| Service | Status | Port | Models |
|---------|--------|------|--------|
| fog-data-collector | ✅ | 5005 | N/A |
| fog-preprocessor | ✅ | 5001 | N/A |
| fog-cloud-forwarder | ✅ | 5004 | N/A |
| fog-ml-inference | ✅ | 5002 | 24 trained models |

No additional build needed. Ready to deploy!

---

## 🚀 Kubernetes Deployment

### Prerequisites

Before deploying to k3s, ensure:
- k3s cluster is running: `kubectl cluster-info`
- kubectl is configured: `kubectl get nodes`
- Docker images are available locally: `docker images | grep fog-`

### Deploy Step by Step

#### Option 1: Automated Deployment (Recommended)

```bash
# Navigate to k3s deployment directory
cd kubernetes/k3s-minimal

# Make script executable
chmod +x deploy-k3s.sh

# Run deployment
./deploy-k3s.sh
```

This will:
1. Create `fog-system` namespace
2. Deploy ConfigMaps for each service
3. Deploy all 8 pods
4. Create ClusterIP Services
5. Wait for all pods to be ready
6. Display summary

#### Option 2: Manual Deployment

```bash
# Create namespace
kubectl create namespace fog-system

# Deploy each component
kubectl apply -f 00-namespace.yaml
kubectl apply -f 01-*.yaml          # ConfigMaps
kubectl apply -f 02-mosquitto.yaml
kubectl apply -f 03-data-collector.yaml
kubectl apply -f 04-preprocessor.yaml
kubectl apply -f 05-cloud-forwarder.yaml
kubectl apply -f 08-ml-inference.yaml
kubectl apply -f 09-alert-manager.yaml
```

### Verify Deployment

```bash
# Run verification script
cd kubernetes/k3s-minimal
chmod +x status.sh
./status.sh
```

Expected output:
```
=== FOG System Status ===
NAMESPACE: fog-system
PODS: 8/8 running (or target count)
  ✓ mosquitto-xxxx
  ✓ data-collector-xxxx
  ✓ preprocessor-xxxx
  ✓ cloud-forwarder-xxxx
  ✓ ml-inference-xxxx
  ✓ alert-manager-xxxx

SERVICES:
  mosquitto         1883/TCP
  data-collector    5005/TCP
  preprocessor      5001/TCP
  cloud-forwarder   5004/TCP
```

### Monitor Pods

```bash
# Watch all pods in fog-system
kubectl get pods -n fog-system -w

# View specific pod logs
kubectl logs -f deployment/data-collector -n fog-system
kubectl logs -f deployment/ml-inference -n fog-system
kubectl logs -f deployment/preprocessor -n fog-system

# Describe a pod (for debugging)
kubectl describe pod data-collector-xxxxx -n fog-system

# Get into a pod (debug)
kubectl exec -it deployment/data-collector -n fog-system -- /bin/bash
```

---

## 📊 Data Flow Test

### 1. Start MQTT Listener
```bash
# In Terminal 1: Subscribe to all sensor topics
mosquitto_sub -h 192.168.29.55 -t "sensors/#"

# Should see ESP32 data every 60-120 seconds
```

### 2. Check Data Collector
```bash
# In Terminal 2: View data collector logs
kubectl logs -f deployment/data-collector -n fog-system

# Should show:
# - MQTT broker connected
# - Subscribed to sensors/#
# - Receiving messages from esp32-1 and esp32-2
# - Aggregating every 60s
```

### 3. Check Preprocessor
```bash
# Should show:
# - Receiving aggregated data
# - Normalizing features
# - Forwarding to ML Inference
```

### 4. Check ML-Inference
```bash
# Should show:
# - Received data
# - Running anomaly detection
# - Running forecasting
# - Scores and predictions
```

### 5. Check Cloud Forwarder
```bash
# Should show:
# - Buffering data
# - Flushing to S3 (or local log)
# - If AWS credentials: Publishing to IoT Core
```

---

## 🎮 Button Controls on ESP32

Both ESP32 boards have a **GPIO35 button** for testing:

### Normal Mode (Default)
- ESP32 publishes **normal/typical** sensor readings
- Use for baseline testing

### Anomaly Mode
- Press button on ESP32 board
- LED blinks (if wired)
- ESP32 switches to **anomaly data**
- Should trigger alerts in ML-Inference pod
- Check logs for anomaly scores > threshold

---

## 🔧 Configuration & AWS Integration (Optional)

### Enable AWS S3 Storage
If you have AWS credentials:

```bash
# Set environment variables in deployment:
export AWS_ACCESS_KEY_ID=your_key
export AWS_SECRET_ACCESS_KEY=your_secret
export AWS_REGION=us-east-1
export S3_BUCKET_NAME=your-bucket-name
export ENABLE_S3=true

# Redeploy
./deploy-k3s.sh
```

### Enable DynamoDB (Preprocessor)
```bash
export ENABLE_DYNAMODB=true
export DYNAMODB_TABLE_NAME=sensor-features
```

### Enable SNS Alerts (Alert Manager)
```bash
export ENABLE_SNS=true
export SNS_TOPIC_ARN=arn:aws:sns:us-east-1:xxxxx:your-topic
```

---

## 🐛 Troubleshooting

### ESP32 Not Connecting to WiFi
- Check SSID/password spelling in .ino file
- Verify WiFi is 2.4GHz (not 5GHz)
- Check serial monitor for error messages
- Try resetting ESP32 (press RESET button)

### ESP32 Connected but MQTT Not Working
- Verify MQTT server IP (192.168.29.55) is reachable: `ping 192.168.29.55`
- Check mosquitto running: `kubectl get pods -n fog-system`
- Check firewall isn't blocking port 1883

### No Data in Data Collector
1. Verify ESP32 is publishing: `mosquitto_sub -h 192.168.29.55 -t "sensors/#"`
2. Check topic matches: Should be `sensors/esp32-1/pv_power` and `sensors/esp32-2/load_power`
3. View data collector logs: `kubectl logs -f deployment/data-collector -n fog-system`

### ML-Inference Pod Crashing
- Check model files exist: `docker inspect fog-ml-inference:latest | grep -i model`
- Check logs: `kubectl logs deployment/ml-inference -n fog-system`
- Verify sufficient memory: `kubectl describe nodes`

### S3 Upload Failing
- Verify AWS credentials: `aws sts get-caller-identity`
- Check S3 bucket exists: `aws s3 ls`
- Verify bucket policy allows PutObject
- Check logs: `kubectl logs deployment/cloud-forwarder -n fog-system`

---

## 📈 Expected Output Format

### ESP32 → MQTT
```json
{
  "device_id": "esp32-1",
  "pv_power": 125.5,
  "timestamp": "2014-12-11 12:00:00+00:00"
}

{
  "device_id": "esp32-2",
  "load_power": 45.2,
  "timestamp": "2014-12-11 12:02:00+00:00"
}
```

### Data Collector → Preprocessor
```json
{
  "timestamp": "2014-12-11T12:00:00Z",
  "pv_power": 125.5,
  "load_power": 45.2,
  "aggregation_window": 60
}
```

### Preprocessor → ML-Inference
```json
{
  "timestamp": "2014-12-11T12:00:00Z",
  "pv_power_normalized": 0.45,
  "load_power_normalized": 0.38,
  "features": [...]
}
```

### ML-Inference → Alert Manager
```json
{
  "timestamp": "2014-12-11T12:00:00Z",
  "pv_power": 125.5,
  "pv_anomaly_score": 0.92,
  "pv_anomaly": true,
  "load_power": 45.2,
  "load_anomaly_score": 0.15,
  "load_anomaly": false,
  "pv_forecast_15min": 130.2,
  "pv_forecast_30min": 128.5,
  "load_forecast_15min": 46.1,
  "load_forecast_30min": 45.8
}
```

---

## ✅ Success Indicators

You'll know everything is working when you see:

1. ✅ ESP32 boards connected to WiFi (serial monitor shows "WiFi connected!")
2. ✅ MQTT messages flowing (mosquitto_sub shows JSON data)
3. ✅ All 8 pods running (kubectl get pods shows READY 1/1)
4. ✅ Data flowing through pipeline (logs show no errors)
5. ✅ Anomalies detected (pressing button triggers anomaly scores > 0.5)
6. ✅ Forecasts generated (15min and 30min predictions in output)
7. ✅ Data stored (S3 bucket receives data if AWS enabled)

---

## 📞 Quick Reference

| Command | Purpose |
|---------|---------|
| `docker images | grep fog-` | List all FOG images |
| `docker ps -a` | List all containers |
| `kubectl get pods -n fog-system` | List all pods |
| `kubectl logs -f deployment/data-collector -n fog-system` | View real-time logs |
| `kubectl exec -it pod-name -n fog-system -- bash` | Access pod shell |
| `mosquitto_sub -h 192.168.29.55 -t "#"` | Listen all MQTT topics |
| `docker-compose up -d` | Start local stack (if applicable) |
| `kubectl delete namespace fog-system` | Clean up deployment |

---

**Status:** All systems ready for deployment ✅  
**Build Date:** April 13, 2026  
**Next Step:** Upload .ino files to ESP32 boards and deploy to Kubernetes

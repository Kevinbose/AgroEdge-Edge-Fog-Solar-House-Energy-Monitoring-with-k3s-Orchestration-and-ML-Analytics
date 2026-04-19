# Testing Scripts

Two easy ways to test the entire Fog Layer system:

---

## **Option 1: Quick Start (Recommended for First Test)**

Simplest way - starts everything in one command.

```bash
cd /Users/anirudh_44/PROJECTS/fog/services
./quick_start.sh
```

**What it does:**
- ✅ Kills any existing services
- ✅ Installs all dependencies
- ✅ Starts MQTT broker
- ✅ Starts both ESP32 simulators
- ✅ Starts Cloud Forwarder, Data Collector, Preprocessor
- ✅ Shows live logs from all services
- ✅ Automatically stops everything when you press Ctrl+C

**Output:**
```
🌫️  Fog Layer - Quick Start
================================

1️⃣  Starting MQTT Broker...
2️⃣  Starting ESP32 Simulators...
3️⃣  Starting Cloud Forwarder...
4️⃣  Starting Data Collector...
5️⃣  Starting Preprocessor...

✅ All Services Started!
================================

📊 Services Running:
   MQTT Broker ........... :1883
        Data Collector ....... :5005
   Preprocessor ......... :5001
   Cloud Forwarder ...... :5004
   ESP32 Simulator 1 ....
   ESP32 Simulator 2 ....

📁 Log Directory: /tmp/fog_logs/
```

---

## **Option 2: Advanced Control**

More control over individual services.

```bash
cd /Users/anirudh_44/PROJECTS/fog/services
./test.sh [command]
```

**Commands:**

### **Start services (default)**
```bash
./test.sh start
# or just: ./test.sh
```

### **Stop all services**
```bash
./test.sh stop
```

### **Restart services**
```bash
./test.sh restart
```

### **Install dependencies only**
```bash
./test.sh install
```

### **View logs**
```bash
# View specific service logs
./test.sh logs cloud-forwarder
./test.sh logs data-collector
./test.sh logs mosquitto

# List all available logs
./test.sh logs
```

### **Check status**
```bash
./test.sh status
```

---

## **What to Expect**

### **In the Logs**

**Cloud Forwarder (should see):**
```
INFO:__main__:S3 client initialized for bucket: fog-sensor-data-storing
INFO:__main__:✅ Connected to AWS IoT Core MQTT broker
INFO:__main__:✅ Data published to IoT Core topic: fog/sensors/data
```

**Data Collector (should see):**
```
INFO:__main__:Connected to MQTT broker
INFO:__main__:Subscribed to topic: sensors/esp32-1/temperature
INFO:__main__:Aggregated feature vector: 8 sensors
INFO:__main__:Successfully forwarded data to Cloud Forwarder
```

**ESP32 Simulators (should see):**
```
[ESP32-1] Connected to MQTT broker at localhost:1883
[ESP32-1] Publishing temperature: 28.5°C
[ESP32-1] Publishing humidity: 65%
```

---

## **Verify Data is Being Stored**

### **1. Check Local Log File**
```bash
tail -f /app/data/cloud_data.jsonl
```

Should show JSON lines every second

### **2. Check S3 Bucket**
```bash
aws s3 ls s3://fog-sensor-data-storing/sensor-data/ --recursive
```

Should show files like: `sensor-data/2026/01/03/abc123.json`

### **3. Check AWS IoT Core**
1. Open [AWS IoT Core Console](https://console.aws.amazon.com/iot)
2. Go to **Test → MQTT Test Client**
3. Click **Subscribe**
4. Enter topic: `fog/sensors/data`
5. Click **Subscribe**
6. You should see messages arriving every second! ✅

---

## **Troubleshooting**

### **Port Already in Use**
```bash
# Kill all fog services
pkill -f mosquitto
pkill -f simulator.py
pkill -f "app.py"

# Then try again
./quick_start.sh
```

### **AWS Certificate Not Found**
```
❌ Missing certificate files:
  - Certificate: /Users/anirudh_44/aws-iot-certs/iot/device.pem.crt
```

**Fix:** Verify certificate files exist:
```bash
ls -la /Users/anirudh_44/aws-iot-certs/iot/
```

### **MQTT Connection Failed**
```
❌ MQTT connection failed with code: 5
```

**Possible causes:**
- Certificates are invalid/expired
- IoT endpoint is wrong
- Network connectivity issue

### **S3 Permission Denied**
```
❌ S3 upload error: An error occurred (AccessDenied)
```

**Fix:** Check AWS credentials have S3 permissions:
```bash
aws iam get-user  # Should return your user info
```

---

## **Log Files Location**

All logs are saved to: `/tmp/fog_logs/`

```
mosquitto.log          - MQTT broker logs
esp32-sim1.log         - ESP32 Simulator 1 logs
esp32-sim2.log         - ESP32 Simulator 2 logs
cloud-forwarder.log    - Cloud Forwarder service logs
data-collector.log     - Data Collector service logs
preprocessor.log       - Preprocessor service logs
```

View them:
```bash
# View all in real-time
tail -f /tmp/fog_logs/*.log

# View specific service
tail -f /tmp/fog_logs/cloud-forwarder.log
```

---

## **Quick Commands Reference**

```bash
# Start everything
./quick_start.sh

# View cloud forwarder logs
tail -f /tmp/fog_logs/cloud-forwarder.log

# Stop all services
pkill -f mosquitto; pkill -f simulator.py; pkill -f "app.py"

# Check if S3 is receiving data
aws s3 ls s3://fog-sensor-data-storing/sensor-data/ --recursive

# Check if local log is being written
tail -f /app/data/cloud_data.jsonl
```

---

## **System Architecture**

```
ESP32 Simulators (Publish every 1 second)
        ↓ [MQTT to localhost:1883]
   MQTT Broker (Local)
        ↓
Data Collector (Aggregates all 8 sensors)
        ├→ Preprocessor (Normalizes data)
        └→ Cloud Forwarder (S3 + IoT Core)
                ├→ S3 Bucket
                └→ AWS IoT Core
```

---

## **Success Indicators**

✅ All services are running (use `./test.sh status`)
✅ MQTT broker connected (see "Connected to MQTT broker" in logs)
✅ Data flowing (see "Aggregated feature vector" in data-collector logs)
✅ Cloud Forwarder publishing (see "Data published to IoT Core" in logs)
✅ Files in S3 (run `aws s3 ls s3://fog-sensor-data-storing/`)
✅ Messages in IoT Core (check MQTT Test Client in AWS Console)

---

**Happy Testing! 🎉**

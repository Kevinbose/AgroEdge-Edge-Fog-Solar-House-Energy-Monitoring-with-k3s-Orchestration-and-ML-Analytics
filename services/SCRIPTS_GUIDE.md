# Testing Scripts Summary

I've created **3 easy-to-use scripts** for testing your Fog Layer system:

---

## **1. `quick_start.sh` (⭐ Easiest)**

**One command to start everything:**
```bash
cd /Users/anirudh_44/PROJECTS/fog/services
./quick_start.sh
```

**What it does:**
- Installs all dependencies
- Starts MQTT broker
- Starts both ESP32 simulators
- Starts Cloud Forwarder, Data Collector, Preprocessor
- Shows live logs from all services
- Auto-stops everything with Ctrl+C

**Perfect for:**
- First time testing
- Complete system test
- Seeing data flow end-to-end

---

## **2. `test.sh` (Advanced)**

**Full control over services:**
```bash
./test.sh start          # Start all services
./test.sh stop           # Stop all services
./test.sh restart        # Restart services
./test.sh install        # Install dependencies only
./test.sh logs           # View logs
./test.sh status         # Check service status
```

**Perfect for:**
- Development/debugging
- Running individual services
- Restarting without reinstalling

---

## **3. `utils.sh` (Diagnostics)**

**Health checks and troubleshooting:**
```bash
./utils.sh health        # Full health check
./utils.sh status        # Check which services are running
./utils.sh ports         # Show port usage
./utils.sh s3            # List S3 files
./utils.sh iot           # Check AWS credentials
./utils.sh locallog      # Show local log file
./utils.sh cleanup       # Kill all services
```

**Perfect for:**
- Troubleshooting issues
- Verifying AWS setup
- Checking if services are running
- Cleaning up stuck processes

---

## **Quick Start (First Time)**

```bash
cd /Users/anirudh_44/PROJECTS/fog/services

# Start everything
./quick_start.sh

# In another terminal, verify data:
tail -f /app/data/cloud_data.jsonl     # Local log
aws s3 ls s3://fog-sensor-data-storing/ --recursive  # S3
```

---

## **Typical Testing Workflow**

```bash
# Terminal 1: Start all services
./quick_start.sh

# Terminal 2: Check status (wait 30 seconds for services to start)
./utils.sh health

# Terminal 3: Watch local log file
tail -f /app/data/cloud_data.jsonl

# Terminal 4: Check S3 every 10 seconds
watch -n 10 'aws s3 ls s3://fog-sensor-data-storing/ --recursive'
```

---

## **Common Commands**

```bash
# Start services
./quick_start.sh

# Check if running
./utils.sh status

# Stop all
./utils.sh cleanup

# View logs
tail -f /tmp/fog_logs/cloud-forwarder.log
tail -f /tmp/fog_logs/data-collector.log

# Verify S3
aws s3 ls s3://fog-sensor-data-storing/ --recursive

# Verify IoT Core
# Go to AWS Console > IoT Core > Test > MQTT Client
# Subscribe to: fog/sensors/data
```

---

## **Log Locations**

All logs are in: `/tmp/fog_logs/`

```
mosquitto.log          - MQTT broker
esp32-sim1.log         - ESP32 Simulator 1
esp32-sim2.log         - ESP32 Simulator 2
cloud-forwarder.log    - Cloud Forwarder (important!)
data-collector.log     - Data Collector
preprocessor.log       - Preprocessor
```

View all at once:
```bash
tail -f /tmp/fog_logs/*.log
```

---

## **What You'll See**

### **Expected Success Logs**

**Cloud Forwarder:**
```
INFO:__main__:✅ Connected to AWS IoT Core MQTT broker
INFO:__main__:✅ Data published to IoT Core topic: fog/sensors/data
```

**Data Collector:**
```
INFO:__main__:Aggregated feature vector: 8 sensors
INFO:__main__:Successfully forwarded data to Cloud Forwarder
```

**ESP32 Simulators:**
```
[ESP32-1] Publishing temperature: 28.5°C
[ESP32-1] Publishing humidity: 65%
```

---

## **Verify Data Flow**

### **1. Local Log File**
```bash
tail -f /app/data/cloud_data.jsonl
# Should see JSON lines every second
```

### **2. S3 Bucket**
```bash
aws s3 ls s3://fog-sensor-data-storing/sensor-data/ --recursive
# Should see files like: sensor-data/2026/01/03/uuid.json
```

### **3. AWS IoT Core**
1. Go to [AWS IoT Console](https://console.aws.amazon.com/iot)
2. Test → MQTT Client
3. Subscribe to: `fog/sensors/data`
4. Watch messages arrive every second ✅

---

## **Troubleshooting**

### **Port Already in Use**
```bash
./utils.sh cleanup
./quick_start.sh
```

### **AWS Certificate Error**
```bash
./utils.sh iot  # Check certificates exist
```

### **Services Not Starting**
```bash
./utils.sh status   # See what's running
./utils.sh ports    # See port usage
tail -f /tmp/fog_logs/*.log  # Check logs
```

### **No Data in S3**
```bash
./utils.sh logs     # Check Cloud Forwarder logs
# Look for: "✅ Data published to S3"
```

---

## **File Locations**

```
/Users/anirudh_44/PROJECTS/fog/services/
├── quick_start.sh         ← Start everything in one command
├── test.sh                ← Advanced control
├── utils.sh               ← Diagnostics & health checks
├── TESTING.md             ← Full documentation
└── services/
    ├── data-collector/
    ├── cloud-forwarder/
    ├── preprocessor/
    ├── esp32-simulator-1/
    ├── esp32-simulator-2/
    └── mosquitto.conf
```

---

## **Everything is Ready! 🎉**

**To start testing:**

```bash
cd /Users/anirudh_44/PROJECTS/fog/services
./quick_start.sh
```

**Check the logs and verify:**
- MQTT connection ✅
- Data aggregation ✅
- Cloud Forwarder publishing ✅
- S3 storage ✅
- IoT Core publishing ✅

---

**You're all set to test the complete Fog Layer system!** 🌫️

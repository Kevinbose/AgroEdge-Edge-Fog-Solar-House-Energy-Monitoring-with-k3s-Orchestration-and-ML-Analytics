# 🌫️ Fog Layer Testing - Quick Reference

## **3 Easy Ways to Test**

### **🚀 Fastest (Just Run This)**
```bash
cd /Users/anirudh_44/PROJECTS/fog/services
./quick_start.sh
```
**One command, everything starts!** Shows live logs of all services.

---

### **🎮 Full Control**
```bash
./test.sh start      # Start services
./test.sh stop       # Stop services
./test.sh restart    # Restart
./test.sh logs       # View logs
./test.sh status     # Check status
```

---

### **🔧 Diagnostics**
```bash
./utils.sh health      # Full health check
./utils.sh status      # Which services running
./utils.sh s3          # List S3 files
./utils.sh iot         # Check AWS setup
./utils.sh cleanup     # Kill everything
```

---

## **What to Expect (Success)**

### In Terminal Logs:
```
✅ Connected to AWS IoT Core MQTT broker
✅ Data published to IoT Core topic: fog/sensors/data
✅ Aggregated feature vector: 8 sensors
✅ Successfully forwarded data to Cloud Forwarder
```

### Data Verification:
```bash
# Local log
tail -f /app/data/cloud_data.jsonl

# S3 bucket
aws s3 ls s3://fog-sensor-data-storing/ --recursive

# IoT Core (AWS Console → Test → MQTT → Subscribe to "fog/sensors/data")
```

---

## **File Guide**

| File | Purpose |
|------|---------|
| `quick_start.sh` | 🌟 **Start here** - One command to test everything |
| `test.sh` | Advanced control over individual services |
| `utils.sh` | Diagnostics and health checks |
| `TESTING.md` | Complete testing documentation |
| `SCRIPTS_GUIDE.md` | Detailed guide to all scripts |

---

## **Step-by-Step First Test**

```bash
# 1. Navigate to services directory
cd /Users/anirudh_44/PROJECTS/fog/services

# 2. Start everything
./quick_start.sh

# 3. Wait 30 seconds for services to initialize

# 4. In another terminal, check data:
tail -f /app/data/cloud_data.jsonl

# 5. Check S3:
aws s3 ls s3://fog-sensor-data-storing/ --recursive

# 6. Check AWS IoT Core:
# - Go to AWS Console
# - IoT Core → Test → MQTT Client
# - Subscribe to "fog/sensors/data"
# - Watch messages arrive! ✅

# 7. Stop everything (in first terminal):
# Press Ctrl+C
```

---

## **Architecture Tested**

```
ESP32 Simulators ──MQTT──> MQTT Broker
                               │
                               ├──> Data Collector
                               │
                               ├──> Cloud Forwarder
                               │        ├──> S3 ✅
                               │        └──> IoT Core ✅
                               │
                               └──> Preprocessor
```

---

## **Services Started**

- ✅ MQTT Broker (Port 1883)
- ✅ ESP32 Simulator 1 (Publishes to MQTT)
- ✅ ESP32 Simulator 2 (Publishes to MQTT)
- ✅ Data Collector (Port 5005)
- ✅ Cloud Forwarder (Port 5004) ← **KEY SERVICE**
- ✅ Preprocessor (Port 5001)

---

## **Log Locations**

All logs: `/tmp/fog_logs/`

Most important:
- `cloud-forwarder.log` - Shows if data reaches AWS
- `data-collector.log` - Shows if MQTT is working
- `mosquitto.log` - Shows MQTT broker status

---

## **Common Issues & Fixes**

| Issue | Command |
|-------|---------|
| Port in use | `./utils.sh cleanup` |
| Services not running | `./utils.sh status` |
| AWS credentials wrong | `./utils.sh iot` |
| Check logs | `tail -f /tmp/fog_logs/*.log` |
| Full health check | `./utils.sh health` |

---

## **Everything Ready! 🎉**

Your system is now fully functional with:
- ✅ Fixed IoT Core authentication (using MQTT + certificates)
- ✅ S3 data storage
- ✅ Local log files
- ✅ Complete testing scripts
- ✅ Diagnostics tools

**To start testing:**
```bash
./quick_start.sh
```

---

**Questions? Check:**
- `TESTING.md` - Full documentation
- `SCRIPTS_GUIDE.md` - Script details
- `/tmp/fog_logs/` - Service logs

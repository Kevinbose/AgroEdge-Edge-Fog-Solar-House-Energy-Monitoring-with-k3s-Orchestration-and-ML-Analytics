# ESP32 Hardware Integration for FOG System

This directory contains everything needed to replace the simulator pods with real ESP32 microcontroller hardware.

## 📚 Documentation Files

### **QUICK_START.md** ⭐ START HERE
- 5-minute overview
- Step-by-step setup
- Essential commands
- Quick troubleshooting

### **STEP_BY_STEP_GUIDE.md**
- Comprehensive setup instructions
- Detailed hardware wiring
- Arduino IDE installation guide
- Testing procedures
- Full troubleshooting guide

## 🔧 Arduino Code Files

### **ESP32_SOLAR_DATA.ino**
Microcontroller code for ESP32-1 (Solar/PV Power Data):
- Reads solar power data (pv_power) from embedded CSV
- Sends via MQTT every 60 seconds (1-minute cycle)
- Button on GPIO35 toggles between NORMAL and ANOMALY data
- MQTT Topic: `sensors/esp32-1/pv_power`
- Contains 100 normal + 100 anomaly data samples

### **ESP32_LOAD_DATA.ino**
Microcontroller code for ESP32-2 (Load/House Power Data):
- Reads house load power data (load_power) from embedded CSV
- Sends via MQTT every 120 seconds (2-minute cycle)
- Button on GPIO35 toggles between NORMAL and ANOMALY data
- MQTT Topic: `sensors/esp32-2/load_power`
- Contains 100 normal + 100 anomaly data samples

**Key Differences:**
| Aspect | ESP32-1 (Solar) | ESP32-2 (Load) |
|--------|-----------------|----------------|
| Data Type | pv_power | load_power |
| Send Interval | 60 seconds | 120 seconds |
| Client ID | esp32-solar-sensor | esp32-load-sensor |
| MQTT Topic | sensors/esp32-1/pv_power | sensors/esp32-2/load_power |

## 🐍 Python Utility

### **extract_csv_data.py**
Extract data from the CSV file and generate C arrays for Arduino.

**Usage:**
```bash
# Extract 100 normal and 100 anomaly samples
python3 extract_csv_data.py --normal 100 --anomaly 100 --output arrays.h

# View extracted data
python3 extract_csv_data.py --csv /path/to/csv --normal 50 --anomaly 50

# Custom output location
python3 extract_csv_data.py --output /tmp/my_arrays.h
```

**Requirements:**
```bash
pip install -r requirements.txt
```

**Output:**
```c
const float normalSolarData[] = { ... };
const float anomalySolarData[] = { ... };
const float normalLoadData[] = { ... };
const float anomalyLoadData[] = { ... };
```

## 📋 Setup Checklist

### Phase 1: Preparation
- [ ] Read QUICK_START.md
- [ ] Gather all hardware (ESP32, buttons, resistors, cables)
- [ ] Have your WiFi SSID and password ready

### Phase 2: Arduino IDE Setup
- [ ] Download and install Arduino IDE 2.0+
- [ ] Add ESP32 board support for Espressif
- [ ] Install PubSubClient library by Nick O'Leary

### Phase 3: Configuration
- [ ] Find your PC/Kubernetes IP address
- [ ] Update WiFi credentials in both .ino files
- [ ] Update MQTT server address (point to your PC)

### Phase 4: Hardware Assembly
- [ ] Wire button to GPIO35 with pull-down resistor
- [ ] Connect USB cables to both ESP32 boards
- [ ] Verify power LEDs light up

### Phase 5: Software Upload
- [ ] Upload ESP32_SOLAR_DATA.ino to ESP32-1
- [ ] Upload ESP32_LOAD_DATA.ino to ESP32-2
- [ ] Verify Serial Monitor shows connection messages

### Phase 6: Kubernetes Integration
- [ ] Remove simulator pods from Kubernetes
- [ ] Restart FOG system services
- [ ] Verify data is flowing

## 🎯 Data Format

Both ESP32 devices publish JSON messages to MQTT in this format:

```json
{
  "device_id": "esp32-1",
  "pv_power": 100.50,
  "load_power": 2491.50,
  "timestamp": "2014-12-11T12:30:00+00:00",
  "data_type": "NORMAL"
}
```

**Fields:**
- `device_id`: "esp32-1" (solar) or "esp32-2" (load)
- `pv_power`: Solar power (Wh/min) - ESP32-1 only
- `load_power`: House power (Wh/min) - ESP32-2 only
- `timestamp`: ISO 8601 format with UTC timezone
- `data_type`: "NORMAL" or "ANOMALY" (toggle with button)

## 🔌 Hardware Wiring

### Button Connection (Same for both ESP32s)
```
Button
  ├─ One side: GPIO35
  └─ Other side: 3V3 (through 10kΩ pull-down to GND)
  
Resistor
  ├─ Between Button and GND
  └─ 10kΩ
```

### Pin Assignment
| Pin | Function |
|-----|----------|
| GPIO35 | Button input (normal/anomaly toggle) |
| 3V3 | 3.3V power supply |
| GND | Ground connection |

## 🚀 Deployment Commands

### Remove Simulator Pods
```powershell
# Delete ESP32 simulator deployments
kubectl delete deployment esp32-simulator-1 esp32-simulator-2 -n fog-system

# Delete associated ConfigMaps
kubectl delete configmap esp32-simulator-1-config esp32-simulator-2-config -n fog-system
```

### Restart FOG System
```powershell
# Scale up all services (deployments stay at 0)
kubectl scale deployment -n fog-system --all --replicas=1

# Or selectively start services
kubectl scale deployment data-collector ml-inference cloud-forwarder preprocessor mosquitto -n fog-system --replicas=1
```

### Monitor Data Flow
```powershell
# Watch data collector logs
kubectl logs deployment/data-collector -n fog-system -f --tail=30

# Watch ML inference
kubectl logs deployment/ml-inference -n fog-system -f --tail=30

# Watch S3 uploads
kubectl logs deployment/cloud-forwarder -n fog-system -f --tail=30
```

### MQTT Testing
```powershell
# Forward MQTT port
kubectl port-forward svc/mosquitto -n fog-system 1883:1883

# In another terminal - subscribe to all ESP32 topics
mosquitto_sub -h 192.168.x.x -t "sensors/#" -v
```

## 🔍 Verification Steps

### Step 1: Serial Connection
1. Open Arduino IDE
2. Go to Tools → Serial Monitor
3. Set Baud Rate: 115200
4. Should show WiFi and MQTT connection status

### Step 2: Button Test
```
Expected Serial Output:
  Button pressed! Switching to ANOMALY data
  [ANOMALY] PV Power: 95.50 Wh/min @ 2014-12-11 12:30:05+00:00
```

### Step 3: MQTT Verification
```powershell
# Terminal 1: Start port forward
kubectl port-forward svc/mosquitto -n fog-system 1883:1883

# Terminal 2: Subscribe to topics
mosquitto_sub -h 127.0.0.1 -t "sensors/#" -v
```

Expected output:
```
sensors/esp32-1/pv_power {"device_id":"esp32-1","pv_power":100.5,...}
sensors/esp32-2/load_power {"device_id":"esp32-2","load_power":2491.5,...}
```

### Step 4: Data Collector Verification
```powershell
kubectl logs deployment/data-collector -n fog-system -f --tail=20
```

Expected output:
```
[RECV] pv_power: 100.50 Wh/min | History: 1
[RECV] load_power: 2491.50 Wh/min | History: 1
```

## 📊 Data Source

Both Arduino sketches use data extracted from:
```
ml/processed_1min_residential3_training.csv
```

**Data Characteristics:**
- Normal data: First 100 samples marked as "grid_dependent"
- Anomaly data: 100 samples with any other label
- Time range: 2014-12-11 onwards
- Sampling: 1-minute intervals

**To Update Data:**
```bash
python3 extract_csv_data.py --normal 200 --anomaly 200 --output fresh_data.h
```

Then copy the generated arrays into the .ino files and re-upload.

## 🐛 Common Issues

### "Port COM3 not available"
- Unplug USB cable and reconnect
- Try a different USB port
- Install CH340 drivers (common ESP32 USB chip driver)

### "WiFi not connecting"
- Double-check SSID and password (case-sensitive)
- Ensure 2.4GHz WiFi (ESP32 doesn't support 5GHz)
- Check router firewall settings

### "MQTT connection failed"
- Verify broker IP is correct (use `ipconfig`)
- Ensure Kafka/MQTT broker is running
- Check port forwarding: `kubectl port-forward svc/mosquitto -n fog-system 1883:1883`

### "Data not appearing in data-collector"
- Check MQTT topics match (sensor/esp32-1/pv_power vs sensors/esp32-1/pv_power)
- Verify JSON formatting is correct
- Check data collector logs for connection issues

## 📚 References

- **Arduino IDE**: https://www.arduino.cc/en/software
- **ESP32 Documentation**: https://docs.espressif.com/
- **PubSubClient Library**: https://github.com/knolleary/pubsubclient
- **MQTT Protocol**: https://mqtt.org/

## 📞 Support

For detailed help, refer to:
1. **QUICK_START.md** - Quick overview
2. **STEP_BY_STEP_GUIDE.md** - Comprehensive guide
3. Comments in .ino files - Inline code documentation
4. Extract CSV script help: `python3 extract_csv_data.py --help`

---

**Ready to start?** Begin with QUICK_START.md! 🚀

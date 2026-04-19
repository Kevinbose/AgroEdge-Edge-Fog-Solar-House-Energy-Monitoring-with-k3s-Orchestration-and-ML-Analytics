# ESP32 Hardware Integration - QUICK START

## TL;DR (5-Minute Setup)

### 1. **Hardware Requirements** (Get These First)
- ✓ 2x ESP32 boards (ESP-WROOM-32)
- ✓ 2x USB-A to Micro-USB cables
- ✓ 2x Push buttons
- ✓ 2x 10kΩ resistors
- ✓ Breadboard + Jumper wires

### 2. **Arduino IDE Setup** (10 minutes)
```
Install Arduino IDE 2.0+
  ↓
Add ESP32 Board Package (https://raw.githubusercontent.com/espressif/arduino-esp32/gh-pages/package_esp32_index.json)
  ↓
Install PubSubClient Library (Nick O'Leary)
```

### 3. **Get Your Network Info** (2 minutes)
```powershell
# Get your PC IP
ipconfig | findstr "IPv4 Address"

# Expose MQTT broker
kubectl port-forward svc/mosquitto -n fog-system 1883:1883

# Get WiFi details
# SSID: YOUR_WIFI_NAME
# Password: YOUR_WIFI_PASSWORD
```

### 4. **Update Arduino Code** (2 minutes)
Edit both `.ino` files and change:
```cpp
const char* ssid = "YOUR_WIFI_SSID";
const char* password = "YOUR_WIFI_PASSWORD";
const char* mqtt_server = "192.168.x.x";  // Your PC IP
```

### 5. **Wire the Hardware** (5 minutes)
```
ESP32 Pin 35 ──── Button ──── 3V3
          GND ──── 10kΩ resistor ──── Button GND
```

### 6. **Upload to ESP32s** (5 minutes)
```
ESP32-1 (Solar):
  - Open ESP32_SOLAR_DATA.ino
  - Select Board: ESP32 Dev Module
  - Select COM port
  - Click Upload

ESP32-2 (Load):
  - Open ESP32_LOAD_DATA.ino
  - Select different COM port
  - Click Upload
```

### 7. **Test & Deploy** (3 minutes)
```powershell
# Open Serial Monitor (Baud: 115200)
# Should see WiFi and MQTT connection messages

# Remove simulator pods
kubectl delete deployment esp32-simulator-1 esp32-simulator-2 -n fog-system
kubectl delete configmap esp32-simulator-1-config esp32-simulator-2-config -n fog-system

# Restart system
kubectl scale deployment -n fog-system --all --replicas=1

# Watch logs
kubectl logs deployment/data-collector -n fog-system -f --tail=20
```

---

## Files Included

### 1. **ESP32_SOLAR_DATA.ino**
- Solar/PV power data sender
- Sends every 60 seconds (1-minute cycle)
- Button toggles between normal & anomaly data
- MQTT topic: `sensors/esp32-1/pv_power`

### 2. **ESP32_LOAD_DATA.ino**
- Load/house power data sender
- Sends every 120 seconds (2-minute cycle) 
- Button toggles between normal & anomaly data
- MQTT topic: `sensors/esp32-2/load_power`

### 3. **extract_csv_data.py**
- Extract data from CSV file
- Generate C arrays for Arduino
- Usage: `python3 extract_csv_data.py --normal 100 --anomaly 100`

### 4. **STEP_BY_STEP_GUIDE.md**
- Detailed setup instructions
- Troubleshooting guide
- Full reference documentation

---

## Data Format

**Both ESP32s send JSON over MQTT:**
```json
{
  "device_id": "esp32-1",           // or "esp32-2"
  "pv_power": 100.50,               // Solar data (ESP32-1)
  "load_power": 2491.50,            // Load data (ESP32-2)
  "timestamp": "2014-12-11 12:30:00+00:00",
  "data_type": "NORMAL"             // or "ANOMALY"
}
```

---

## Data Toggle Mechanism

**Press Button to Switch:**
- **First Press**: NORMAL → ANOMALY
- **Second Press**: ANOMALY → NORMAL
- Resets data index each time
- Sends updated data immediately

**Embedded Data:**
- **Normal**: 100 samples from CSV (regular operation)
- **Anomaly**: 100 samples from CSV (anomaly patterns)
- Data cycles through arrays automatically every 60/120 seconds

---

## Integration with FOG System

### Data Flow:
```
ESP32-1 (Solar)
    ↓
  MQTT  ← ESP32-2 (Load) 
    ↓
Data Collector (AVERAGING)
    ├→ Preprocessor (NORMALIZE)
    ├→ ML Inference (FORECAST)
    └→ Cloud Forwarder (S3 UPLOAD)
```

### Kubernetes Commands:
```powershell
# Remove simulator pods
kubectl delete deployment esp32-simulator-1 esp32-simulator-2 -n fog-system
kubectl delete configmap esp32-simulator-1-config esp32-simulator-2-config -n fog-system

# View system status
kubectl get pods -n fog-system

# Monitor data flow
kubectl logs deployment/data-collector -n fog-system -f

# Check S3 uploads
kubectl logs deployment/cloud-forwarder -n fog-system -f
```

---

## Troubleshooting Checklist

| Issue | Solution |
|-------|----------|
| COM port not found | Reinstall USB drivers, try different cable |
| WiFi not connecting | Check SSID/password, ensure 2.4GHz |
| MQTT not connecting | Verify broker IP, check port forwarding |
| Data not appearing | Check serial monitor for errors |
| Button not working | Verify GPIO35 connection, test with Serial |
| Compilation error | Ensure PubSubClient library is installed |

---

## Next Steps

1. **Gather Hardware** from the list above
2. **Install Arduino IDE 2.0+**
3. **Add ESP32 Board Support**
4. **Review STEP_BY_STEP_GUIDE.md** for detailed instructions
5. **Update WiFi settings** in the .ino files
6. **Upload to both ESP32s**
7. **Test with Serial Monitor**
8. **Remove simulator pods** from Kubernetes
9. **Start the system** and monitor logs

---

## Support Reference

**Arduino IDE Documentation:**
https://docs.arduino.cc/software/ide-v2/

**ESP32 Documentation:**
https://docs.espressif.com/projects/esp-idf/en/latest/esp32/

**PubSubClient Library:**
https://github.com/knolleary/pubsubclient

**Kubernetes MQTT Access:**
```powershell
kubectl port-forward svc/mosquitto -n fog-system 1883:1883
```

---

**Questions?** Check STEP_BY_STEP_GUIDE.md for comprehensive troubleshooting!

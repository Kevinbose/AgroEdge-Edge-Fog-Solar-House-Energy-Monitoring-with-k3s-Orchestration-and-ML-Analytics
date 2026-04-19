# ESP32 Hardware Integration - Complete Setup Guide

## Overview
Replace simulator pods with 2 actual ESP32 microcontrollers:
- **ESP32-1**: Solar data (pv_power) with house button for normal/anomaly toggle
- **ESP32-2**: Load/House data (load_power) with house button for normal/anomaly toggle

Both devices read pre-processed data from CSV and send via MQTT to the data-collector pod.

---

## Phase 1: Prerequisites & Hardware Setup

### Required Hardware:
- 2x ESP32 Development Boards (ESP-WROOM-32 or similar)
- 2x USB-A to Micro-USB cables (for programming)
- 2x Push buttons (momentary switches)
- 2x 10kΩ resistors (for pull-down resistors)
- Breadboard or PCB
- Jumper wires
- WiFi network with MQTT broker access

### Required Software:
1. **Arduino IDE 2.0+** - Download from https://www.arduino.cc/en/software
2. **ESP32 Board Support** - Via Arduino Boards Manager
3. **MQTT Library** - PubSubClient by Nick O'Leary

---

## Phase 2: Arduino IDE Setup

### Step 1: Install Arduino IDE 2.0
- Download from https://www.arduino.cc/en/software
- Install following OS-specific instructions

### Step 2: Add ESP32 Board Support
1. Open Arduino IDE
2. Go to **File → Preferences**
3. In "Additional Boards Manager URLs", add:
   ```
   https://raw.githubusercontent.com/espressif/arduino-esp32/gh-pages/package_esp32_index.json
   ```
4. Click **OK**
5. Go to **Tools → Board → Boards Manager**
6. Search for "ESP32" and install **ESP32 by Espressif Systems** (latest version)
7. Click **Close**

### Step 3: Install Required Library (PubSubClient)
1. Go to **Sketch → Include Library → Manage Libraries**
2. Search for **"PubSubClient"** by Nick O'Leary
3. Click **Install** (version 2.8.0 or higher)
4. Close the Library Manager

---

## Phase 3: Network Configuration

### Step 1: Get ESP32-1 WiFi Settings
Connect to your WiFi network:
- SSID: `your-wifi-name`
- Password: `your-wifi-password`

### Step 2: Get MQTT Broker Details
From your Minikube/Kubernetes cluster, expose Mosquitto:

```powershell
# Forward MQTT port to localhost
kubectl port-forward svc/mosquitto -n fog-system 1883:1883
```

**MQTT Settings:**
- Broker Address: `192.168.x.x` (Your PC/Kubernetes IP)
- Port: `1883`
- Username: (none)
- Password: (none)

Find your PC IP:
```powershell
ipconfig | Select-String "IPv4 Address"
```

---

## Phase 4: Hardware Wiring

### ESP32 Pinout Reference:
```
ESP32 Board Layout:
D0, D1, D2, D3, ...  (left side GPIO pins)
3V3, GND             (power pins)
```

### Button Wiring for Both ESP32s:

**Normal Setup (Button = Pin 35, Pull-down to GND):**
```
Button ─── Pin 35 (GPIO35)
Button ─── 10kΩ resistor ─── GND
         └─ 3V3 (through button)
```

**Simplified (Using internal pull-down):**
- Button: One end to Pin 35, other end to 3V3
- Configure GPIO35 as INPUT_PULLDOWN in code

### Pin Configuration:
| ESP32 Pin | Purpose           |
|-----------|-------------------|
| Pin 35    | Button (Normal/Anomaly toggle) |
| GND       | Ground            |
| 3V3       | 3.3V Power        |

---

## Phase 5: Arduino Code Upload

### For ESP32-1 (Solar/PV Power Data):

1. **Create new sketch** in Arduino IDE
2. **Copy code from:** `ESP32_SOLAR_DATA.ino`
3. **Update these lines:**
   ```cpp
   const char* ssid = "YOUR_WIFI_SSID";
   const char* password = "YOUR_WIFI_PASSWORD";
   const char* mqtt_server = "192.168.x.x";  // Your PC/Kubernetes IP
   ```
4. Go to **Tools:**
   - Board: Select **ESP32 Dev Module**
   - Port: Select COM port (e.g., COM3)
   - Upload Speed: **115200**
   - Flash Freq: **80 MHz**
5. Click **Upload** ➜ Wait for "Installation completed successfully"

### For ESP32-2 (Load/House Power Data):

1. **Open second sketch** or **Save As new**
2. **Copy code from:** `ESP32_LOAD_DATA.ino`
3. **Update same WiFi/MQTT settings**
4. **Change MQTT topic to:**
   ```cpp
   const char* publish_topic = "sensors/esp32-2/load_power";
   ```
5. Select **different COM port** for second ESP32
6. Click **Upload**

---

## Phase 6: Hardware Testing

### Test 1: Serial Monitor Connection
1. After upload, open **Tools → Serial Monitor**
2. Set Baud Rate to **115200**
3. You should see:
   ```
   Connecting to WiFi: YOUR_SSID
   WiFi connected
   Attempting MQTT connection...
   Connected to MQTT broker
   ```

### Test 2: Button Functionality
1. Press the button on ESP32-1
2. Watch Serial Monitor for:
   ```
   Button pressed! Switching to ANOMALY data
   Sending anomaly data...
   
   [or]
   
   Button pressed! Switching to NORMAL data
   Sending normal data...
   ```

### Test 3: MQTT Message Verification
In another terminal:
```powershell
# Monitor MQTT messages
docker run -it eclipse-mosquitto mosquitto_sub -h 192.168.x.x -t "sensors/#"
```

Expected output:
```
sensors/esp32-1/pv_power
{"device_id":"esp32-1","pv_power":100.5,"timestamp":"2026-04-13T10:30:00+00:00"}

sensors/esp32-2/load_power
{"device_id":"esp32-2","load_power":2491.5,"timestamp":"2026-04-13T10:30:00+00:00"}
```

---

## Phase 7: Kubernetes Data-Collector Integration

### Remove Simulator Pods:
```powershell
# Delete ESP32 simulator deployments
kubectl delete deployment esp32-simulator-1 -n fog-system
kubectl delete deployment esp32-simulator-2 -n fog-system
kubectl delete configmap esp32-simulator-1-config -n fog-system
kubectl delete configmap esp32-simulator-2-config -n fog-system
```

### Restart System:
```powershell
# Scale up all other services
kubectl scale deployment -n fog-system --all --replicas=1

# Verify pods are running
kubectl get pods -n fog-system
```

### Monitor Data Flow:
```powershell
# Watch data collector logs for incoming MQTT data
kubectl logs deployment/data-collector -n fog-system -f --tail=50
```

Expected output:
```
[RECV] pv_power: 100.50 Wh/min | History: 1
[RECV] load_power: 2491.50 Wh/min | History: 1
```

---

## Phase 8: Data Management

### CSV Data Embedded in Code:
- Both Arduino sketches have embedded data arrays
- Normal data: First ~200 samples from CSV
- Anomaly data: Samples with anomalies from CSV
- Button toggles between them
- Data cycles through arrays (wraps around)

### To Update Data:
1. Run Python script: `extract_csv_data.py`
2. Copy generated arrays into Arduino code
3. Re-upload to ESP32s

---

## Phase 9: Troubleshooting

### Problem: "Port COM3 not available"
**Solution:**
- Unplug and replug USB cable
- Try different USB port
- Install USB drivers: https://www.silabs.com/developers/usb-to-uart-bridge-vcp-drivers

### Problem: "Upload failed"
**Solution:**
- Disconnect and reconnect USB
- Hold BOOT button while uploading
- Try lower upload speed (115200 → 115200)

### Problem: "WiFi cannot connect"
**Solution:**
- Check SSID and password (case-sensitive)
- Ensure 2.4GHz WiFi (not 5GHz)
- Check router firewall settings

### Problem: "MQTT connection failed"
**Solution:**
- Verify MQTT broker IP: `ipconfig`
- Ensure port 1883 is open
- Check Kubernetes service: `kubectl port-forward svc/mosquitto -n fog-system 1883:1883`
- Test with: `mosquitto_pub -h 192.168.x.x -t "test" -m "hello"`

---

## Phase 10: Full System Operation

### Once Everything Works:

1. **Start Kubernetes system:**
   ```powershell
   kubectl scale deployment -n fog-system --all --replicas=1
   ```

2. **Monitor system:**
   ```powershell
   kubectl get pods -n fog-system
   ```

3. **Toggle data types:**
   - Press button on ESP32-1 to switch solar data (normal ↔ anomaly)
   - Press button on ESP32-2 to switch load data (normal ↔ anomaly)

4. **Observe data flow:**
   ```powershell
   # Data collector (with averaging)
   kubectl logs deployment/data-collector -n fog-system -f
   
   # ML predictions
   kubectl logs deployment/ml-inference -n fog-system -f
   
   # S3 uploads
   kubectl logs deployment/cloud-forwarder -n fog-system -f
   ```

---

## Quick Reference

### Commands to Remember:

```powershell
# Enable MQTT access from host
kubectl port-forward svc/mosquitto -n fog-system 1883:1883

# Check pod status
kubectl get pods -n fog-system

# View ESP32 logs
kubectl logs deployment/data-collector -n fog-system -f --tail=30

# Start all services
kubectl scale deployment -n fog-system --all --replicas=1

# Stop all services
kubectl scale deployment -n fog-system --all --replicas=0
```

---

## Files to Use:
- `ESP32_SOLAR_DATA.ino` - Solar/PV data sender
- `ESP32_LOAD_DATA.ino` - Load/House data sender
- `extract_csv_data.py` - Extract and format CSV for embedding

**Next:** Open the Arduino code file and follow the instructions inside!

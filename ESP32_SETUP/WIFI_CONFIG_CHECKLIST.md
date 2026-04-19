# ESP32 WiFi Configuration Checklist

## 🔴 MUST UPDATE BEFORE UPLOADING TO ESP32

### ESP32-1 (SOLAR) - ESP32_SOLAR_DATA.ino

```cpp
// ✏️ FIND THIS (Line ~23):
const char* ssid = "VSBKA_4G";           // CHANGE THIS
const char* password = "vsbk123$";       // CHANGE THIS

// ✏️ REPLACE WITH:
const char* ssid = "YOUR_WIFI_SSID";
const char* password = "YOUR_WIFI_PASSWORD";

// ✅ KEEP THIS (Already correct):
const char* mqtt_server = "192.168.29.55";    // Your Kubernetes/PC IP
const int mqtt_port = 1883;
const char* publish_topic = "sensors/esp32-1/pv_power";
const char* client_id = "esp32-solar-sensor";
const unsigned long SEND_INTERVAL = 60000;     // 60 seconds
```

### ESP32-2 (LOAD) - ESP32_LOAD_DATA.ino

```cpp
// ✏️ FIND THIS (Line ~23):
const char* ssid = "VSBKA_4G";           // CHANGE THIS
const char* password = "vsbk123$";       // CHANGE THIS

// ✏️ REPLACE WITH:
const char* ssid = "YOUR_WIFI_SSID";
const char* password = "YOUR_WIFI_PASSWORD";

// ✅ KEEP THIS (Already correct):
const char* mqtt_server = "192.168.29.55";    // Your Kubernetes/PC IP
const int mqtt_port = 1883;
const char* publish_topic = "sensors/esp32-2/load_power";
const char* client_id = "esp32-load-sensor";
const unsigned long SEND_INTERVAL = 120000;    // 120 seconds
```

---

## 🔧 Hardware Wiring (Optional - for Button/LED)

### GPIO35 Button (Normal ↔ Anomaly Toggle)
```
ESP32 GPIO35 ----[10kΩ Resistor]---- GND (Pull-down)
ESP32 GPIO35 ----[Button]---- 3.3V
```

When button pressed → Switches between normal and anomaly data patterns

### Optional LED (Activity Indicator)
```
GPIO13 ----[330Ω Resistor]----[LED Anode]
LED Cathode ---- GND
```

---

## ⚡ Upload Steps (Arduino IDE)

1. **Install Arduino IDE 2.0+**
   - https://www.arduino.cc/en/software

2. **Add ESP32 Boards**
   - File → Preferences
   - Add to "Additional Boards Manager URLs":
     ```
     https://raw.githubusercontent.com/espressif/arduino-esp32/gh-pages/package_esp32_index.json
     ```
   - Tools → Board Manager → Search "ESP32" → Install

3. **Install Libraries**
   - Sketch → Include Library → Manage Libraries
   - Search and install:
     - PubSubClient (by Nick O'Leary)
     - ArduinoJson (by Benoit Blanchon) [already in sketches]

4. **Select Board**
   - Tools → Board → ESP32 → "ESP32 Dev Module"

5. **Select COM Port**
   - Tools → Port → COM# (watch port number when ESP32 is plugged in)

6. **Upload**
   - Tools → Upload (or Ctrl+U)
   - Wait for "Leaving... Hard resetting via RTS pin..."
   - Success message appears

7. **Verify**
   - Tools → Serial Monitor
   - Set baudrate to 115200
   - Should see connection logs

---

## 📋 Data Characteristics

### ESP32-1 (SOLAR/PV Power)
- **Topic:** `sensors/esp32-1/pv_power`
- **Send Interval:** 60 seconds (syncs with data collector)
- **Normal Data:** 0-1297 Wh/min (daytime solar generation)
- **Anomaly Data:** Random spikes and drops (cloud shadows, inverter faults)
- **Send Example:**
  ```json
  {"device_id":"esp32-1","pv_power":245.8,"timestamp":"2014-12-11 12:00:00+00:00"}
  ```

### ESP32-2 (LOAD/House Power)
- **Topic:** `sensors/esp32-2/load_power`
- **Send Interval:** 120 seconds (2x slower to show varied consumption)
- **Normal Data:** 0.002-44.9 kWh/min (residential load)
- **Anomaly Data:** Sudden spikes (appliance faults), zero readings (disconnections)
- **Send Example:**
  ```json
  {"device_id":"esp32-2","load_power":23.4,"timestamp":"2014-12-11 12:02:00+00:00"}
  ```

---

## 🧪 Testing Anomalies

### Method 1: Test Button
1. ESP32 boots in NORMAL mode (default)
2. Press GPIO35 button → LED blinks, switches to ANOMALY mode
3. Next MQTT message will contain anomaly data
4. Check ML-Inference logs for anomaly scores > 0.5
5. Press button again → Back to NORMAL mode

### Method 2: Monitor MQTT
```bash
# Terminal 1: Watch all messages
mosquitto_sub -h 192.168.29.55 -t "sensors/#"

# Terminal 2: Check anomaly scores (after deployment)
kubectl logs -f deployment/ml-inference -n fog-system | grep "anomaly"

# Should see:
# pv_anomaly_score: 0.89 (high = anomaly)
# load_anomaly_score: 0.12 (low = normal)
```

---

## ✅ Pre-Upload Checklist

- [ ] Updated WiFi SSID in both .ino files
- [ ] Updated WiFi password in both .ino files
- [ ] Verified MQTT server IP (192.168.29.55) is correct
- [ ] Arduino IDE installed
- [ ] ESP32 board support added
- [ ] PubSubClient library installed
- [ ] USB cable connected to ESP32-1
- [ ] Selected correct COM port
- [ ] Board set to "ESP32 Dev Module"
- [ ] Ready to upload ESP32_SOLAR_DATA.ino

---

## 📞 If Upload Fails

| Error | Solution |
|-------|----------|
| "Port not found" | Plug in ESP32, wait 2 seconds, refresh ports |
| "Failed to connect to ESP32" | Press RESET button on ESP32 during upload |
| "Compilation error" | Check Arduino IDE version (2.0+), reinstall ESP32 boards |
| "Timeout" | Check USB cable quality, try different port |

---

**Remember:** These are REAL ESP32 boards with pre-installed ino code!  
Only WiFi credentials and MQTT IP need updating.  
No other code changes required.

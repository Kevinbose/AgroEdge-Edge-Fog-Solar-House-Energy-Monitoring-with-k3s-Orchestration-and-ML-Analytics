/*
  ESP32-2: LOAD/HOUSE POWER DATA SENDER
  Sends load_power data from processed_1min_residential3_training.csv
  Button to toggle between NORMAL and ANOMALY data patterns
  
  Hardware:
  - ESP32 Dev Board
  - Push Button on GPIO35 (normal/anomaly toggle)
  - WiFi connection
  
  Software Dependencies:
  - PubSubClient library by Nick O'Leary (install via Arduino Library Manager)
  
  Data Format:
  {"device_id":"esp32-2","load_power":XXX.XX,"timestamp":"2014-12-11 HH:MM:SS+00:00"}
*/

#include <WiFi.h>
#include <PubSubClient.h>
#include <ArduinoJson.h>
#include <time.h>

// ============================================================================
// CONFIGURATION - UPDATE THESE WITH YOUR SETTINGS
// ============================================================================

// WiFi Configuration
const char* ssid = "VSBKA_4G";           // Change to your WiFi name
const char* password = "vsbk123$";   // Change to your WiFi password

// MQTT Configuration
const char* mqtt_server = "192.168.29.55";       // Change to your PC/Kubernetes IP
const int mqtt_port = 1883;
const char* publish_topic = "sensors/esp32-2/load_power";
const char* client_id = "esp32-load-sensor";

// GPIO Configuration
const int BUTTON_PIN = 35;                      // Button connected to GPIO35
const int DEBOUNCE_DELAY = 50;                  // Debounce time in ms

// ============================================================================
// GLOBAL VARIABLES
// ============================================================================

WiFiClient espClient;
PubSubClient client(espClient);

bool useAnomalyData = false;                    // Toggle between normal/anomaly
unsigned long lastButtonPress = 0;
int dataIndex = 0;                              // Current position in data array
unsigned long lastSendTime = 0;
const unsigned long SEND_INTERVAL = 60000;     // Send every 60 seconds (NEW: hardcoded for ML models)

// NTP Server for time synchronization
const char* ntpServer = "pool.ntp.org";
const long gmtOffset_sec = 0;
const int daylightOffset_sec = 0;

// ============================================================================
// NORMAL DATA - LOAD/HOUSE POWER (100 synthetic values, 100-2500W realistic patterns)
// Format: load_power values in Watts, represents realistic household load variability
// ============================================================================

const float normalLoadData[] = {
  480.2, 520.5, 550.3, 620.1, 680.4, 750.2, 820.5, 890.3, 950.2, 1050.1,
  1180.3, 1250.5, 1380.2, 1450.1, 1520.3, 1680.5, 1750.2, 1820.1, 1950.3, 2050.5,
  2120.2, 2180.1, 2250.3, 2300.5, 2350.2, 2380.1, 2420.3, 2450.5, 2480.2, 2420.1,
  2350.3, 2280.5, 2200.2, 2120.1, 2050.3, 1980.5, 1890.2, 1820.1, 1750.3, 1680.5,
  1600.2, 1520.1, 1450.3, 1380.5, 1300.2, 1220.1, 1150.3, 1080.5, 1020.2, 950.1,
  890.3, 850.5, 820.2, 780.1, 750.3, 720.5, 700.2, 680.1, 660.3, 650.5,
  640.2, 630.1, 620.3, 610.5, 600.2, 590.1, 580.3, 570.5, 560.2, 550.1,
  540.3, 530.5, 520.2, 510.1, 500.3, 490.5, 480.2, 470.1, 460.3, 450.5,
  440.2, 430.1, 420.3, 410.5, 400.2, 390.1, 380.3, 370.5, 360.2, 350.1,
  340.3, 330.5, 320.2, 310.1, 300.3, 290.5, 280.2, 270.1, 260.3, 250.5
};

const int normalLoadDataSize = sizeof(normalLoadData) / sizeof(normalLoadData[0]);

// ============================================================================
// ANOMALY DATA - UNUSUAL LOAD/HOUSE POWER PATTERNS (100 synthetic anomalies)
// Format: Values outside normal thresholds (<50W or >3000W) to trigger alerts
// Represents equipment failures, surges, or unusual consumption patterns
// ============================================================================

const float anomalyLoadData[] = {
  15.2, 25.5, 35.3, 45.1, 50.4, 52.2, 55.5, 58.3, 42.2, 28.1,
  3200.3, 3250.5, 3350.2, 3450.1, 3550.3, 3650.5, 3750.2, 3850.1, 3950.3, 4050.5,
  18.2, 38.1, 55.3, 22.5, 48.2, 12.1, 30.3, 45.5, 56.2, 8.1,
  3100.3, 3200.5, 3300.2, 3400.1, 3500.3, 3600.5, 3700.2, 3800.1, 3900.3, 4000.5,
  5.2, 15.5, 42.3, 35.1, 58.4, 22.2, 38.5, 52.3, 18.2, 45.1,
  3120.3, 3280.5, 3420.2, 3550.1, 3680.3, 3750.5, 3820.2, 3900.1, 3980.3, 4050.5,
  25.2, 48.1, 32.3, 58.5, 12.2, 42.1, 55.3, 28.5, 38.2, 18.1,
  3150.3, 3300.5, 3380.2, 3480.1, 3580.3, 3650.5, 3720.2, 3850.1, 3920.3, 3995.5,
  35.2, 12.5, 52.3, 42.1, 28.4, 58.2, 15.5, 45.3, 22.2, 38.1,
  3180.3, 3350.5, 3450.2, 3520.1, 3620.3, 3700.5, 3780.2, 3880.1, 3950.3, 4020.5
};

const int anomalyLoadDataSize = sizeof(anomalyLoadData) / sizeof(anomalyLoadData[0]);

// ============================================================================
// FUNCTION: Initialize WiFi Connection
// ============================================================================

void setupWiFi() {
  delay(10);
  Serial.println("\n");
  Serial.print("Connecting to WiFi: ");
  Serial.println(ssid);

  WiFi.mode(WIFI_STA);
  WiFi.begin(ssid, password);

  int attempts = 0;
  while (WiFi.status() != WL_CONNECTED && attempts < 20) {
    delay(500);
    Serial.print(".");
    attempts++;
  }

  if (WiFi.status() == WL_CONNECTED) {
    Serial.println("\nWiFi connected");
    Serial.print("IP address: ");
    Serial.println(WiFi.localIP());
    
    // Synchronize time with NTP server
    configTime(gmtOffset_sec, daylightOffset_sec, ntpServer);
    Serial.println("Time synchronized from NTP server");
  } else {
    Serial.println("\nFailed to connect to WiFi");
  }
}

// ============================================================================
// FUNCTION: Reconnect to MQTT Broker
// ============================================================================

void reconnectMQTT() {
  int attempts = 0;
  while (!client.connected() && attempts < 5) {
    Serial.print("Attempting MQTT connection... ");
    
    if (client.connect(client_id)) {
      Serial.println("connected");
    } else {
      Serial.print("failed, rc=");
      Serial.print(client.state());
      Serial.println(" try again in 5 seconds");
      delay(5000);
      attempts++;
    }
  }
}

// ============================================================================
// FUNCTION: Get Current Timestamp in ISO Format
// ============================================================================

String getTimestamp() {
  time_t now = time(nullptr);
  struct tm* timeinfo = gmtime(&now);
  
  char buffer[30];
  strftime(buffer, sizeof(buffer), "%Y-%m-%d %H:%M:%S+00:00", timeinfo);
  return String(buffer);
}

// ============================================================================
// FUNCTION: Send MQTT Message with Load Data
// ============================================================================

void sendLoadData() {
  // Select data source based on toggle
  float load_power;
  const char* dataType;
  
  if (useAnomalyData) {
    load_power = anomalyLoadData[dataIndex];
    dataType = "ANOMALY";
  } else {
    load_power = normalLoadData[dataIndex];
    dataType = "NORMAL";
  }
  
  // Create JSON payload
  DynamicJsonDocument doc(200);
  doc["device_id"] = "esp32-2";
  doc["load_power"] = load_power;
  doc["timestamp"] = getTimestamp();
  doc["data_type"] = dataType;
  
  // Convert to JSON string
  char jsonBuffer[256];
  serializeJson(doc, jsonBuffer);
  
  // Publish to MQTT
  if (client.publish(publish_topic, jsonBuffer)) {
    Serial.print("[");
    Serial.print(dataType);
    Serial.print("] Load Power: ");
    Serial.print(load_power);
    Serial.print(" Wh/min @ ");
    Serial.println(getTimestamp());
  } else {
    Serial.println("Failed to publish MQTT message");
  }
  
  // Increment and wrap around data index
  dataIndex++;
  if (useAnomalyData && dataIndex >= anomalyLoadDataSize) {
    dataIndex = 0;
  } else if (!useAnomalyData && dataIndex >= normalLoadDataSize) {
    dataIndex = 0;
  }
}

// ============================================================================
// FUNCTION: Handle Button Press (Toggle Normal/Anomaly)
// ============================================================================

void handleButtonPress() {
  if (digitalRead(BUTTON_PIN) == HIGH) {
    unsigned long currentTime = millis();
    
    if (currentTime - lastButtonPress > DEBOUNCE_DELAY) {
      useAnomalyData = !useAnomalyData;
      lastButtonPress = currentTime;
      
      Serial.print("Button pressed! Switching to ");
      Serial.println(useAnomalyData ? "ANOMALY data" : "NORMAL data");
      
      dataIndex = 0;  // Reset data index
      
      // Send immediately
      if (client.connected()) {
        sendLoadData();
      }
    }
  }
}

// ============================================================================
// SETUP: Initialize System
// ============================================================================

void setup() {
  Serial.begin(115200);
  delay(2000);
  
  Serial.println("\n\n================================");
  Serial.println("    ESP32-2: LOAD DATA SENDER");
  Serial.println("================================");
  
  // Initialize button pin
  pinMode(BUTTON_PIN, INPUT_PULLDOWN);
  
  // Connect to WiFi
  setupWiFi();
  
  // Setup MQTT
  client.setServer(mqtt_server, mqtt_port);
  
  Serial.println("\nSystem initialized");
  Serial.println("Press button to toggle NORMAL/ANOMALY data");
  Serial.println("Data will send automatically every 60 seconds");
}

// ============================================================================
// LOOP: Main Program Loop
// ============================================================================

void loop() {
  // Check WiFi connection
  if (WiFi.status() != WL_CONNECTED) {
    setupWiFi();
  }
  
  // Reconnect MQTT if needed
  if (!client.connected()) {
    reconnectMQTT();
  }
  
  // Process MQTT
  client.loop();
  
  // Check button
  handleButtonPress();
  
  // Send data periodically  (EVERY 2 MINUTES for ESP32-2)
  unsigned long currentTime = millis();
  if (currentTime - lastSendTime >= SEND_INTERVAL) {
    lastSendTime = currentTime;
    if (client.connected()) {
      sendLoadData();
    } else {
      Serial.println("MQTT not connected, skipping send");
    }
  }
  
  delay(10);  // Small delay to prevent watchdog timeout
}

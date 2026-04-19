/*
  ESP32-1: SOLAR POWER DATA SENDER
  Sends pv_power data from processed_1min_residential3_training.csv
  Button to toggle between NORMAL and ANOMALY data patterns
  
  Hardware:
  - ESP32 Dev Board
  - Push Button on GPIO35 (normal/anomaly toggle)
  - WiFi connection
  
  Software Dependencies:
  - PubSubClient library by Nick O'Leary (install via Arduino Library Manager)
  
  Data Format:
  {"device_id":"esp32-1","pv_power":XXX.XX,"timestamp":"2014-12-11 HH:MM:SS+00:00"}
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
const char* publish_topic = "sensors/esp32-1/pv_power";
const char* client_id = "esp32-solar-sensor";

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
const unsigned long SEND_INTERVAL = 60000;     // Send every 60 seconds (1 minute)

// NTP Server for time synchronization
const char* ntpServer = "pool.ntp.org";
const long gmtOffset_sec = 0;
const int daylightOffset_sec = 0;

// ============================================================================
// NORMAL DATA - SOLAR/PV POWER (100 synthetic values, 0-120W realistic circadian pattern)
// Format: pv_power values in Watts, follows solar irradiance circadian cycle
// Zero at night, peak around noon, zero again in evening
// ============================================================================

const float normalSolarData[] = {
  0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.2, 3.5, 8.2,
  15.3, 25.8, 38.5, 52.4, 65.2, 78.9, 85.3, 92.1, 98.5, 105.2,
  112.3, 114.5, 113.2, 114.8, 113.5, 114.2, 114.9, 112.3, 108.5, 102.1,
  95.4, 87.2, 78.5, 68.9, 58.2, 48.1, 38.5, 30.2, 22.8, 15.9,
  10.2, 5.8, 2.1, 0.5, 0.1, 0.0, 0.0, 0.0, 0.0, 0.0,
  0.0, 0.0, 1.5, 4.2, 9.8, 18.5, 30.2, 45.8, 62.3, 78.9,
  95.2, 108.5, 113.8, 113.9, 114.1, 112.4, 105.2, 98.1, 88.5, 78.2,
  68.5, 58.9, 48.2, 38.5, 30.1, 22.5, 15.8, 10.5, 6.2, 2.8,
  0.8, 0.2, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
  0.0, 2.3, 7.5, 16.2, 28.8, 45.5, 65.2, 82.5, 105.8, 114.8
};

const int normalSolarDataSize = sizeof(normalSolarData) / sizeof(normalSolarData[0]);

// ============================================================================
// ANOMALY DATA - UNUSUAL SOLAR/PV PATTERNS (100 synthetic anomalies)
// Format: Values outside normal thresholds (<5W or >=115W) to trigger alerts
// Represents sensor failures, shading errors, or equipment malfunction
// ============================================================================

const float anomalySolarData[] = {
  0.0, 2.1, 0.5, 1.8, 3.2, 115.2, 4.5, 125.8, 1.2, 0.0,
  145.3, 135.8, 2.5, 0.1, 155.2, 3.8, 0.0, 165.5, 4.2, 175.8,
  2.8, 185.2, 0.9, 195.5, 3.5, 0.0, 205.8, 1.5, 0.2, 215.2,
  4.8, 225.5, 0.3, 235.8, 2.1, 245.2, 115.5, 255.8, 0.8, 265.2,
  3.2, 0.0, 115.8, 1.9, 275.5, 4.1, 0.1, 285.8, 2.5, 295.2,
  0.7, 305.5, 3.8, 0.0, 115.2, 1.2, 0.9, 135.8, 4.5, 0.2,
  2.8, 155.2, 0.5, 3.1, 165.5, 175.8, 4.8, 188.2, 0.3, 2.1,
  195.5, 205.8, 118.5, 0.8, 3.5, 215.2, 225.5, 0.1, 235.8, 4.2,
  1.9, 245.2, 0.6, 2.5, 255.5, 265.8, 3.8, 275.2, 0.4, 1.2,
  285.5, 295.8, 115.2, 4.1, 305.2, 0.0, 2.8, 125.5, 0.9, 3.2
};

const int anomalySolarDataSize = sizeof(anomalySolarData) / sizeof(anomalySolarData[0]);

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
// FUNCTION: Send MQTT Message with Solar Data
// ============================================================================

void sendSolarData() {
  // Select data source based on toggle
  float pv_power;
  const char* dataType;
  
  if (useAnomalyData) {
    pv_power = anomalySolarData[dataIndex];
    dataType = "ANOMALY";
  } else {
    pv_power = normalSolarData[dataIndex];
    dataType = "NORMAL";
  }
  
  // Create JSON payload
  DynamicJsonDocument doc(200);
  doc["device_id"] = "esp32-1";
  doc["pv_power"] = pv_power;
  doc["timestamp"] = getTimestamp();
  doc["data_type"] = dataType;
  
  // Convert to JSON string
  char jsonBuffer[256];
  serializeJson(doc, jsonBuffer);
  
  // Publish to MQTT
  if (client.publish(publish_topic, jsonBuffer)) {
    Serial.print("[");
    Serial.print(dataType);
    Serial.print("] PV Power: ");
    Serial.print(pv_power);
    Serial.print(" Wh/min @ ");
    Serial.println(getTimestamp());
  } else {
    Serial.println("Failed to publish MQTT message");
  }
  
  // Increment and wrap around data index
  dataIndex++;
  if (useAnomalyData && dataIndex >= anomalySolarDataSize) {
    dataIndex = 0;
  } else if (!useAnomalyData && dataIndex >= normalSolarDataSize) {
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
        sendSolarData();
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
  Serial.println("    ESP32-1: SOLAR DATA SENDER");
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
  
  // Send data periodically
  unsigned long currentTime = millis();
  if (currentTime - lastSendTime >= SEND_INTERVAL) {
    lastSendTime = currentTime;
    if (client.connected()) {
      sendSolarData();
    } else {
      Serial.println("MQTT not connected, skipping send");
    }
  }
  
  delay(10);  // Small delay to prevent watchdog timeout
}

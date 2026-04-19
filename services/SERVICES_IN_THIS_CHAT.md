# Services Created/Discussed in This Chat

## 📋 **Complete List of Services**

### **1. ESP32 Simulators (2 Services)**

#### **ESP32 Simulator 1** (`esp32-simulator-1/`)
- **Purpose:** Simulates environmental sensors
- **Publishes to MQTT:**
  - Temperature (°C)
  - Humidity (%)
  - Pressure (hPa)
  - Gas Resistance (Ω)
- **Port:** N/A (MQTT publisher only)
- **Files:**
  - `simulator.py`
  - `requirements.txt`
  - `Dockerfile`

#### **ESP32 Simulator 2** (`esp32-simulator-2/`)
- **Purpose:** Simulates power sensors
- **Publishes to MQTT:**
  - RMS Current (A)
  - RMS Voltage (V)
  - Active Power (W)
  - Energy (Wh)
- **Port:** N/A (MQTT publisher only)
- **Files:**
  - `simulator.py`
  - `requirements.txt`
  - `Dockerfile`

---

### **2. Data Collector Service** (`data-collector/`)
- **Purpose:** Subscribes to MQTT, aggregates sensor data
- **Port:** 5005
- **Functionality:**
  - Subscribes to all 8 MQTT topics from both ESP32 simulators
  - Aggregates sensor readings into feature vectors
  - Forwards to Preprocessor service
  - Forwards to Cloud Forwarder service
- **AWS Integration:** None (local MQTT only)
- **Files:**
  - `app.py`
  - `requirements.txt`
  - `Dockerfile`

---

### **3. Preprocessor Service** (`preprocessor/`)
- **Purpose:** Cleans, normalizes data, writes to DynamoDB
- **Port:** 5001
- **Functionality:**
  - Receives aggregated data from Data Collector
  - Normalizes features to [0, 1] range
  - Cleans/validates sensor data
  - **Writes to DynamoDB** (optional, enabled via `ENABLE_DYNAMODB=true`)
  - Forwards preprocessed data to ML Inference
- **AWS Integration:** ✅ **DynamoDB**
- **Files:**
  - `app.py`
  - `requirements.txt`
  - `Dockerfile`

---

### **4. ML Inference Service** (`ml-inference/`)
- **Purpose:** Runs ML predictions, anomaly detection
- **Port:** 5002
- **Functionality:**
  - Receives preprocessed data from Preprocessor
  - Runs ML prediction (placeholder/local model)
  - **Optionally invokes AWS Lambda** (if `ENABLE_LAMBDA=true`)
  - **Optionally invokes AWS SageMaker** (if `ENABLE_SAGEMAKER=true`)
  - Detects anomalies based on threshold
  - Forwards anomalies to Alert Manager
  - Forwards all data to Cloud Forwarder
- **AWS Integration:** ✅ **Lambda** (optional), ✅ **SageMaker** (optional)
- **Files:**
  - `app.py`
  - `requirements.txt`
  - `Dockerfile`

---

### **5. Alert Manager Service** (`alert-manager/`)
- **Purpose:** Processes alerts, sends SNS notifications
- **Port:** 5003
- **Functionality:**
  - Receives anomaly alerts from ML Inference
  - Prints alerts to console
  - **Sends notifications via Amazon SNS** (if `ENABLE_SNS=true`)
  - Formats alert messages with sensor values
- **AWS Integration:** ✅ **Amazon SNS**
- **Files:**
  - `app.py`
  - `requirements.txt`
  - `Dockerfile`

---

### **6. Cloud Forwarder Service** (`cloud-forwarder/`)
- **Purpose:** Publishes to IoT Core, stores in S3
- **Port:** 5004
- **Functionality:**
  - Receives aggregated data from Data Collector
  - **Publishes to AWS IoT Core** (if `ENABLE_IOT_CORE=true`)
  - **Stores data in S3** (if `ENABLE_S3=true`)
  - Optional local file logging
- **AWS Integration:** ✅ **AWS IoT Core**, ✅ **S3**
- **Files:**
  - `app.py`
  - `requirements.txt`
  - `Dockerfile`

---

## 🔄 **Complete Data Flow**

```
ESP32 Simulator 1 ──┐
                    ├──> MQTT Broker ──> Data Collector ──┬──> Preprocessor ──> DynamoDB ✅
ESP32 Simulator 2 ──┘                                        │
                                                             ├──> Cloud Forwarder ──┬──> IoT Core ✅
                                                             │                      └──> S3 ✅
                                                             │
                                                             └──> Preprocessor ──> ML Inference ──> Alert Manager ──> SNS ✅
```

---

## 📊 **Services Summary Table**

| Service | Port | AWS Integration | Purpose |
|---------|------|------------------|---------|
| ESP32 Simulator 1 | - | None | Generate environmental sensor data |
| ESP32 Simulator 2 | - | None | Generate power sensor data |
| Data Collector | 5005 | None | Aggregate MQTT data, route to services |
| Preprocessor | 5001 | **DynamoDB** | Normalize data, write to DynamoDB |
| ML Inference | 5002 | **Lambda**, **SageMaker** | Run predictions, detect anomalies |
| Alert Manager | 5003 | **SNS** | Process alerts, send notifications |
| Cloud Forwarder | 5004 | **IoT Core**, **S3** | Publish to IoT, store in S3 |

---

## 🎯 **AWS Services Used**

1. ✅ **DynamoDB** - Preprocessor writes preprocessed features
2. ✅ **S3** - Cloud Forwarder stores sensor data
3. ✅ **AWS IoT Core** - Cloud Forwarder publishes sensor data
4. ✅ **Amazon SNS** - Alert Manager sends notifications
5. ⚠️ **Lambda** - ML Inference (optional)
6. ⚠️ **SageMaker** - ML Inference (optional)

---

## 📁 **All Files Created in This Chat**

### **Service Code:**
- `esp32-simulator-1/simulator.py`
- `esp32-simulator-1/requirements.txt`
- `esp32-simulator-1/Dockerfile`
- `esp32-simulator-2/simulator.py`
- `esp32-simulator-2/requirements.txt`
- `esp32-simulator-2/Dockerfile`
- `data-collector/app.py`
- `data-collector/requirements.txt`
- `data-collector/Dockerfile`
- `preprocessor/app.py`
- `preprocessor/requirements.txt`
- `preprocessor/Dockerfile`
- `ml-inference/app.py`
- `ml-inference/requirements.txt`
- `ml-inference/Dockerfile`
- `alert-manager/app.py`
- `alert-manager/requirements.txt`
- `alert-manager/Dockerfile`
- `cloud-forwarder/app.py`
- `cloud-forwarder/requirements.txt`
- `cloud-forwarder/Dockerfile`

### **Documentation:**
- `README.md` - Main documentation
- `AWS_CONFIGURATION.md` - AWS setup guide
- `REQUIRED_SERVICES.md` - Services needed for AWS setup
- `SERVICES_IN_THIS_CHAT.md` - This file
- `build-all.sh` - Build script for all Docker images

---

## ✅ **Total: 7 Services**

- 2 ESP32 Simulators
- 5 Microservices (Data Collector, Preprocessor, ML Inference, Alert Manager, Cloud Forwarder)

All services are ready to deploy in your Kubernetes (k3d) cluster! 🚀
















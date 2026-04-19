# Required Services for Your AWS Setup

Since you have **S3, DynamoDB, and IoT Core** ready, here are the services you need:

## ✅ **Core Services Required**

### **1. Cloud Forwarder Service** ⭐ **REQUIRED**
**Purpose:** Publishes to IoT Core and stores data in S3

**AWS Services Used:**
- ✅ **AWS IoT Core** - Publishes sensor data via MQTT
- ✅ **S3** - Stores aggregated sensor data as JSON files

**Configuration Needed:**
```bash
ENABLE_IOT_CORE=true
AWS_IOT_ENDPOINT=your-endpoint.iot.us-east-1.amazonaws.com
AWS_IOT_TOPIC=sensors/data
ENABLE_S3=true
S3_BUCKET_NAME=your-bucket-name
AWS_REGION=us-east-1
AWS_ACCESS_KEY_ID=your_key
AWS_SECRET_ACCESS_KEY=your_secret
```

**Port:** 5004

---

### **2. Preprocessor Service** ⭐ **REQUIRED**
**Purpose:** Writes preprocessed features to DynamoDB

**AWS Services Used:**
- ✅ **DynamoDB** - Stores normalized feature vectors

**Configuration Needed:**
```bash
ENABLE_DYNAMODB=true
DYNAMODB_TABLE_NAME=your-table-name
AWS_REGION=us-east-1
AWS_ACCESS_KEY_ID=your_key
AWS_SECRET_ACCESS_KEY=your_secret
```

**Port:** 5001

---

## 🔄 **Supporting Services (For Complete Pipeline)**

These services are needed to feed data to the AWS services:

### **3. Data Collector Service** ⭐ **REQUIRED**
**Purpose:** Aggregates MQTT sensor data and forwards to Preprocessor and Cloud Forwarder

**Why Needed:**
- Subscribes to MQTT topics from ESP32 simulators
- Aggregates all 8 sensor readings
- Forwards to Preprocessor (which writes to DynamoDB)
- Forwards to Cloud Forwarder (which publishes to IoT Core and stores in S3)

**Configuration Needed:**
```bash
MQTT_BROKER_HOST=mosquitto
MQTT_BROKER_PORT=1883
PREPROCESSOR_URL=http://preprocessor:5001/process
CLOUD_FORWARDER_URL=http://cloud-forwarder:5004/forward
```

**Port:** 5005

---

### **4. ESP32 Simulators** (2 services) ⭐ **REQUIRED**
**Purpose:** Generate synthetic sensor data and publish to MQTT

**Why Needed:**
- ESP32 Simulator 1: Publishes Temperature, Humidity, Pressure, Gas Resistance
- ESP32 Simulator 2: Publishes Current, Voltage, Power, Energy
- Data Collector subscribes to these MQTT topics

**Configuration Needed:**
```bash
MQTT_BROKER_HOST=mosquitto
MQTT_BROKER_PORT=1883
PUBLISH_INTERVAL=1.0
```

---

## 📊 **Optional Services (For Full System)**

### **5. ML Inference Service** (Optional)
**Purpose:** Runs ML predictions on preprocessed data

**Why Optional:**
- If you only want to store data in AWS (S3, DynamoDB, IoT Core), you don't need this
- If you want anomaly detection/alerts, you need this

**Port:** 5002

---

### **6. Alert Manager Service** (Optional)
**Purpose:** Receives anomaly alerts and sends SNS notifications

**Why Optional:**
- Only needed if you're using ML Inference for anomaly detection
- Can send alerts via Amazon SNS

**Port:** 5003

---

## 🎯 **Minimum Required Services for Your Setup**

To use your **S3, DynamoDB, and IoT Core**, you need at minimum:

1. ✅ **ESP32 Simulator 1** - Publishes environmental sensors
2. ✅ **ESP32 Simulator 2** - Publishes power sensors
3. ✅ **MQTT Broker** (Mosquitto) - Message broker
4. ✅ **Data Collector** - Aggregates and routes data
5. ✅ **Preprocessor** - Writes to DynamoDB
6. ✅ **Cloud Forwarder** - Publishes to IoT Core and stores in S3

**Total: 6 services** (2 simulators + 4 microservices)

---

## 📋 **Complete Data Flow**

```
ESP32 Simulator 1 ──┐
                    ├──> MQTT Broker ──> Data Collector
ESP32 Simulator 2 ──┘                      │
                                            ├──> Preprocessor ──> DynamoDB ✅
                                            │
                                            └──> Cloud Forwarder ──> IoT Core ✅
                                                                    └──> S3 ✅
```

---

## 🚀 **Quick Start Configuration**

### **Step 1: Configure Preprocessor (DynamoDB)**

In your Kubernetes deployment, set:
```yaml
env:
  - name: ENABLE_DYNAMODB
    value: "true"
  - name: DYNAMODB_TABLE_NAME
    value: "your-table-name"  # Your DynamoDB table name
  - name: AWS_REGION
    value: "us-east-1"  # Your AWS region
  - name: AWS_ACCESS_KEY_ID
    valueFrom:
      secretKeyRef:
        name: aws-credentials
        key: access-key-id
  - name: AWS_SECRET_ACCESS_KEY
    valueFrom:
      secretKeyRef:
        name: aws-credentials
        key: secret-access-key
```

### **Step 2: Configure Cloud Forwarder (IoT Core + S3)**

In your Kubernetes deployment, set:
```yaml
env:
  - name: ENABLE_IOT_CORE
    value: "true"
  - name: AWS_IOT_ENDPOINT
    value: "your-endpoint.iot.us-east-1.amazonaws.com"  # Your IoT endpoint
  - name: AWS_IOT_TOPIC
    value: "sensors/data"  # Your IoT topic
  - name: ENABLE_S3
    value: "true"
  - name: S3_BUCKET_NAME
    value: "your-bucket-name"  # Your S3 bucket name
  - name: AWS_REGION
    value: "us-east-1"
  - name: AWS_ACCESS_KEY_ID
    valueFrom:
      secretKeyRef:
        name: aws-credentials
        key: access-key-id
  - name: AWS_SECRET_ACCESS_KEY
    valueFrom:
      secretKeyRef:
        name: aws-credentials
        key: secret-access-key
```

### **Step 3: Create Kubernetes Secret**

```bash
kubectl create secret generic aws-credentials \
  --from-literal=AWS_ACCESS_KEY_ID=your_key \
  --from-literal=AWS_SECRET_ACCESS_KEY=your_secret \
  --from-literal=AWS_REGION=us-east-1
```

---

## ✅ **Summary**

**For S3, DynamoDB, and IoT Core integration, you need:**

| Service | Purpose | AWS Service |
|---------|---------|-------------|
| ESP32 Simulator 1 | Generate sensor data | - |
| ESP32 Simulator 2 | Generate sensor data | - |
| Data Collector | Aggregate & route | - |
| **Preprocessor** | **Write features** | **DynamoDB** ✅ |
| **Cloud Forwarder** | **Publish & store** | **IoT Core + S3** ✅ |

**Optional:**
- ML Inference (if you want predictions)
- Alert Manager (if you want alerts)

---

**All services are ready in your `services/` directory!** Just configure the environment variables and deploy. 🚀
















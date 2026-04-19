# Fog Layer Simulation Services with AWS Integration

This directory contains all microservices and ESP32 simulators for the fog layer system with AWS cloud integration.

## Architecture Overview

```
ESP32 Simulator 1 (Environmental) → MQTT Broker
ESP32 Simulator 2 (Power)         → MQTT Broker
                                        ↓
                              Data Collector Service
                                        ↓
                    ┌───────────────────┴───────────────────┐
                    ↓                                       ↓
            Preprocessor Service                    Cloud Forwarder Service
                    ↓                                       ↓
            ML Inference Service                    AWS IoT Core + S3
                    ↓
            Alert Manager Service
```

## Services

### 1. ESP32 Simulators

- **esp32-simulator-1**: Publishes Temperature, Humidity, Pressure, Gas Resistance
- **esp32-simulator-2**: Publishes RMS Current, RMS Voltage, Active Power, Energy

### 2. Microservices

- **data-collector** (Port 5005): Subscribes to MQTT, aggregates sensor data
- **preprocessor** (Port 5001): Normalizes and cleans sensor data, optionally writes to DynamoDB
- **ml-inference** (Port 5002): Runs ML predictions, optionally invokes Lambda/SageMaker
- **alert-manager** (Port 5003): Processes and displays alerts
- **cloud-forwarder** (Port 5004): Publishes to AWS IoT Core, stores in S3

## AWS Integration

### Configuration Required

Before deploying, you need to configure AWS credentials and resources:

#### 1. AWS Credentials

Set environment variables or use IAM roles:
```bash
export AWS_ACCESS_KEY_ID=your_access_key
export AWS_SECRET_ACCESS_KEY=your_secret_key
export AWS_REGION=us-east-1
```

#### 2. Preprocessor Service (DynamoDB)

Set these environment variables:
```bash
export ENABLE_DYNAMODB=true
export DYNAMODB_TABLE_NAME=sensor-features
export AWS_REGION=us-east-1
```

**TODO Markers in code:**
- Line ~30: `self.aws_region` - Set your AWS region
- Line ~31: `self.dynamodb_table_name` - Set your DynamoDB table name
- Line ~40: AWS credentials configuration comment

#### 3. ML Inference Service (Lambda/SageMaker)

Set these environment variables:
```bash
# For Lambda
export ENABLE_LAMBDA=true
export LAMBDA_FUNCTION_NAME=ml-inference

# For SageMaker
export ENABLE_SAGEMAKER=true
export SAGEMAKER_ENDPOINT_NAME=ml-endpoint

export AWS_REGION=us-east-1
```

**TODO Markers in code:**
- Line ~20: `self.aws_region` - Set your AWS region
- Line ~22: `self.lambda_function_name` - Set your Lambda function name
- Line ~23: `self.sagemaker_endpoint_name` - Set your SageMaker endpoint name
- Line ~30: AWS credentials configuration comment

#### 4. Cloud Forwarder Service (IoT Core + S3)

Set these environment variables:
```bash
export ENABLE_IOT_CORE=true
export AWS_IOT_ENDPOINT=your-endpoint.iot.us-east-1.amazonaws.com
export AWS_IOT_TOPIC=sensors/data

export ENABLE_S3=true
export S3_BUCKET_NAME=sensor-data-bucket

export AWS_REGION=us-east-1
```

**TODO Markers in code:**
- Line ~15: `self.aws_region` - Set your AWS region
- Line ~16: `self.s3_bucket_name` - Set your S3 bucket name
- Line ~17: `self.iot_endpoint` - Set your AWS IoT Core endpoint
- Line ~18: `self.iot_topic` - Set your IoT topic
- Line ~40: AWS credentials and IoT certificates configuration comment

### AWS Resources to Create

1. **DynamoDB Table** (`sensor-features`)
   - Partition key: `timestamp` (String)
   - Attributes: `features` (Number Set), `raw_values` (Map)

2. **S3 Bucket** (`sensor-data-bucket`)
   - Create bucket in your AWS region
   - Set appropriate IAM permissions

3. **AWS IoT Core**
   - Create IoT thing/policy
   - Get endpoint URL
   - Configure certificates (if using mutual TLS)

4. **Lambda Function** (optional)
   - Create Lambda function for ML inference
   - Set up IAM role with necessary permissions

5. **SageMaker Endpoint** (optional)
   - Deploy your ML model to SageMaker
   - Get endpoint name

## Building Docker Images

### Build all images:

```bash
cd services
./build-all.sh
```

### Or build individually:

```bash
# ESP32 Simulators
cd esp32-simulator-1 && docker build -t esp32-simulator-1:latest .
cd ../esp32-simulator-2 && docker build -t esp32-simulator-2:latest .

# Microservices
cd ../data-collector && docker build -t data-collector:latest .
cd ../preprocessor && docker build -t preprocessor:latest .
cd ../ml-inference && docker build -t ml-inference:latest .
cd ../alert-manager && docker build -t alert-manager:latest .
cd ../cloud-forwarder && docker build -t cloud-forwarder:latest .
```

## Environment Variables

### ESP32 Simulators

- `MQTT_BROKER_HOST`: MQTT broker hostname (default: `mosquitto`)
- `MQTT_BROKER_PORT`: MQTT broker port (default: `1883`)
- `CLIENT_ID`: MQTT client ID
- `DEVICE_ID`: Device identifier (default: `esp32-1` or `esp32-2`)
- `PUBLISH_INTERVAL`: Publishing interval in seconds (default: `1.0`)

### Data Collector

- `MQTT_BROKER_HOST`: MQTT broker hostname (default: `mosquitto`)
- `MQTT_BROKER_PORT`: MQTT broker port (default: `1883`)
- `PREPROCESSOR_URL`: Preprocessor service URL (default: `http://preprocessor:5001/process`)
- `CLOUD_FORWARDER_URL`: Cloud Forwarder service URL (default: `http://cloud-forwarder:5004/forward`)
- `AGGREGATION_WINDOW`: Aggregation window in seconds (default: `1.0`)
- `PORT`: Service port (default: `5005`)

### Preprocessor

- `ML_INFERENCE_URL`: ML Inference service URL (default: `http://ml-inference:5002/predict`)
- `ENABLE_DYNAMODB`: Enable DynamoDB writes (default: `false`)
- `DYNAMODB_TABLE_NAME`: DynamoDB table name (default: `sensor-features`)
- `AWS_REGION`: AWS region (default: `us-east-1`)
- `PORT`: Service port (default: `5001`)

### ML Inference

- `ALERT_MANAGER_URL`: Alert Manager service URL (default: `http://alert-manager:5003/alert`)
- `ENABLE_LAMBDA`: Enable Lambda invocation (default: `false`)
- `LAMBDA_FUNCTION_NAME`: Lambda function name (default: `ml-inference`)
- `ENABLE_SAGEMAKER`: Enable SageMaker invocation (default: `false`)
- `SAGEMAKER_ENDPOINT_NAME`: SageMaker endpoint name (default: `ml-endpoint`)
- `ANOMALY_THRESHOLD`: Anomaly detection threshold (default: `0.7`)
- `AWS_REGION`: AWS region (default: `us-east-1`)
- `PORT`: Service port (default: `5002`)

### Alert Manager

- `PORT`: Service port (default: `5003`)

### Cloud Forwarder

- `ENABLE_IOT_CORE`: Enable IoT Core publishing (default: `true`)
- `AWS_IOT_ENDPOINT`: AWS IoT Core endpoint URL
- `AWS_IOT_TOPIC`: IoT topic (default: `sensors/data`)
- `ENABLE_S3`: Enable S3 storage (default: `true`)
- `S3_BUCKET_NAME`: S3 bucket name (default: `sensor-data-bucket`)
- `ENABLE_LOCAL_LOG`: Enable local file logging (default: `true`)
- `OUTPUT_DIR`: Output directory (default: `/app/data`)
- `OUTPUT_FILE`: Output filename (default: `cloud_data.jsonl`)
- `AWS_REGION`: AWS region (default: `us-east-1`)
- `PORT`: Service port (default: `5004`)

## Testing Services Locally

### 1. Start MQTT Broker (Mosquitto)

```bash
docker run -it -p 1883:1883 eclipse-mosquitto:latest
```

### 2. Set AWS Credentials (if testing AWS integration)

```bash
export AWS_ACCESS_KEY_ID=your_key
export AWS_SECRET_ACCESS_KEY=your_secret
export AWS_REGION=us-east-1
```

### 3. Start Services

```bash
# Terminal 1: ESP32 Simulator 1
cd esp32-simulator-1
python simulator.py

# Terminal 2: ESP32 Simulator 2
cd esp32-simulator-2
python simulator.py

# Terminal 3: Data Collector
cd data-collector
python app.py

# Terminal 4: Preprocessor
cd preprocessor
export ENABLE_DYNAMODB=false  # Disable if not configured
python app.py

# Terminal 5: ML Inference
cd ml-inference
export ENABLE_LAMBDA=false  # Disable if not configured
export ENABLE_SAGEMAKER=false  # Disable if not configured
python app.py

# Terminal 6: Alert Manager
cd alert-manager
python app.py

# Terminal 7: Cloud Forwarder
cd cloud-forwarder
export ENABLE_IOT_CORE=false  # Disable if not configured
export ENABLE_S3=false  # Disable if not configured
python app.py
```

## Data Flow

1. **ESP32 Simulators** publish sensor data to MQTT topics every second
2. **Data Collector** subscribes to all topics, aggregates data, forwards to Preprocessor and Cloud Forwarder
3. **Preprocessor** receives aggregated data, normalizes it, optionally writes to DynamoDB, forwards to ML Inference
4. **ML Inference** runs prediction (local/Lambda/SageMaker), forwards anomalies to Alert Manager
5. **Alert Manager** processes and displays alerts
6. **Cloud Forwarder** publishes to AWS IoT Core and stores in S3

## File Structure

```
services/
├── esp32-simulator-1/
│   ├── simulator.py
│   ├── requirements.txt
│   └── Dockerfile
├── esp32-simulator-2/
│   ├── simulator.py
│   ├── requirements.txt
│   └── Dockerfile
├── data-collector/
│   ├── app.py
│   ├── requirements.txt
│   └── Dockerfile
├── preprocessor/
│   ├── app.py
│   ├── requirements.txt
│   └── Dockerfile
├── ml-inference/
│   ├── app.py
│   ├── requirements.txt
│   └── Dockerfile
├── alert-manager/
│   ├── app.py
│   ├── requirements.txt
│   └── Dockerfile
├── cloud-forwarder/
│   ├── app.py
│   ├── requirements.txt
│   └── Dockerfile
├── build-all.sh
└── README.md
```

## Next Steps

1. **Configure AWS Resources:**
   - Create DynamoDB table
   - Create S3 bucket
   - Set up AWS IoT Core
   - (Optional) Deploy Lambda function or SageMaker endpoint

2. **Update TODO Markers:**
   - Fill in AWS region, table names, bucket names, endpoints
   - Configure AWS credentials (via env vars or IAM roles)

3. **Deploy to Kubernetes:**
   - Create Kubernetes manifests
   - Set environment variables in deployments
   - Deploy services

4. **Replace Placeholder ML Model:**
   - Update `ml-inference/app.py` with actual trained model
   - Or configure Lambda/SageMaker endpoints

5. **Add Monitoring:**
   - CloudWatch metrics
   - Prometheus/Grafana
   - Alerting

# ML Inference Service for Kubernetes

A real-time machine learning inference service that runs in Kubernetes to process sensor data and provide anomaly detection and predictive forecasting.

## Features

- **Real-time Anomaly Detection**: Detects anomalies in solar and load power data using ensemble ML models (IsolationForest, LocalOutlierFactor, EllipticEnvelope) with per-detector score normalization
- **Predictive Forecasting**: Predicts power consumption and generation 15 and 30 minutes ahead
- **MQTT Integration**: Subscribes to live sensor data topics and processes them immediately
- **HTTP API**: Accepts prediction requests via REST API
- **Comprehensive Logging**: All predictions are logged with detailed information for monitoring and debugging
- **Alert Management**: Publishes alerts for anomalies and power limit exceedances
- **Health Checks**: Kubernetes liveness, readiness, and startup probes for reliability

## Architecture

The service subscribes to MQTT topics (via mosquitto broker) to receive:
1. **Raw sensor data** from IoT devices (via data-collector)
2. **Preprocessed data** from the preprocessor service
3. **Explicit inference requests** via `fog/ml/inference/request` topic

Upon receiving data, the service:
1. Extracts and validates features
2. Runs anomaly detection models
3. Generates forecasts
4. Logs predictions with timestamps
5. Publishes alerts if thresholds are exceeded

## Configuration

All configuration is managed via Kubernetes ConfigMap (`ml-inference-config`):

```yaml
# MQTT Configuration
MQTT_BROKER_HOST: mosquitto        # MQTT broker hostname
MQTT_BROKER_PORT: "1883"          # MQTT broker port

# Model Configuration
MODEL_DIR: /app/models            # Path to trained models
SEQUENCE_WINDOW_SIZE: "30"        # Lookback window for sequences

# Anomaly thresholds
# - Set to numeric value to force a threshold override.
# - Set to "auto" (or omit) to use the calibrated threshold from
#   <signal>_anomaly_meta.pkl created during training.
SOLAR_ANOMALY_THRESHOLD: "auto"
LOAD_ANOMALY_THRESHOLD: "auto"
PREDICTED_POWER_LIMIT: "2600"     # Watts

# Operational Parameters
FORECAST_HORIZON: "15,30"         # Minutes ahead to forecast
ALERT_MANAGER_URL: "http://alert-manager:5003/alert"
```

## API Endpoints

### Health Check
```bash
GET /health
```
Returns service health status and loaded models.

**Response:**
```json
{
  "status": "healthy",
  "service": "ml-inference",
  "models_loaded": 12,
  "timestamp": "2024-04-07T10:30:45.123456"
}
```

### Make Prediction
```bash
POST /predict
Content-Type: application/json

{
  "timestamp": "2024-04-07T10:30:00Z",
  "sensors": {
    "pv_power": 2350.5,
    "load_power": 1850.2,
    "solar_power": 2350.5
  },
  "processed": {
    "temperature": 28.5,
    "humidity": 65.0
  }
}
```

**Response:**
```json
{
  "status": "processed",
  "timestamp": "2024-04-07T10:30:45.123456"
}
```

### Model Information
```bash
GET /models
```
Returns information about loaded models and current configuration.

**Response:**
```json
{
  "models_loaded": [
    "solar_anomaly_iso",
    "load_anomaly_iso",
    "solar_forecast_h15",
    "solar_forecast_h30"
  ],
  "scalers_loaded": ["solar", "load"],
  "anomaly_scalers_loaded": ["solar", "load"],
  "anomaly_metadata_loaded": ["solar", "load"],
  "configuration": {
    "solar_anomaly_threshold": -0.94,
    "load_anomaly_threshold": -1.02,
    "predicted_power_limit": 2600
  }
}
```

## Log Output

The service logs all predictions in a readable format:

```
[2024-04-07 10:30:45] - ml_inference - INFO - ================================================================================
[2024-04-07 10:30:45] - ml_inference - INFO - PREDICTION RESULTS - 2024-04-07T10:30:45.123456
[2024-04-07 10:30:45] - ml_inference - INFO - ================================================================================
[2024-04-07 10:30:45] - ml_inference - INFO - ANOMALY DETECTION:
[2024-04-07 10:30:45] - ml_inference - INFO -   SOLAR:
[2024-04-07 10:30:45] - ml_inference - INFO -     Score: 0.1234
[2024-04-07 10:30:45] - ml_inference - INFO -     Threshold: 0.6200
[2024-04-07 10:30:45] - ml_inference - INFO -     Is Anomaly: False
[2024-04-07 10:30:45] - ml_inference - INFO -   LOAD:
[2024-04-07 10:30:45] - ml_inference - INFO -     Score: -0.0567
[2024-04-07 10:30:45] - ml_inference - INFO -     Threshold: 0.6500
[2024-04-07 10:30:45] - ml_inference - INFO -     Is Anomaly: False
[2024-04-07 10:30:45] - ml_inference - INFO - FORECASTING PREDICTIONS:
[2024-04-07 10:30:45] - ml_inference - INFO -   SOLAR_H15:
[2024-04-07 10:30:45] - ml_inference - INFO -     horizon_minutes: 15
[2024-04-07 10:30:45] - ml_inference - INFO -     predicted_power: 2232.975
[2024-04-07 10:30:45] - ml_inference - INFO -     input_power: 2350.5
[2024-04-07 10:30:45] - ml_inference - INFO -   LOAD_H15:
[2024-04-07 10:30:45] - ml_inference - INFO -     horizon_minutes: 15
[2024-04-07 10:30:45] - ml_inference - INFO -     predicted_power: 1943.71
[2024-04-07 10:30:45] - ml_inference - INFO -     input_power: 1850.2
[2024-04-07 10:30:45] - ml_inference - INFO -     exceeds_limit: False
[2024-04-07 10:30:45] - ml_inference - INFO - ================================================================================
```

## Deployment

### 1. Build the Docker Image

From the `services/ml-inference` directory:

```bash
docker build -t fog-ml-inference:latest .
```

### 2. Load Models (Optional)

Before deploying, copy your trained models to the appropriate directory:

```
models/
├── anomaly/
│   ├── solar_iso.pkl
│   ├── solar_lof.pkl
│   ├── solar_ee.pkl
│   ├── load_iso.pkl
│   ├── load_lof.pkl
│   └── load_ee.pkl
└── forecasters/
    ├── solar_h15.pkl
    ├── solar_h30.pkl
    ├── solar_scaler.pkl
    ├── load_h15.pkl
    ├── load_h30.pkl
    └── load_scaler.pkl
```

If models aren't available, the service will use mock models for demonstration.

### 3. Deploy to Kubernetes

```bash
# Deploy the ConfigMap and Deployment
kubectl apply -f kubernetes/k3s-minimal/01-ml-inference-configmap.yaml
kubectl apply -f kubernetes/k3s-minimal/08-ml-inference.yaml

# Verify deployment
kubectl get deployment -n fog-system ml-inference
kubectl get pods -n fog-system | grep ml-inference
```

### 4. Check Logs

```bash
# Stream logs from the ML inference pod
kubectl logs -f -n fog-system deployment/ml-inference

# View logs with specific grep filter
kubectl logs -n fog-system deployment/ml-inference | grep "ANOMALY DETECTION\|FORECASTING"
```

## Testing

### Test via HTTP API

```bash
# Port forward to local machine
kubectl port-forward -n fog-system svc/ml-inference 5002:5002

# Send test prediction request
curl -X POST http://localhost:5002/predict \
  -H "Content-Type: application/json" \
  -d '{
    "timestamp": "2024-04-07T10:30:00Z",
    "sensors": {
      "pv_power": 2350.5,
      "load_power": 1850.2
    },
    "processed": {
      "temperature": 28.5
    }
  }'

# Check health
curl http://localhost:5002/health

# Get model info
curl http://localhost:5002/models
```

### Test via MQTT

```bash
# Install mqtt client
apt-get install mosquitto-clients

# Subscribe to inference request topic
mosquitto_sub -h localhost -t fog/ml/inference/request

# From another terminal, publish data
mosquitto_pub -h localhost -t fog/ml/inference/request -m '{
  "pv_power": 2350.5,
  "load_power": 1850.2
}'
```

## Monitoring

### Pod Status
```bash
# Check pod status
kubectl describe pod -n fog-system <pod-name>

# Check pod readiness
kubectl get pods -n fog-system ml-inference -o wide --watch
```

### Resource Usage
```bash
# Check resource usage
kubectl top pod -n fog-system ml-inference
```

### Metrics

The service exposes Prometheus metrics at `/metrics` endpoint (if configured):

```bash
curl http://localhost:5002/metrics
```

## Troubleshooting

### Pod not starting
```bash
# Check logs
kubectl logs -n fog-system deployment/ml-inference --tail=50

# Check pod events
kubectl describe pod -n fog-system <pod-name>
```

### MQTT connection issues
- Ensure mosquitto is running: `kubectl get pods -n fog-system | grep mosquitto`
- Check MQTT broker logs: `kubectl logs -n fog-system deployment/mosquitto`

### No predictions in logs
- Verify preprocessor is sending data to the inference endpoint
- Check if MQTT topics are being published to:
  - `kubectl exec -it -n fog-system service/mosquitto -- sh`
  - Inside broker: `mosquitto_sub -t 'fog/#'`

### High memory usage
- Increase memory limits in deployment spec
- Reduce model complexity or use smaller models
- Check for memory leaks in logs

## API Integration Examples

### Python (requests)
```python
import requests
import json

url = "http://localhost:5002/predict"
data = {
    "timestamp": "2024-04-07T10:30:00Z",
    "sensors": {"pv_power": 2350.5, "load_power": 1850.2},
    "processed": {"temperature": 28.5}
}

response = requests.post(url, json=data)
print(response.status_code, response.json())
```

### Bash (curl)
```bash
curl -X POST http://localhost:5002/predict \
  -H "Content-Type: application/json" \
  -d @- << EOF
{
  "pv_power": 2350.5,
  "load_power": 1850.2
}
EOF
```

### Node.js (axios)
```javascript
const axios = require('axios');

const data = {
  timestamp: new Date().toISOString(),
  sensors: { pv_power: 2350.5, load_power: 1850.2 },
  processed: { temperature: 28.5 }
};

axios.post('http://localhost:5002/predict', data)
  .then(res => console.log(res.status, res.data))
  .catch(err => console.error(err.message));
```

## Model Training

To train new models, see the training scripts in `ml/`:
- `train_models.py` - Trains forecasting models
- `train_anomaly.py` - Trains anomaly detection models
- `train_residential3.py` - Complete residential training pipeline

## References

- [Main README](../../README.md)
- [Architecture Documentation](../../reference/ARCHITECTURE_DIAGRAM.txt)
- [ML Models Documentation](../../ml/README.md)
- [Kubernetes Deployment](../README.md)

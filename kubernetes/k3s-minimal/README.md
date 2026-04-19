# FOG System - k3s Minimal Deployment Guide

## Overview

This k3s setup runs **8 pods**:
- **mosquitto** - MQTT broker for sensor data ingestion
- **data-collector** - Aggregates sensor data from MQTT
- **preprocessor** - Normalizes and cleans data
- **cloud-forwarder** - Forwards data to AWS/local storage
- **ml-inference** - Runs local fog analytics and forecasting
- **alert-manager** - Processes anomalies and can publish SNS notifications
- **esp32-simulator-1** - Publishes temperature, humidity, pressure, gas data
- **esp32-simulator-2** - Publishes current, voltage, power, energy data

Cloud credentials are optional for local validation. AWS-backed destinations remain disabled until credentials and endpoints are provided.

## Prerequisites

- k3s cluster running and accessible via kubectl
- Docker installed locally for building images
- kubectl command-line tool configured to access your k3s cluster

## Quick Start

### 1. Build Docker Images

Navigate to the k3s-minimal directory and build images:

```bash
cd kubernetes/k3s-minimal
chmod +x build-images.sh
./build-images.sh
```

Or build manually:

```bash
# Build data-collector
docker build -f services/data-collector/Dockerfile -t fog-data-collector:latest services/data-collector

# Build preprocessor
docker build -f services/preprocessor/Dockerfile -t fog-preprocessor:latest services/preprocessor

# Build cloud-forwarder
docker build -f services/cloud-forwarder/Dockerfile -t fog-cloud-forwarder:latest services/cloud-forwarder

# Build ESP32 simulators
docker build -f services/esp32-simulator-1/Dockerfile -t fog-esp32-simulator-1:latest services/esp32-simulator-1
docker build -f services/esp32-simulator-2/Dockerfile -t fog-esp32-simulator-2:latest services/esp32-simulator-2
```

### 2. Deploy to k3s

```bash
chmod +x deploy-k3s.sh
./deploy-k3s.sh
```

This will:
- Create `fog-system` namespace
- Deploy ConfigMaps
- Deploy broker, processing, analytics, alerting, and simulator pods
- Create Services for inter-pod communication
- Wait for all pods to be ready

### 3. Verify Deployment

```bash
chmod +x status.sh
./status.sh
```

Expected output:
```
=== Pods ===
NAME                             READY   STATUS    RESTARTS   AGE
mosquitto-xxxxxx-xxxxx           1/1     Running   0          2m
data-collector-xxxxxx-xxxxx      1/1     Running   0          2m
preprocessor-xxxxxx-xxxxx        1/1     Running   0          2m
cloud-forwarder-xxxxxx-xxxxx     1/1     Running   0          2m
ml-inference-xxxxxx-xxxxx        1/1     Running   0          2m
alert-manager-xxxxxx-xxxxx       1/1     Running   0          2m
esp32-simulator-1-xxxxxx-xxxxx   1/1     Running   0          2m
esp32-simulator-2-xxxxxx-xxxxx   1/1     Running   0          2m

=== Services ===
NAME             TYPE        CLUSTER-IP     EXTERNAL-IP   PORT(S)
mosquitto        ClusterIP   10.43.x.x      <none>        1883/TCP
data-collector   ClusterIP   10.43.x.x      <none>        5000/TCP
preprocessor     ClusterIP   10.43.x.x      <none>        5001/TCP
cloud-forwarder  ClusterIP   10.43.x.x      <none>        5004/TCP
ml-inference     ClusterIP   10.43.x.x      <none>        5002/TCP
alert-manager    ClusterIP   10.43.x.x      <none>        5003/TCP
```

## Useful Commands

### View Logs

```bash
# Mosquitto logs
kubectl logs -f deployment/mosquitto -n fog-system

# Data Collector logs
kubectl logs -f deployment/data-collector -n fog-system

# Preprocessor logs
kubectl logs -f deployment/preprocessor -n fog-system

# Cloud Forwarder logs
kubectl logs -f deployment/cloud-forwarder -n fog-system

# ML Inference logs
kubectl logs -f deployment/ml-inference -n fog-system

# Alert Manager logs
kubectl logs -f deployment/alert-manager -n fog-system

# ESP32 Simulator 1 logs
kubectl logs -f deployment/esp32-simulator-1 -n fog-system

# ESP32 Simulator 2 logs
kubectl logs -f deployment/esp32-simulator-2 -n fog-system
```

### Port Forward (Access from Local Machine)

```bash
# MQTT Broker
kubectl port-forward svc/mosquitto 1883:1883 -n fog-system

# Data Collector
kubectl port-forward svc/data-collector 5000:5000 -n fog-system

# Preprocessor
kubectl port-forward svc/preprocessor 5001:5001 -n fog-system

# Cloud Forwarder
kubectl port-forward svc/cloud-forwarder 5004:5004 -n fog-system

# ML Inference
kubectl port-forward svc/ml-inference 5002:5002 -n fog-system

# Alert Manager
kubectl port-forward svc/alert-manager 5003:5003 -n fog-system
```

### Get Pod Details

```bash
# All pods
kubectl get pods -n fog-system -o wide

# Single pod details
kubectl describe pod/mosquitto-xxxxx -n fog-system

# Pod events
kubectl get events -n fog-system --sort-by='.lastTimestamp'
```

### Execute Commands in Pod

```bash
# Get shell access to a pod
kubectl exec -it deployment/data-collector -n fog-system -- /bin/bash
```

## Cleanup

To delete all FOG services:

```bash
chmod +x delete-k3s.sh
./delete-k3s.sh
```

Or manually:

```bash
kubectl delete namespace fog-system
```

## Resource Usage

Pod resource requests (minimum):
- **mosquitto**: 64Mi RAM, 50m CPU
- **data-collector**: 128Mi RAM, 100m CPU
- **preprocessor**: 128Mi RAM, 100m CPU
- **cloud-forwarder**: 128Mi RAM, 100m CPU
- **ml-inference**: 256Mi RAM, 200m CPU
- **alert-manager**: 128Mi RAM, 100m CPU
- **esp32-simulator-1**: 64Mi RAM, 50m CPU
- **esp32-simulator-2**: 64Mi RAM, 50m CPU

**Total minimum**: ~960Mi RAM, 750m CPU

Pod resource limits (maximum):
- **mosquitto**: 128Mi RAM, 100m CPU
- **data-collector**: 256Mi RAM, 200m CPU
- **preprocessor**: 256Mi RAM, 200m CPU
- **cloud-forwarder**: 256Mi RAM, 200m CPU
- **ml-inference**: 512Mi RAM, 500m CPU
- **alert-manager**: 256Mi RAM, 200m CPU
- **esp32-simulator-1**: 128Mi RAM, 100m CPU
- **esp32-simulator-2**: 128Mi RAM, 100m CPU

**Total maximum**: ~1920Mi RAM, 1600m CPU

## Architecture

```
┌──────────────────────────────────────────────────────────┐
│          k3s Cluster (fog-system)                        │
├──────────────────────────────────────────────────────────┤
│                                                          │
│  ┌────────────────────────────────────────────────────┐ │
│  │      MQTT Broker (mosquitto)                       │ │
│  │      Port: 1883                                    │ │
│  └────────────────────────────────────────────────────┘ │
│     ▲                              ▲                    │
│     │ (publish)              (subscribe)               │
│     │                              │                    │
│  ┌─────────────┐          ┌─────────────────────────┐ │
│  │ ESP32-Sim-1 │          │  Data Collector (5000)  │ │
│  │ Climate     │          │ - Aggregates MQTT data  │ │
│  │ sensors     │          └─────────────────────────┘ │
│  └─────────────┘                    │                  │
│                                      ▼ (HTTP POST)     │
│  ┌─────────────┐          ┌─────────────────────────┐ │
│  │ ESP32-Sim-2 │          │  Preprocessor (5001)    │ │
│  │ Power       │          │ - Cleans & normalizes   │ │
│  │ sensors     │          └─────────────────────────┘ │
│  └─────────────┘                    │                  │
│                                      ▼ (HTTP POST)     │
│                          ┌─────────────────────────┐ │
│                          │ Cloud Forwarder (5004)  │ │
│                          │ - AWS S3/IoT Core       │ │
│                          └─────────────────────────┘ │
│                                                          │
└──────────────────────────────────────────────────────────┘

Data flow:
ESP32-Sim-1 → MQTT → mosquitto
ESP32-Sim-2 → MQTT → mosquitto
mosquitto → Data Collector → Preprocessor → Cloud Forwarder
```

## Environment Configuration

### mosquitto ConfigMap
- Default: Anonymous access enabled
- Port: 1883 (MQTT)
- Config: `/mosquitto/config/mosquitto.conf`

### data-collector ConfigMap
- `MQTT_BROKER_HOST`: mosquitto
- `MQTT_BROKER_PORT`: 1883
- `PREPROCESSOR_URL`: http://preprocessor:5001/process

### preprocessor ConfigMap
- `AWS_REGION`: us-east-1 (not used in minimal setup)
- `ENABLE_DYNAMODB`: false

### cloud-forwarder ConfigMap
- `AWS_REGION`: us-east-1
- `ENABLE_S3`: false
- `ENABLE_IOT_CORE`: false
- `ENABLE_LOCAL_LOG`: true
- `OUTPUT_DIR`: /tmp/fog_data/cloud-forwarder

### esp32-simulator-1 ConfigMap
- `MQTT_BROKER_HOST`: mosquitto
- `MQTT_BROKER_PORT`: 1883
- `MQTT_TOPIC_TEMPERATURE`: sensors/esp32-1/temperature
- `MQTT_TOPIC_HUMIDITY`: sensors/esp32-1/humidity
- `MQTT_TOPIC_PRESSURE`: sensors/esp32-1/pressure
- `MQTT_TOPIC_GAS`: sensors/esp32-1/gas
- `PUBLISH_INTERVAL`: 2 seconds

### esp32-simulator-2 ConfigMap
- `MQTT_BROKER_HOST`: mosquitto
- `MQTT_BROKER_PORT`: 1883
- `MQTT_TOPIC_CURRENT`: sensors/esp32-2/current
- `MQTT_TOPIC_VOLTAGE`: sensors/esp32-2/voltage
- `MQTT_TOPIC_POWER`: sensors/esp32-2/power
- `MQTT_TOPIC_ENERGY`: sensors/esp32-2/energy
- `PUBLISH_INTERVAL`: 2 seconds

## Future Enhancements

To add optional services later:

```bash
# Add Alert Manager
kubectl apply -f ../manifests/01-alert-manager-configmap.yaml
kubectl apply -f ../manifests/05-alert-manager-deployment.yaml
kubectl apply -f ../manifests/05-alert-manager-service.yaml

# Add ML Inference (when ready)
kubectl apply -f ../manifests/01-ml-inference-configmap.yaml
kubectl apply -f ../manifests/04-ml-inference-deployment.yaml
kubectl apply -f ../manifests/04-ml-inference-service.yaml
```

## Troubleshooting

### Pod stuck in CrashLoopBackOff

```bash
kubectl logs pod/POD_NAME -n fog-system --previous
```

### Service discovery issues

```bash
# Test connectivity from a pod
kubectl run -it --rm debug --image=alpine --restart=Never -- sh
# Inside pod:
ping mosquitto
wget -O- http://data-collector:5000/health
```

### Resource constraints

```bash
# Check node resources
kubectl top nodes

# Check pod resources
kubectl top pod -n fog-system
```

## Contact & Support

For issues with specific services, check logs:
```bash
kubectl logs -f deployment/SERVICE_NAME -n fog-system
```

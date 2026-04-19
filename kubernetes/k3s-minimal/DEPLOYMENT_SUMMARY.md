# FOG System - k3s Deployment Summary

## Configuration

**6 Pods Running:**
1. ✅ mosquitto - MQTT broker (eclipse-mosquitto:2.0)
2. ✅ data-collector - Sensor data aggregation (fog-data-collector:latest)
3. ✅ preprocessor - Data normalization (fog-preprocessor:latest)
4. ✅ cloud-forwarder - AWS/storage integration (fog-cloud-forwarder:latest)
5. ✅ esp32-simulator-1 - Climate sensors publisher
6. ✅ esp32-simulator-2 - Power sensors publisher

**Excluded Services:**
- ❌ alert-manager (not fully developed)
- ❌ ml-inference (not fully developed)

## File Structure

```
kubernetes/k3s-minimal/
├── 00-namespace.yaml                          # fog-system namespace
├── 01-cloud-forwarder-configmap.yaml
├── 01-data-collector-configmap.yaml
├── 01-esp32-simulator-1-configmap.yaml
├── 01-esp32-simulator-2-configmap.yaml
├── 01-mosquitto-configmap.yaml
├── 01-preprocessor-configmap.yaml
├── 02-mosquitto.yaml                          # MQTT broker deployment + service
├── 03-data-collector.yaml                     # Data aggregation deployment + service
├── 04-preprocessor.yaml                       # Data preprocessing deployment + service
├── 05-cloud-forwarder.yaml                    # Cloud forwarding deployment + service
├── 06-esp32-simulator-1.yaml                  # Climate sensors simulator
├── 07-esp32-simulator-2.yaml                  # Power sensors simulator
├── kustomization.yaml                         # All resources combined
├── build-images.sh                            # Build all Docker images
├── deploy-k3s.sh                              # Deploy to k3s cluster
├── delete-k3s.sh                              # Remove all deployments
├── status.sh                                  # Check deployment status
└── README.md                                  # Detailed documentation
```

## Quick Start

```bash
cd kubernetes/k3s-minimal

# 1. Build images
chmod +x build-images.sh
./build-images.sh

# 2. Deploy to k3s
chmod +x deploy-k3s.sh
./deploy-k3s.sh

# 3. Check status
chmod +x status.sh
./status.sh
```

## Services & Ports

| Service | Port | Type |
|---------|------|------|
| mosquitto | 1883 | MQTT |
| data-collector | 5000 | HTTP |
| preprocessor | 5001 | HTTP |
| cloud-forwarder | 5004 | HTTP |

## Data Flow

```
esp32-simulator-1 (climate) ──┐
                              ├──> mosquitto ──> data-collector ──> preprocessor ──> cloud-forwarder
esp32-simulator-2 (power) ────┘
```

## Resource Requirements

**Minimum (request):** ~576Mi RAM, 450m CPU
**Maximum (limit):** ~1152Mi RAM, 900m CPU

## Key Commands

```bash
# View all pods
kubectl get pods -n fog-system -o wide

# View logs
kubectl logs -f deployment/mosquitto -n fog-system

# Port forward
kubectl port-forward svc/mosquitto 1883:1883 -n fog-system

# Delete deployment
kubectl delete namespace fog-system
```

## Notes

- All services communicate via internal Kubernetes DNS
- ConfigMaps contain environment variables for each service
- ESP32 simulators publish sensor data every 2 seconds
- Cloud forwarder logs to `/tmp/fog_data/cloud-forwarder/cloud_data.jsonl` inside the pod
- Ready for production deployment with modifications for AWS credentials if needed

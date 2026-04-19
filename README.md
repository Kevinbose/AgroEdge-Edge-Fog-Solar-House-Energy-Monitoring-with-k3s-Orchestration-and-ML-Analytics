
# AgroEdge: Edge-Fog Solar House Energy Monitoring with k3s Orchestration and ML Analytics

## Project Overview

AgroEdge is a hybrid edge-fog-cloud platform for solar-aware household energy monitoring, anomaly detection, forecasting, and alerting. The system leverages:
- **2 ESP32 microcontrollers** (edge) for real-time solar and load sensing
- **1 Raspberry Pi 5** (fog node) running k3s for containerized microservices
- **AWS (Amazon S3, DynamoDB, SNS)** for cloud storage, analytics, and alerting

This project demonstrates a fully integrated, production-grade pipeline from edge data acquisition to fog analytics and cloud dashboarding, with a focus on low-latency local processing, robust anomaly detection, and scalable cloud integration.

---

## Table of Contents
1. [System Architecture](#system-architecture)
2. [Hardware and Components](#hardware-and-components)
3. [Fog Layer Analytics Engine](#fog-layer-analytics-engine)
4. [Fog Infrastructure (k3s)](#fog-infrastructure-k3s)
5. [Cloud Integration (AWS)](#cloud-integration-aws)
6. [Implementation Phases](#implementation-phases)
7. [Limitations and Future Work](#limitations-and-future-work)
8. [Conclusion](#conclusion)
9. [Directory Structure](#directory-structure)
10. [How to Deploy](#how-to-deploy)

---

## 1. System Architecture

The system is structured into three logical layers:

**Edge Layer:**
- 2 ESP32s (solar and load monitoring)
- Sensing voltage, current, power, and energy
- Publishes structured MQTT messages

**Fog Layer (Raspberry Pi 5, k3s):**
- Mosquitto MQTT broker
- Data Collector (aggregates, synchronizes)
- Preprocessor (validates, normalizes, feature engineering)
- ML Inference (meta-stacking anomaly detection, forecasting)
- Cloud Forwarder (routes to AWS S3/DynamoDB/SNS)

**Cloud Layer (AWS):**
- S3: Raw/preprocessed telemetry archival
- DynamoDB: ML inference results, dashboard backend
- SNS: Alert notifications

**Data Flow:**
```
ESP32s (Edge) → Mosquitto (Fog) → Data Collector → Preprocessor → ML Inference → Cloud Forwarder → S3 / DynamoDB / SNS (Cloud)
```

---

## 2. Hardware and Components

- **ESP32 Edge Nodes:**
    - Solar node: voltage divider, current sensor, ADC
    - Load node: current sensor, voltage sensing
    - Publishes MQTT telemetry (voltage, current, power, energy)
- **Raspberry Pi 5 (Fog):**
    - Runs k3s (lightweight Kubernetes)
    - Hosts all fog microservices as containers
- **Sensors:**
    - Hall-effect current sensors, voltage dividers
    - Accurate measurement of solar generation and household demand

---

## 3. Fog Layer Analytics Engine

### Data Acquisition & Aggregation
- MQTT messages from ESP32s are buffered and aggregated by Data Collector
- Ensures complete, synchronized records for each observation window

### Preprocessing & Feature Engineering
- Validates, normalizes, and structures data
- Handles missing values, computes derived metrics (net power, deltas)

### Anomaly Detection (Meta-Stacking)
- Isolation Forest (solar), Local Outlier Factor (load), Elliptic Envelope (multivariate)
- Meta-stacking consensus layer fuses outputs for robust anomaly detection

### Forecasting
- Gradient Boosting (HistGradientBoosting, LightGBM, custom HBG)
- Simple average of model outputs for t+15, t+30 min forecasts
- Outlier removal and imputation for clean time-series

### Unified Risk Indicator
- Combines anomaly flags, consensus, and forecast risk into a single metric
- Enables threshold-based alerting and dashboard visualization

---

## 4. Fog Infrastructure (k3s)

- k3s orchestrates all fog services on Raspberry Pi 5
- Declarative Kubernetes manifests for pods, services, configmaps
- Dedicated `fog-system` namespace for logical isolation
- Resource limits for CPU/memory control
- Stable service discovery (logical names, not IPs)

---

## 5. Cloud Integration (AWS)

### Amazon S3
- Archives raw and preprocessed telemetry as timestamped JSON
- Partitioned by device, date, and time for efficient queries
- Lifecycle policies for cost-effective retention

### Amazon DynamoDB
- Stores ML inference outputs (anomaly scores, forecasts, risk indicators)
- Two tables: AnomalyEvents and ForecastRecords
- TTL for automatic record expiry, periodic export to S3

### Amazon SNS
- Publishes alert notifications for:
    - Solar/load/consensus anomalies
    - Forecasted demand-supply gaps
    - High risk indicator

---

## 6. Implementation Phases

**Phase 1:**
- Deploy Mosquitto, Data Collector, Preprocessor, Cloud Forwarder on k3s
- Test with simulated MQTT publishers

**Phase 2:**
- Integrate real ESP32 edge nodes (solar/load)
- Refine Data Collector and Preprocessor for real telemetry

**Phase 3:**
- Integrate full ML pipeline (ISO, LOF, EE, meta-stacking, forecasting)
- Dual-destination cloud routing (S3, DynamoDB)
- Dashboard connectors and SNS alerting

---

## 7. Limitations and Future Work

- Expand sensor diversity and calibration
- Adaptive thresholding and meta-learner optimization
- Incorporate weather/exogenous features in forecasting
- Enrich fog-layer feature pipeline (contextual/environmental data)
- Advanced dashboard visualizations and multi-node fog clusters

---

## 8. Conclusion

AgroEdge demonstrates a robust, modular edge-fog-cloud architecture for renewable energy monitoring. The system is validated with real hardware (2 ESP32s, 1 Raspberry Pi 5), k3s-based fog orchestration, and AWS cloud integration. The analytics engine combines meta-stacking anomaly detection and ensemble forecasting for actionable insights and real-time alerting. The platform is extensible for research, education, and smart home/AgroTech deployments.

---

## 9. Directory Structure

```
ESP32_SETUP/         # Hardware code, guides, extraction scripts
ml-inference/        # ML inference service (stateless models)
services/            # All microservices (Dockerized)
analytics/           # Athena/QuickSight SQL, dashboard blueprints
kubernetes/          # K8s manifests (k3s-minimal)
reference/           # Bayesian LSTM research, edge-fog-cloud docs
ml/                  # Simple models, training data
```

---

## 10. How to Deploy

1. Clone this repository and enter the project directory.
2. Set up your ESP32 edge nodes (see ESP32_SETUP/ for code and guides).
3. Prepare your Raspberry Pi 5 with k3s and deploy the manifests in kubernetes/k3s-minimal/.
4. Configure AWS credentials for S3, DynamoDB, and SNS.
5. Start all services using Docker/Kubernetes as described in the service READMEs.
6. Monitor dashboards and alerts via DynamoDB and SNS.

---

**This is a hardware project using 2 ESP32s for edge sensing, 1 Raspberry Pi 5 for fog analytics (k3s), and AWS for cloud storage, dashboarding, and alerting.**

For more details, see the markdown files in each directory and the original project report.

# ML Inference - Simple Models v2.0 (NEW)

**Pure Python, Stateless, Threshold-Based Models**  
(**NO pickle files, NO machine learning libraries, NO complex models**)

## 🎯 Overview

Replaces old pickle-based models with simple, interpretable, stateless ML models.

### Fixed Thresholds (April 14, 2026)

| Signal | Min | Max | Anomaly Condition |
|--------|-----|-----|---------------------|
| **Load** | 50W | 3000W | `< 50W` OR `> 3000W` |
| **Solar** | 5W | 115W | `< 5W` OR `>= 115W` |

**NOTE:** Solar max uses `>=` operator (not `>`), was corrected from 110W → 115W

## 📊 Models

### 1. **AnomalyDetector**
- **Type**: Simple threshold comparison
- **Logic**: OK if value is within [min, max], ANOMALY if outside
- **Output**: `{'is_anomaly': bool, 'score': 1.0 or 0.0, ...}`
- **Cost**: O(1) - instant

### 2. **PowerPredictor**
- **Type**: Moving Average + Linear Regression
- **Window**: 10 most recent values
- **Outputs**: 
  - `predict_h15()` - next 15 minutes forecast
  - `predict_h30()` - next 30 minutes forecast
- **Cost**: O(n) where n=10

### 3. **RenewableEfficiency**
- **Metrics**:
  - `renewable_utilization`: % of load met by solar
  - `grid_dependency`: % of load from grid
  - `net_power`: solar - load (W)
- **Cost**: O(1)

## 🔄 Migration from Old Models

| Aspect | Old (Pickle) | New (Simple) |
|--------|-----------|--------|
| **Format** | Binary pickle files (18 models) | Pure Python (3 classes) |
| **Size** | 3.46 GB Docker image | 146 MB Docker image |
| **Training** | Complex (ISO, LOF, EE ensembles) | None - thresholds |
| **Interpretability** | Black box | Fully transparent |
| **Reproducibility** | ❌ Pickle version issues | ✅ Pure code |
| **Deployment** | Requires model files | Just copy .py file |

## 🚀 Usage

### Standalone Test
```python
from simple_models import anomaly_detector, load_predictor

# Anomaly detection
result = anomaly_detector.detect_load_anomaly(890.2)  # NORMAL
result = anomaly_detector.detect_load_anomaly(5000)   # ANOMALY (>3000)

# Forecasting
load_predictor.add_value(800)
load_predictor.add_value(850)
load_predictor.add_value(900)
forecast = load_predictor.predict_h15()  # Next 15 min
```

### Flask API
```bash
# Health check
curl http://localhost:5002/health

# Model info
curl http://localhost:5002/models

# Predict (POST)
curl -X POST http://localhost:5002/predict \
  -H "Content-Type: application/json" \
  -d '{"pv_power": 98.5, "load_power": 950.2}'
```

### Docker Build
```bash
docker build -f ml-inference/Dockerfile -t fog-ml-inference:latest ml-inference
```

## 📝 Thresholds History

```
2026-04-13: Discovered 2,107 corrupted items in DynamoDB
            - Root cause: Old pickle model bugs + threshold errors
            - Solar threshold: 110W (wrong, was using > instead of >=)
            
2026-04-14: Fixed simple_models.py
            - Solar max: 110W → 115W
            - Operator: > → >= (includes boundary)
            - Verified with ESP32 firmware updates
            - Reloaded 100 clean items to DynamoDB
```

## ✅ Verification Checklist

- [x] simple_models.py contains no pickle imports
- [x] Load thresholds: 50-3000W
- [x] Solar thresholds: 5-115W with >= operator
- [x] PowerPredictor uses only numpy/scipy
- [x] RenewableEfficiency calculates correctly
- [x] Docker image < 500MB
- [x] No machine learning libraries required

## 🔗 Related Files

| File | Purpose |
|------|---------|
| `simple_models.py` | Core models (threshold, predict, efficiency) |
| `app.py` | Flask API server |
| `Dockerfile` | Container definition |
| `requirements.txt` | Python dependencies |
| `../ml/simple_models.py` | Shared symlink (used by Kubernetes) |
| `../services/ml-inference/` | Kubernetes Dockerfile copy |

## 🚨 IMPORTANT: Copy to /ml/ for Kubernetes

Kubernetes deployment expects model at: `ml/simple_models.py`

After updating here:
```bash
cp ml-inference/simple_models.py ml/simple_models.py
```

This ensures both the standalone and Kubernetes versions stay in sync.

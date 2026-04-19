#!/usr/bin/env python3
"""
Load synthetic sensor data into DynamoDB using new simple ML models.

This script:
1. Checks if DynamoDB table is empty
2. Generates synthetic 100 data points (80% normal, 20% anomaly)
3. Runs new simple ML models (Anomaly, Prediction, Efficiency)
4. Stores predictions in DynamoDB for dashboard
"""

import sys
sys.path.insert(0, 'ml')

import boto3
import json
import time
from datetime import datetime, timedelta
import numpy as np
from decimal import Decimal
import os
from pathlib import Path
import logging

# Import new simple models
from simple_models import (
    anomaly_detector, 
    load_predictor, 
    solar_predictor,
    efficiency_calculator
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Load AWS credentials
ENV_FILE = Path(__file__).parent / 'services' / 'cloud-forwarder' / '.env'

def load_env_file(env_path):
    """Load environment variables from .env file"""
    env_vars = {}
    if env_path.exists():
        with open(env_path, 'r') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#'):
                    if '=' in line:
                        key, value = line.split('=', 1)
                        env_vars[key.strip()] = value.strip()
    return env_vars

env_config = load_env_file(ENV_FILE)

AWS_ACCESS_KEY_ID = env_config.get('AWS_ACCESS_KEY_ID')
AWS_SECRET_ACCESS_KEY = env_config.get('AWS_SECRET_ACCESS_KEY')
AWS_REGION = env_config.get('AWS_REGION', 'ap-south-1')
DYNAMODB_TABLE = 'fog-ml-predictions'

logger.info(f"Using AWS Region: {AWS_REGION}")

# Initialize DynamoDB client
ddb_client = boto3.client(
    'dynamodb',
    region_name=AWS_REGION,
    aws_access_key_id=AWS_ACCESS_KEY_ID,
    aws_secret_access_key=AWS_SECRET_ACCESS_KEY
)


def check_table_empty():
    """Check if DynamoDB table is empty"""
    try:
        response = ddb_client.scan(
            TableName=DYNAMODB_TABLE,
            Limit=1
        )
        item_count = response.get('Count', 0)
        is_empty = item_count == 0
        logger.info(f"Table '{DYNAMODB_TABLE}' is {'EMPTY' if is_empty else 'NOT EMPTY'}")
        return is_empty
    except Exception as e:
        logger.error(f"Error checking table: {e}")
        return False


def generate_synthetic_data(num_points=100, anomaly_ratio=0.2):
    """
    Generate synthetic 100 data points with 80% normal and 20% anomaly.
    
    Returns: List of tuples (pv_power, load_power, is_anomaly_flag)
    """
    logger.info(f"Generating {num_points} synthetic data points ({int(100*(1-anomaly_ratio))}% normal, {int(100*anomaly_ratio)}% anomaly)")
    
    data = []
    num_anomaly = int(num_points * anomaly_ratio)
    num_normal = num_points - num_anomaly
    
    # Normal data: realistic sensor readings
    # PV power: 0-120W (residential solar panel)
    # Load power: 50-3000W (household appliances)
    for i in range(num_normal):
        # Generate realistic patterns (morning/afternoon/evening)
        hour_of_day = (i * 24 / num_normal) % 24
        
        # Solar varies with hour (0 at night, peak at noon)
        if 6 <= hour_of_day < 18:
            base_solar = 80 * np.sin((hour_of_day - 6) * np.pi / 12)
        else:
            base_solar = 0
        
        pv_power = max(0, base_solar + np.random.normal(0, 5))  # Add noise
        
        # Load varies but stays in normal range
        load_power = np.random.uniform(100, 2500)
        
        data.append((pv_power, load_power, False))
    
    # Anomaly data: values outside normal thresholds
    for i in range(num_anomaly):
        anomaly_type = np.random.choice(['very_low', 'very_high', 'both'])
        
        if anomaly_type == 'very_low':
            # Very low readings
            pv_power = np.random.uniform(0, 5)  # Very low solar
            load_power = np.random.uniform(10, 60)  # Very low load
        elif anomaly_type == 'very_high':
            # Very high readings
            pv_power = np.random.uniform(115, 150)  # Very high solar
            load_power = np.random.uniform(3100, 5000)  # Very high load
        else:
            # Mixed
            pv_power = np.random.choice([np.random.uniform(0, 5), np.random.uniform(115, 150)])
            load_power = np.random.choice([np.random.uniform(10, 60), np.random.uniform(3100, 5000)])
        
        data.append((pv_power, load_power, True))
    
    # Shuffle data
    np.random.shuffle(data)
    
    logger.info(f"Generated {len(data)} synthetic data points")
    return data


def write_prediction_to_dynamodb(prediction_item):
    """Write single prediction to DynamoDB"""
    try:
        ddb_client.put_item(
            TableName=DYNAMODB_TABLE,
            Item=prediction_item
        )
        return True
    except Exception as e:
        logger.error(f"Error writing to DynamoDB: {e}")
        return False


def load_synthetic_data_to_dynamodb():
    """Generate synthetic data, run through models, and store in DynamoDB"""
    try:
        # Check if table is empty
        if not check_table_empty():
            logger.warning("Table is not empty. Clearing old data...")
            # Scan and delete all items
            response = ddb_client.scan(TableName=DYNAMODB_TABLE)
            for item in response.get('Items', []):
                ddb_client.delete_item(
                    TableName=DYNAMODB_TABLE,
                    Key={
                        'source_id': item['source_id'],
                        'event_ts': item['event_ts']
                    }
                )
            logger.info("Cleared old data from table")
        
        # Generate synthetic data
        synthetic_data = generate_synthetic_data(num_points=100, anomaly_ratio=0.2)
        
        # Process each data point through models
        base_time = datetime.utcnow()
        total_written = 0
        
        # Reset predictors with initial values
        for _ in range(10):
            load_predictor.add_value(np.random.uniform(500, 2000))
            solar_predictor.add_value(np.random.uniform(20, 80))
        
        logger.info("Processing synthetic data through ML models...")
        
        for idx, (pv_power, load_power, is_anomaly_expected) in enumerate(synthetic_data):
            # Update predictors
            load_predictor.add_value(load_power)
            solar_predictor.add_value(pv_power)
            
            # Run anomaly detection
            load_anomaly = anomaly_detector.detect_load_anomaly(load_power)
            solar_anomaly = anomaly_detector.detect_solar_anomaly(pv_power)
            
            # Combine anomaly flags
            is_anomaly = load_anomaly['is_anomaly'] or solar_anomaly['is_anomaly']
            
            # Run predictions
            load_pred_h15 = load_predictor.predict_h15()
            load_pred_h30 = load_predictor.predict_h30()
            solar_pred_h15 = solar_predictor.predict_h15()
            solar_pred_h30 = solar_predictor.predict_h30()
            
            # Calculate efficiency
            efficiency = efficiency_calculator.calculate(pv_power, load_power)
            
            # Build DynamoDB item
            event_ts = (base_time + timedelta(minutes=idx)).isoformat() + 'Z'
            ttl_epoch = int(time.time()) + (90 * 24 * 3600)
            
            item = {
                'source_id': {'S': 'esp32-combined'},
                'event_ts': {'S': event_ts},
                'gsi_prediction_type': {'S': 'ml_prediction'},
                'gsi_anomaly_flag': {'S': 'true' if is_anomaly else 'false'},
                'ttl_epoch': {'N': str(ttl_epoch)},
                
                # Sensor readings
                'pv_power': {'N': str(round(pv_power, 2))},
                'load_power': {'N': str(round(load_power, 2))},
                
                # Anomaly detection
                'load_anomaly_score': {'N': str(load_anomaly['score'])},
                'load_is_anomaly': {'BOOL': load_anomaly['is_anomaly']},
                'solar_anomaly_score': {'N': str(solar_anomaly['score'])},
                'solar_is_anomaly': {'BOOL': solar_anomaly['is_anomaly']},
                
                # Predictions
                'load_h15_avg': {'N': str(round(load_pred_h15, 2))},
                'load_h30_avg': {'N': str(round(load_pred_h30, 2))},
                'solar_h15_avg': {'N': str(round(solar_pred_h15, 2))},
                'solar_h30_avg': {'N': str(round(solar_pred_h30, 2))},
                
                # Efficiency metrics
                'renewable_utilization': {'N': str(round(efficiency['renewable_utilization'], 2))},
                'grid_dependency': {'N': str(round(efficiency['grid_dependency'], 2))},
                'net_power': {'N': str(round(efficiency['net_power'], 2))},
                
                # Metadata
                'contributing_sensors': {'SS': ['esp32-1', 'esp32-2']},
                'raw_payload': {
                    'S': json.dumps({
                        'pv_power': round(pv_power, 2),
                        'load_power': round(load_power, 2),
                        'is_anomaly_expected': is_anomaly_expected,
                        'efficiency': efficiency,
                        'source': 'synthetic_data_loader',
                        'sensors': ['esp32-1', 'esp32-2']
                    })
                }
            }
            
            # Write to DynamoDB
            if write_prediction_to_dynamodb(item):
                total_written += 1
                if (idx + 1) % 10 == 0:
                    logger.info(f"Written {idx + 1}/{len(synthetic_data)} predictions")
            else:
                logger.warning(f"Failed to write item {idx + 1}")
        
        logger.info(f"✅ Successfully loaded {total_written} predictions into DynamoDB")
        return True
        
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        return False


if __name__ == '__main__':
    logger.info("=" * 60)
    logger.info("FOG ML Synthetic Data Loader")
    logger.info("=" * 60)
    
    success = load_synthetic_data_to_dynamodb()
    
    if success:
        logger.info("✅ Pipeline completed successfully!")
    else:
        logger.error("❌ Pipeline failed!")
    
    logger.info("=" * 60)

This script:
1. Loads trained ML models from /ml-inference/models
2. Reads processed_1min_residential3_training.csv
3. Runs actual model-based anomaly detection and forecasting
4. Stores predictions in DynamoDB in cloud-forwarder format
5. Deletes old predictions before loading fresh data
"""

import pandas as pd
import boto3
import json
import time
from datetime import datetime, timedelta
import numpy as np
from decimal import Decimal
import os
from pathlib import Path
import pickle
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Load AWS credentials from .env file
ENV_FILE = Path(__file__).parent / 'services' / 'cloud-forwarder' / '.env'

def load_env_file(env_path):
    """Load environment variables from .env file"""
    env_vars = {}
    if env_path.exists():
        with open(env_path, 'r') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#'):
                    if '=' in line:
                        key, value = line.split('=', 1)
                        env_vars[key.strip()] = value.strip()
    return env_vars

# Load credentials
env_config = load_env_file(ENV_FILE)

AWS_ACCESS_KEY_ID = env_config.get('AWS_ACCESS_KEY_ID')
AWS_SECRET_ACCESS_KEY = env_config.get('AWS_SECRET_ACCESS_KEY')
AWS_REGION = env_config.get('AWS_REGION', 'ap-south-1')
DYNAMODB_TABLE = 'fog-ml-predictions'
BATCH_SIZE = 25  # DynamoDB batch write limit
CSV_FILE = Path(__file__).parent / 'ml' / 'processed_1min_residential3_training.csv'
MODELS_DIR = Path(__file__).parent / 'ml' / 'r3'

logger.info(f"Using AWS Region: {AWS_REGION}")
logger.info(f"AWS Access Key: {AWS_ACCESS_KEY_ID[:10]}..." if AWS_ACCESS_KEY_ID else "AWS Access Key: NOT FOUND")

# Initialize DynamoDB with explicit credentials
dynamodb = boto3.resource(
    'dynamodb',
    region_name=AWS_REGION,
    aws_access_key_id=AWS_ACCESS_KEY_ID,
    aws_secret_access_key=AWS_SECRET_ACCESS_KEY
)
ddb_client = boto3.client(
    'dynamodb',
    region_name=AWS_REGION,
    aws_access_key_id=AWS_ACCESS_KEY_ID,
    aws_secret_access_key=AWS_SECRET_ACCESS_KEY
)


class MLModelInference:
    """Load and run ML models for anomaly detection and forecasting"""
    
    def __init__(self, models_dir):
        self.models = {}
        self.scalers = {}
        self.anomaly_scalers = {}
        self.anomaly_meta = {}
        self.pv_history = []
        self.load_history = []
        self.sequence_window_size = 30
        
        # Load models from pickle files
        self._load_models(models_dir)
        
        # Resolve anomaly thresholds
        self.solar_anomaly_threshold = self._resolve_anomaly_threshold('solar')
        self.load_anomaly_threshold = self._resolve_anomaly_threshold('load')
        
        logger.info(f"ML Models loaded from {models_dir}")
        logger.info(f"  Anomaly models: {len([k for k in self.models if 'anomaly' in k])}")
        logger.info(f"  Forecast models: {len([k for k in self.models if 'forecast' in k])}")
    
    def _load_models(self, models_dir):
        """Load trained ML models from disk"""
        try:
            model_path = Path(models_dir)
            
            if not model_path.exists():
                logger.warning(f"Model directory does not exist: {models_dir}")
                return
            
            # Load anomaly detection models (iso, lof, ee for ensemble)
            for signal_type in ['solar', 'load']:
                for model_type in ['iso', 'lof', 'ee']:
                    filename = f"{signal_type}_{model_type}.pkl"
                    filepath = model_path / 'anomaly' / filename
                    
                    if filepath.exists():
                        try:
                            with open(filepath, 'rb') as f:
                                self.models[f"{signal_type}_anomaly_{model_type}"] = pickle.load(f)
                            logger.info(f"  ✓ Loaded anomaly model: {filename}")
                        except Exception as e:
                            logger.warning(f"  ✗ Failed to load {filename}: {e}")
                
                # Load anomaly scalers and metadata
                scaler_file = model_path / 'anomaly' / f"{signal_type}_anomaly_scaler.pkl"
                if scaler_file.exists():
                    try:
                        with open(scaler_file, 'rb') as f:
                            self.anomaly_scalers[signal_type] = pickle.load(f)
                        logger.info(f"  ✓ Loaded anomaly scaler: {scaler_file.name}")
                    except Exception as e:
                        logger.warning(f"  ✗ Failed to load {scaler_file.name}: {e}")
                
                meta_file = model_path / 'anomaly' / f"{signal_type}_anomaly_meta.pkl"
                if meta_file.exists():
                    try:
                        with open(meta_file, 'rb') as f:
                            self.anomaly_meta[signal_type] = pickle.load(f)
                        logger.info(f"  ✓ Loaded anomaly metadata: {meta_file.name}")
                    except Exception as e:
                        logger.warning(f"  ✗ Failed to load {meta_file.name}: {e}")
            
            # Load forecasting models (gbr, lgbm, hgb only)
            FORECAST_MODELS = ['gbr', 'lgbm', 'hgb']
            for signal_type in ['load', 'solar']:
                for horizon in [15, 30]:
                    for model_algo in FORECAST_MODELS:
                        filename = f"{signal_type}_{model_algo}_h{horizon}.pkl"
                        filepath = model_path / 'forecasters' / filename
                        
                        if filepath.exists():
                            try:
                                with open(filepath, 'rb') as f:
                                    self.models[f"{signal_type}_forecast_h{horizon}_{model_algo}"] = pickle.load(f)
                                logger.info(f"  ✓ Loaded forecast model: {filename}")
                            except Exception as e:
                                logger.warning(f"  ✗ Failed to load {filename}: {e}")
            
            # Load scalers
            for signal_type in ['load', 'solar']:
                filename = f"{signal_type}_scaler.pkl"
                filepath = model_path / 'forecasters' / filename
                
                if filepath.exists():
                    try:
                        with open(filepath, 'rb') as f:
                            self.scalers[signal_type] = pickle.load(f)
                        logger.info(f"  ✓ Loaded forecast scaler: {filename}")
                    except Exception as e:
                        logger.warning(f"  ✗ Failed to load {filename}: {e}")
        
        except Exception as e:
            logger.error(f"Error loading models: {e}")
    
    def _resolve_anomaly_threshold(self, signal_type):
        """Resolve anomaly threshold from metadata"""
        meta = self.anomaly_meta.get(signal_type, {})
        if isinstance(meta, dict):
            threshold = meta.get('ensemble_threshold')
            if isinstance(threshold, (int, float)) and np.isfinite(float(threshold)):
                logger.info(f"Using calibrated {signal_type} anomaly threshold: {float(threshold):.4f}")
                return float(threshold)
        
        # Fallback
        fallback = -0.5
        logger.warning(f"No calibrated {signal_type} threshold; using fallback: {fallback}")
        return float(fallback)
    
    def _normalize_anomaly_score(self, signal_type, model_type, raw_score):
        """Normalize anomaly score using training-time stats"""
        meta = self.anomaly_meta.get(signal_type, {})
        if not isinstance(meta, dict):
            return float(raw_score)
        
        detector_stats = meta.get('detector_stats', {})
        if not isinstance(detector_stats, dict):
            return float(raw_score)
        
        stats = detector_stats.get(model_type, {})
        if not isinstance(stats, dict):
            return float(raw_score)
        
        median = stats.get('median')
        iqr = stats.get('iqr')
        if isinstance(median, (int, float)) and isinstance(iqr, (int, float)) and abs(float(iqr)) > 1e-9:
            return float((float(raw_score) - float(median)) / float(iqr))
        return float(raw_score)
    
    def _extract_features(self, row):
        """Extract numeric features from CSV row"""
        features = {}
        power_keys = ['pv_power', 'load_power', 'net_power', 'renewable_utilization', 'grid_dependency']
        for key in power_keys:
            if key in row and isinstance(row[key], (int, float)):
                features[key] = float(row[key])
        
        # Extract all numeric top-level values
        for key, value in row.items():
            if isinstance(value, (int, float, np.integer, np.floating)) and key not in features:
                try:
                    features[key] = float(value)
                except:
                    pass
        
        return features
    
    def _build_solar_forecast_vector(self, features):
        """Build feature vector for solar forecasting"""
        try:
            pv_power = features.get('pv_power', 0.0)
            hour = datetime.utcnow().hour
            is_day = 1.0 if 6 <= hour < 18 else 0.0
            
            # Simple feature vector
            vector = np.array([
                float(pv_power),
                float(features.get('net_power', 0.0)),
                float(features.get('renewable_utilization', 0.0)),
                float(is_day),
                float(len(self.pv_history) if self.pv_history else 0)
            ], dtype=float).reshape(1, -1)
            
            return vector
        except Exception as e:
            logger.warning(f"Error building solar forecast vector: {e}")
            return None
    
    def _build_load_forecast_vector(self, features):
        """Build feature vector for load forecasting"""
        try:
            load_power = features.get('load_power', 0.0)
            hour = datetime.utcnow().hour
            
            vector = np.array([
                float(load_power),
                float(features.get('net_power', 0.0)),
                float(features.get('grid_dependency', 0.0)),
                float(hour),
                float(len(self.load_history) if self.load_history else 0)
            ], dtype=float).reshape(1, -1)
            
            return vector
        except Exception as e:
            logger.warning(f"Error building load forecast vector: {e}")
            return None
    
    def _build_solar_anomaly_vector(self, features):
        """Build feature vector for solar anomaly detection"""
        try:
            pv_power = features.get('pv_power', 0.0)
            
            vector = np.array([
                float(pv_power),
                float(features.get('net_power', 0.0)),
                float(features.get('renewable_utilization', 0.0))
            ], dtype=float).reshape(1, -1)
            
            return vector
        except Exception as e:
            logger.warning(f"Error building solar anomaly vector: {e}")
            return None
    
    def _build_load_anomaly_vector(self, features):
        """Build feature vector for load anomaly detection"""
        try:
            load_power = features.get('load_power', 0.0)
            
            vector = np.array([
                float(load_power),
                float(features.get('net_power', 0.0)),
                float(features.get('grid_dependency', 0.0))
            ], dtype=float).reshape(1, -1)
            
            return vector
        except Exception as e:
            logger.warning(f"Error building load anomaly vector: {e}")
            return None
    
    def _ensemble_anomaly_score(self, feature_values, signal_type, threshold):
        """Compute ensemble anomaly score from multiple detectors"""
        try:
            normalized_scores = {}
            X = np.array(feature_values, dtype=float).reshape(1, -1)
            
            # Scale if scaler available
            scaler = self.anomaly_scalers.get(signal_type)
            if scaler is not None:
                try:
                    X = scaler.transform(X)
                except Exception as e:
                    logger.warning(f"Anomaly scaler transform failed for {signal_type}: {e}")
            
            # Try each detector type
            for model_type in ['iso', 'lof', 'ee']:
                model_key = f"{signal_type}_anomaly_{model_type}"
                if model_key in self.models:
                    try:
                        model = self.models[model_key]
                        raw_score = float(model.decision_function(X)[0])
                        norm_score = self._normalize_anomaly_score(signal_type, model_type, raw_score)
                        normalized_scores[model_type] = norm_score
                    except Exception as e:
                        logger.debug(f"Anomaly [{signal_type}] {model_type} failed: {e}")
            
            if normalized_scores:
                ensemble_score = float(np.mean(list(normalized_scores.values())))
            else:
                ensemble_score = 0.0
            
            is_anomaly = ensemble_score < threshold
            
            return {
                'score': float(ensemble_score),
                'threshold': threshold,
                'is_anomaly': bool(is_anomaly),
                'num_detectors': len(normalized_scores)
            }
        
        except Exception as e:
            logger.error(f"Error in ensemble scoring: {e}")
            return {
                'score': 0.0,
                'threshold': threshold,
                'is_anomaly': False,
                'error': str(e)
            }
    
    def run_inference(self, row):
        """Run full inference on a CSV row"""
        try:
            timestamp = pd.to_datetime(row['utc_timestamp']).isoformat()
            features = self._extract_features(row)
            
            # Anomaly detection
            anomaly_results = {}
            
            # Solar anomalies
            if 'pv_power' in features:
                solar_features = self._build_solar_anomaly_vector(features)
                if solar_features is not None:
                    solar_score = self._ensemble_anomaly_score(
                        solar_features.flatten(),
                        'solar',
                        threshold=self.solar_anomaly_threshold
                    )
                    anomaly_results['solar'] = solar_score
            
            # Load anomalies
            if 'load_power' in features:
                load_features = self._build_load_anomaly_vector(features)
                if load_features is not None:
                    load_score = self._ensemble_anomaly_score(
                        load_features.flatten(),
                        'load',
                        threshold=self.load_anomaly_threshold
                    )
                    anomaly_results['load'] = load_score
            
            # Forecasting
            forecast_results = {}
            
            # Solar forecasting
            if 'pv_power' in features:
                solar_forecast = self._build_solar_forecast_vector(features)
                if solar_forecast is not None:
                    X_solar = solar_forecast
                    if 'solar' in self.scalers:
                        try:
                            X_solar = self.scalers['solar'].transform(X_solar)
                        except Exception as e:
                            logger.debug(f"Solar scaler transform failed: {e}")
                    
                    for horizon in [15, 30]:
                        predictions = {}
                        for model_algo in ['gbr', 'lgbm', 'hgb']:
                            model_key = f"solar_forecast_h{horizon}_{model_algo}"
                            if model_key in self.models:
                                try:
                                    model = self.models[model_key]
                                    forecast = float(model.predict(X_solar)[0])
                                    predictions[model_algo] = forecast
                                except Exception as e:
                                    logger.debug(f"Solar forecast h{horizon} ({model_algo}) error: {e}")
                        
                        if predictions:
                            avg_prediction = float(np.mean(list(predictions.values())))
                            forecast_results[f'solar_h{horizon}'] = {
                                'average': avg_prediction,
                                'num_models': len(predictions)
                            }
            
            # Load forecasting
            if 'load_power' in features:
                load_forecast = self._build_load_forecast_vector(features)
                if load_forecast is not None:
                    X_load = load_forecast
                    if 'load' in self.scalers:
                        try:
                            X_load = self.scalers['load'].transform(X_load)
                        except Exception as e:
                            logger.debug(f"Load scaler transform failed: {e}")
                    
                    for horizon in [15, 30]:
                        predictions = {}
                        for model_algo in ['gbr', 'lgbm', 'hgb']:
                            model_key = f"load_forecast_h{horizon}_{model_algo}"
                            if model_key in self.models:
                                try:
                                    model = self.models[model_key]
                                    forecast = float(model.predict(X_load)[0])
                                    predictions[model_algo] = forecast
                                except Exception as e:
                                    logger.debug(f"Load forecast h{horizon} ({model_algo}) error: {e}")
                        
                        if predictions:
                            avg_prediction = float(np.mean(list(predictions.values())))
                            forecast_results[f'load_h{horizon}'] = {
                                'average': avg_prediction,
                                'num_models': len(predictions)
                            }
            
            return {
                'timestamp': timestamp,
                'anomaly_detection': anomaly_results,
                'forecasting': forecast_results,
                'features': features
            }
        
        except Exception as e:
            logger.error(f"Error running inference: {e}")
            return None


def clear_dynamodb_table():
    """Delete all items from DynamoDB table using client interface"""
    try:
        logger.info(f"Deleting all items from DynamoDB table: {DYNAMODB_TABLE}")
        
        total_deleted = 0
        
        # Scan all items using client interface (with type descriptors)
        response = ddb_client.scan(TableName=DYNAMODB_TABLE)
        items = response.get('Items', [])
        
        # Delete in batches using client interface
        if items:
            for item in items:
                try:
                    ddb_client.delete_item(
                        TableName=DYNAMODB_TABLE,
                        Key={
                            'source_id': item['source_id'],
                            'event_ts': item['event_ts']
                        }
                    )
                except Exception as e:
                    logger.warning(f"Failed to delete item: {e}")
            total_deleted += len(items)
            logger.info(f"Deleted {len(items)} items from DynamoDB")
        
        # Handle pagination if needed
        while 'LastEvaluatedKey' in response:
            response = ddb_client.scan(
                TableName=DYNAMODB_TABLE,
                ExclusiveStartKey=response['LastEvaluatedKey']
            )
            items = response.get('Items', [])
            
            if items:
                for item in items:
                    try:
                        ddb_client.delete_item(
                            TableName=DYNAMODB_TABLE,
                            Key={
                                'source_id': item['source_id'],
                                'event_ts': item['event_ts']
                            }
                        )
                    except Exception as e:
                        logger.warning(f"Failed to delete item: {e}")
                total_deleted += len(items)
                logger.info(f"Deleted {len(items)} more items from DynamoDB")
        
        logger.info(f"Total deleted: {total_deleted} items from DynamoDB")
    
    except Exception as e:
        logger.error(f"Error clearing DynamoDB table: {e}", exc_info=True)
        raise

def write_batch_to_dynamodb(batch_items, total_count):
    """Write a batch of items to DynamoDB using client interface"""
    try:
        if not batch_items:
            return
        
        logger.debug(f"Writing {len(batch_items)} items to DynamoDB...")
        
        # Convert resource format items to client format (with type descriptors)
        converted_items = []
        for item in batch_items:
            client_item = {}
            for key, value in item.items():
                if isinstance(value, bool):
                    client_item[key] = {'BOOL': value}
                elif isinstance(value, (int, float, Decimal)):
                    client_item[key] = {'N': str(value)}
                elif isinstance(value, str):
                    client_item[key] = {'S': value}
                elif isinstance(value, (set, list)):
                    client_item[key] = {'SS': [str(v) for v in value]}
                elif isinstance(value, dict):
                    client_item[key] = {'S': json.dumps(value)}
                else:
                    client_item[key] = {'S': str(value)}
            converted_items.append(client_item)
        
        # Write using client put_item
        for i, item in enumerate(converted_items, 1):
            try:
                ddb_client.put_item(
                    TableName=DYNAMODB_TABLE,
                    Item=item
                )
            except Exception as e:
                logger.error(f"Error writing item {i}: {e}", exc_info=True)
                raise
        
        logger.info(f"✅ Successfully wrote {len(batch_items)} items to DynamoDB (total: {total_count})")
    except Exception as e:
        logger.error(f"Error writing batch to DynamoDB: {e}", exc_info=True)
        raise


def load_csv_and_insert_to_dynamodb(inference_model, sample_rate=5, start_row=2, max_rows=None):
    """
    Load CSV data, run ML inference, and insert into DynamoDB.
    
    Args:
        inference_model: MLModelInference instance with loaded models
        sample_rate: Load every Nth row (5 = 20% of data)
        start_row: Start from this row (skip header)
        max_rows: Max rows to load (None = all)
    """
    
    if not CSV_FILE.exists():
        logger.error(f"CSV file not found: {CSV_FILE}")
        return
    
    logger.info(f"Reading CSV from: {CSV_FILE}")
    logger.info(f"Note: File has 2.3M rows - loading every {sample_rate}th row")
    
    # Read CSV with chunking
    chunk_size = 5000
    total_loaded = 0
    total_rows = 0
    batch_items = []
    
    try:
        for chunk_idx, df_chunk in enumerate(pd.read_csv(CSV_FILE, chunksize=chunk_size, skiprows=range(1, start_row))):
            logger.info(f"Processing chunk {chunk_idx + 1}...")
            
            # Sample every Nth row
            df_sample = df_chunk.iloc[::sample_rate].copy()
            
            for idx, row in df_sample.iterrows():
                total_rows += 1
                
                # Check max_rows limit
                if max_rows and total_loaded >= max_rows:
                    logger.info(f"Reached max_rows limit ({max_rows})")
                    break
                
                try:
                    # Run ML inference on this row
                    inference_result = inference_model.run_inference(row)
                    
                    if inference_result is None:
                        continue
                    
                    # Extract results
                    timestamp = inference_result['timestamp']
                    anomly_detection = inference_result['anomaly_detection']
                    forecasting = inference_result['forecasting']
                    
                    # Use aggregated source_id (all predictions are from both sensors combined)
                    source_id = 'esp32-combined'
                    
                    # Extract anomaly scores
                    load_anomaly_score = Decimal(str(
                        round(anomly_detection.get('load', {}).get('score', 0.0), 4)
                    ))
                    load_is_anomaly = bool(anomly_detection.get('load', {}).get('is_anomaly', False))
                    
                    solar_anomaly_score = Decimal(str(
                        round(anomly_detection.get('solar', {}).get('score', 0.0), 4)
                    ))
                    solar_is_anomaly = bool(anomly_detection.get('solar', {}).get('is_anomaly', False))
                    
                    # Extract forecasts
                    load_h15_avg = Decimal(str(
                        round(forecasting.get('load_h15', {}).get('average', 0.0), 2)
                    ))
                    load_h30_avg = Decimal(str(
                        round(forecasting.get('load_h30', {}).get('average', 0.0), 2)
                    ))
                    solar_h15_avg = Decimal(str(
                        round(forecasting.get('solar_h15', {}).get('average', 0.0), 2)
                    ))
                    solar_h30_avg = Decimal(str(
                        round(forecasting.get('solar_h30', {}).get('average', 0.0), 2)
                    ))
                    
                    # Compute TTL (expire after 90 days)
                    ttl_epoch = int(time.time()) + (90 * 24 * 3600)
                    
                    # Build DynamoDB item matching cloud-forwarder schema (using native Python types)
                    # Will be converted to client format in write_batch_to_dynamodb()
                    item = {
                        'source_id': source_id,
                        'event_ts': timestamp,
                        'gsi_prediction_type': 'ml_prediction',
                        'gsi_anomaly_flag': 'true' if (load_is_anomaly or solar_is_anomaly) else 'false',
                        'ttl_epoch': ttl_epoch,
                        'load_anomaly_score': float(load_anomaly_score),
                        'load_is_anomaly': load_is_anomaly,
                        'solar_anomaly_score': float(solar_anomaly_score),
                        'solar_is_anomaly': solar_is_anomaly,
                        'load_h15_avg': float(load_h15_avg),
                        'load_h30_avg': float(load_h30_avg),
                        'solar_h15_avg': float(solar_h15_avg),
                        'solar_h30_avg': float(solar_h30_avg),
                        'raw_payload': json.dumps({
                            'pv_power': float(row['pv_power']),
                            'load_power': float(row['load_power']),
                            'net_power': float(row['net_power']),
                            'renewable_utilization': float(row['renewable_utilization']),
                            'grid_dependency': float(row['grid_dependency_est']),
                            'source': 'historical_data_loader',
                            'sensors': ['esp32-1', 'esp32-2']
                        }),
                        'contributing_sensors': ['esp32-1', 'esp32-2']
                    }
                    
                    batch_items.append(item)
                    total_loaded += 1
                    
                    # Batch write to DynamoDB
                    if len(batch_items) >= BATCH_SIZE:
                        write_batch_to_dynamodb(batch_items, total_loaded)
                        batch_items = []
                    
                    if total_loaded % 500 == 0:
                        logger.info(f"Loaded {total_loaded} items (rows processed: {total_rows})")
                
                except Exception as e:
                    logger.warning(f"Error processing row {idx}: {e}")
                    continue
            
            if max_rows and total_loaded >= max_rows:
                break
        
        # Write remaining items
        if batch_items:
            write_batch_to_dynamodb(batch_items, total_loaded)
        
        logger.info(f"Completed! Loaded {total_loaded} ML prediction records into DynamoDB")
    
    except Exception as e:
        logger.error(f"Fatal error during CSV loading: {e}")
        raise


if __name__ == '__main__':
    try:
        # Step 1: Initialize ML models
        logger.info("Initializing ML models...")
        inference = MLModelInference(MODELS_DIR)
        
        # Step 2: Clear existing DynamoDB data
        logger.info("Clearing DynamoDB table...")
        clear_dynamodb_table()
        
        # Step 3: Load CSV and insert with real inference
        # sample_rate=5 loads 20% of data; adjust as needed
        # max_rows limits total items loaded (None = all)
        logger.info("Loading CSV and running ML inference...")
        load_csv_and_insert_to_dynamodb(
            inference,
            sample_rate=5,
            start_row=2,
            max_rows=50000  # Remove or set to None for all data
        )
        
        logger.info("All done!")
    
    except Exception as e:
        logger.error(f"Script failed: {e}", exc_info=True)

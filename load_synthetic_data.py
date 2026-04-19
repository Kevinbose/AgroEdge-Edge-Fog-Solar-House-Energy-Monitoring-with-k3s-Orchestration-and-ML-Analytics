#!/usr/bin/env python3
"""
Load synthetic sensor data into DynamoDB using simple ML models.
- Generates 100 synthetic data points (80% normal, 20% anomaly)
- Clears ALL existing items before loading
- Uses new simple_models for predictions
"""
import sys
sys.path.insert(0, 'ml')

import boto3
import json
import time
import logging
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path
from simple_models import anomaly_detector, load_predictor, solar_predictor, efficiency_calculator

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Load AWS config
ENV_FILE = Path(__file__).parent / 'services' / 'cloud-forwarder' / '.env'
def load_env_file(path):
    env_vars = {}
    if path.exists():
        with open(path, 'r') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, val = line.split('=', 1)
                    env_vars[key.strip()] = val.strip()
    return env_vars

cfg = load_env_file(ENV_FILE)
ddb = boto3.client('dynamodb',
    region_name=cfg.get('AWS_REGION', 'ap-south-1'),
    aws_access_key_id=cfg.get('AWS_ACCESS_KEY_ID'),
    aws_secret_access_key=cfg.get('AWS_SECRET_ACCESS_KEY')
)

TABLE = 'fog-ml-predictions'

def clear_all_items():
    """Delete ALL items from DynamoDB table"""
    logger.info(f"Clearing all items from {TABLE}...")
    deleted = 0
    try:
        while True:
            resp = ddb.scan(TableName=TABLE, Limit=100)
            items = resp.get('Items', [])
            if not items:
                logger.info(f"✓ Deleted {deleted} items total")
                break
            for item in items:
                ddb.delete_item(TableName=TABLE,
                    Key={'source_id': item['source_id'], 'event_ts': item['event_ts']})
                deleted += 1
            logger.info(f"  {deleted} items deleted...")
            if 'LastEvaluatedKey' not in resp:
                break
    except Exception as e:
        logger.error(f"Error clearing table: {e}")
        return False
    return True

def generate_synthetic_data(num=100, anom_ratio=0.2):
    """Generate 100 points: 80% normal, 20% anomaly"""
    data = []
    num_anom = int(num * anom_ratio)
    num_norm = num - num_anom
    
    # Normal readings
    for i in range(num_norm):
        hour = (i * 24 / num_norm) % 24
        solar = 80 * np.sin((hour - 6) * np.pi / 12) if 6 <= hour < 18 else 0
        pv = max(0, solar + np.random.normal(0, 5))
        load = np.random.uniform(100, 2500)
        data.append((pv, load, False))
    
    # Anomaly readings
    for i in range(num_anom):
        atype = np.random.choice(['low', 'high', 'both'])
        if atype == 'low':
            pv, load = np.random.uniform(0, 5), np.random.uniform(10, 60)
        elif atype == 'high':
            pv, load = np.random.uniform(115, 150), np.random.uniform(3100, 5000)
        else:
            pv = np.random.choice([np.random.uniform(0, 5), np.random.uniform(115, 150)])
            load = np.random.choice([np.random.uniform(10, 60), np.random.uniform(3100, 5000)])
        data.append((pv, load, True))
    
    np.random.shuffle(data)
    return data

def load_to_dynamodb():
    """Clear table and load new synthetic data"""
    try:
        # ===== STEP 1: CLEAR ALL DATA =====
        if not clear_all_items():
            return False
        
        # ===== STEP 2: GENERATE SYNTHETIC DATA =====
        logger.info("Generating 100 synthetic data points (80% normal, 20% anomaly)...")
        data = generate_synthetic_data(num=100, anom_ratio=0.2)
        logger.info(f"Generated {len(data)} points")
        
        # ===== STEP 3: INITIALIZE PREDICTORS =====
        for _ in range(10):
            load_predictor.add_value(np.random.uniform(500, 2000))
            solar_predictor.add_value(np.random.uniform(20, 80))
        
        # ===== STEP 4: PROCESS AND LOAD =====
        logger.info("Processing through ML models and loading to DynamoDB...")
        base_time = datetime.utcnow()
        written = 0
        
        for idx, (pv, load, expected_anom) in enumerate(data):
            # Run models
            load_predictor.add_value(load)
            solar_predictor.add_value(pv)
            
            load_anom = anomaly_detector.detect_load_anomaly(load)
            solar_anom = anomaly_detector.detect_solar_anomaly(pv)
            is_anom = load_anom['is_anomaly'] or solar_anom['is_anomaly']
            
            eff = efficiency_calculator.calculate(pv, load)
            
            # Build item (convert numpy.bool_ to native bool)
            item = {
                'source_id': {'S': 'esp32-combined'},
                'event_ts': {'S': (base_time + timedelta(minutes=idx)).isoformat() + 'Z'},
                'gsi_prediction_type': {'S': 'ml_prediction'},
                'gsi_anomaly_flag': {'S': 'true' if is_anom else 'false'},
                'ttl_epoch': {'N': str(int(time.time()) + 90*24*3600)},
                'pv_power': {'N': str(round(pv, 2))},
                'load_power': {'N': str(round(load, 2))},
                'load_anomaly_score': {'N': str(load_anom['score'])},
                'load_is_anomaly': {'BOOL': bool(load_anom['is_anomaly'])},
                'solar_anomaly_score': {'N': str(solar_anom['score'])},
                'solar_is_anomaly': {'BOOL': bool(solar_anom['is_anomaly'])},
                'load_h15_avg': {'N': str(round(load_predictor.predict_h15(), 2))},
                'load_h30_avg': {'N': str(round(load_predictor.predict_h30(), 2))},
                'solar_h15_avg': {'N': str(round(solar_predictor.predict_h15(), 2))},
                'solar_h30_avg': {'N': str(round(solar_predictor.predict_h30(), 2))},
                'renewable_utilization': {'N': str(round(eff['renewable_utilization'], 2))},
                'grid_dependency': {'N': str(round(eff['grid_dependency'], 2))},
                'net_power': {'N': str(round(eff['net_power'], 2))},
                'contributing_sensors': {'SS': ['esp32-1', 'esp32-2']},
                'raw_payload': {'S': json.dumps({
                    'pv_power': round(pv, 2),
                    'load_power': round(load, 2),
                    'is_anomaly_expected': expected_anom,
                    'efficiency': eff,
                    'source': 'synthetic_loader'
                })}
            }
            
            # Write to DynamoDB
            try:
                ddb.put_item(TableName=TABLE, Item=item)
                written += 1
                if (idx + 1) % 10 == 0:
                    logger.info(f"  Written {idx + 1}/{len(data)} items")
            except Exception as e:
                logger.error(f"Failed to write item {idx + 1}: {e}")
        
        logger.info(f"✓ Successfully loaded {written} items to DynamoDB")
        return True
        
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        return False

if __name__ == '__main__':
    logger.info("=" * 70)
    logger.info("FOG ML - Synthetic Data Loader (New Simple Models)")
    logger.info("=" * 70)
    
    success = load_to_dynamodb()
    
    if success:
        logger.info("✓ Pipeline completed successfully!")
    else:
        logger.error("✗ Pipeline failed!")
    
    logger.info("=" * 70)

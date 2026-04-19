"""
Preprocessor Service
Cleans and normalizes aggregated sensor data
Optionally writes to DynamoDB
Forwards to ML Inference Service
"""

from flask import Flask, request, jsonify
import os
import requests
import logging
from datetime import datetime
import numpy as np
import boto3
from botocore.exceptions import ClientError

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

class Preprocessor:
    def __init__(self):
        # ML Inference service URL
        self.ml_inference_url = os.getenv('ML_INFERENCE_URL', 'http://ml-inference:5002/predict')
        
        # Cloud Forwarder service URL for storing to S3
        self.cloud_forwarder_url = os.getenv('CLOUD_FORWARDER_URL', 'http://cloud-forwarder:5004/forward')
        
        # AWS Configuration - TODO: Fill in your AWS credentials and region
        self.aws_region = os.getenv('AWS_REGION', 'us-east-1')  # TODO: Set your AWS region
        self.dynamodb_table_name = os.getenv('DYNAMODB_TABLE_NAME', 'sensor-features')  # TODO: Set your DynamoDB table name
        self.enable_dynamodb = os.getenv('ENABLE_DYNAMODB', 'false').lower() == 'true'
        
        # Initialize DynamoDB client if enabled
        self.dynamodb_client = None
        if self.enable_dynamodb:
            try:
                # TODO: Configure AWS credentials via environment variables or IAM role
                # AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY should be set
                self.dynamodb_client = boto3.client('dynamodb', region_name=self.aws_region)
                logger.info(f"DynamoDB client initialized for table: {self.dynamodb_table_name}")
            except Exception as e:
                logger.warning(f"Failed to initialize DynamoDB client: {e}")
                logger.warning("DynamoDB writes will be disabled")
                self.enable_dynamodb = False
        
        # Normalization parameters (can be learned from training data)
        self.feature_ranges = {
            'temperature': (20.0, 35.0),
            'humidity': (30.0, 80.0),
            'pressure': (980.0, 1030.0),
            'gas_resistance': (10000.0, 100000.0),
            'current': (0.0, 15.0),
            'voltage': (220.0, 240.0),
            'power': (0.0, 3600.0),
            'energy': (0.0, 100000.0)
        }
        
        logger.info("Preprocessor initialized")
        logger.info(f"ML Inference URL: {self.ml_inference_url}")
        logger.info(f"Cloud Forwarder URL: {self.cloud_forwarder_url}")
        logger.info(f"DynamoDB enabled: {self.enable_dynamodb}")
    
    def normalize_feature(self, value, feature_name):
        """Normalize feature value to [0, 1] range"""
        if feature_name not in self.feature_ranges:
            return value
        
        min_val, max_val = self.feature_ranges[feature_name]
        
        # Handle edge cases
        if max_val == min_val:
            return 0.5
        
        # Normalize to [0, 1]
        normalized = (value - min_val) / (max_val - min_val)
        
        # Clip to [0, 1]
        return max(0.0, min(1.0, normalized))
    
    def clean_data(self, sensor_data):
        """Clean and validate sensor data"""
        cleaned = {}
        
        for sensor_name, sensor_info in sensor_data.items():
            value = sensor_info.get('value')
            
            # Check for None or invalid values
            if value is None:
                logger.warning(f"Missing value for {sensor_name}")
                continue
            
            # Check for NaN or Inf
            if isinstance(value, (int, float)):
                if np.isnan(value) or np.isinf(value):
                    logger.warning(f"Invalid value for {sensor_name}: {value}")
                    continue
            
            cleaned[sensor_name] = {
                'value': float(value),
                'unit': sensor_info.get('unit', ''),
                'sensor_id': sensor_info.get('sensor_id', '')
            }
        
        return cleaned
    
    def write_to_dynamodb(self, preprocessed_data):
        """Write preprocessed data to DynamoDB"""
        if not self.enable_dynamodb or not self.dynamodb_client:
            return False
        
        try:
            # Prepare DynamoDB item
            item = {
                'timestamp': {'S': preprocessed_data['timestamp']},
                'features': {'NS': [str(f) for f in preprocessed_data['features']]},
                'raw_values': {k: {'N': str(v)} for k, v in preprocessed_data['raw_values'].items()}
            }
            
            # Write to DynamoDB
            response = self.dynamodb_client.put_item(
                TableName=self.dynamodb_table_name,
                Item=item
            )
            
            logger.info(f"Data written to DynamoDB table: {self.dynamodb_table_name}")
            return True
            
        except ClientError as e:
            logger.error(f"DynamoDB error: {e}")
            return False
        except Exception as e:
            logger.error(f"Error writing to DynamoDB: {e}")
            return False
    
    def preprocess(self, data):
        """Preprocess sensor data"""
        try:
            timestamp = data.get('timestamp', datetime.utcnow().isoformat())
            
            # New 2-sensor format: pv_power and load_power
            raw_pv_power = float(data.get('pv_power', 0.0))
            raw_load_power = float(data.get('load_power', 0.0))
            pv_power = max(0.0, raw_pv_power)
            load_power = max(0.0, raw_load_power)

            if pv_power != raw_pv_power or load_power != raw_load_power:
                logger.warning(
                    f"Clamped negative power values: pv={raw_pv_power:.2f} -> {pv_power:.2f}, "
                    f"load={raw_load_power:.2f} -> {load_power:.2f}"
                )
            
            # Compute derived features
            net_power = pv_power - load_power
            renewable_util = pv_power / (load_power + 1e-6)  # Avoid division by zero
            grid_dep = load_power / (pv_power + load_power + 1e-6)
            
            # Create preprocessed data structure with computed features
            preprocessed = {
                'timestamp': timestamp,
                'pv_power': round(pv_power, 2),
                'load_power': round(load_power, 2),
                'net_power': round(net_power, 2),
                'renewable_utilization': round(renewable_util, 4),
                'grid_dependency': round(grid_dep, 4),
                'features': [
                    pv_power,
                    load_power, 
                    net_power,
                    renewable_util,
                    grid_dep,
                    0.0,  # placeholder for historical features
                    0.0,
                    0.0
                ],
                'feature_names': ['pv_power', 'load_power', 'net_power', 'renewable_util', 'grid_dep', 'reserved1', 'reserved2', 'reserved3'],
                'metadata': {
                    'source': 'data-collector',
                    'sensors': data.get('metadata', {}).get('contributing_devices', ['esp32-1', 'esp32-2'])
                }
            }
            
            sensors_list = preprocessed.get('metadata', {}).get('sensors', [])
            logger.info(f"Preprocessed: pv={pv_power:.2f}, load={load_power:.2f}, net={net_power:.2f} Wh/min | sensors={sensors_list}")
            return preprocessed
            
        except Exception as e:
            logger.error(f"Error preprocessing data: {e}")
            raise
    
    def forward_to_ml_inference(self, preprocessed_data):
        """Forward preprocessed data to ML Inference service"""
        try:
            response = requests.post(
                self.ml_inference_url,
                json=preprocessed_data,
                timeout=5
            )
            if response.status_code == 200:
                logger.info("Successfully forwarded to ML Inference")
                return response.json()
            else:
                logger.warning(f"ML Inference returned status {response.status_code}")
                return None
        except requests.exceptions.RequestException as e:
            logger.error(f"Error forwarding to ML Inference: {e}")
            return None
    
    def forward_to_cloud_forwarder(self, preprocessed_data):
        """Forward preprocessed data to Cloud Forwarder for S3 storage"""
        try:
            response = requests.post(
                self.cloud_forwarder_url,
                json=preprocessed_data,
                timeout=5
            )
            if response.status_code == 200:
                logger.info("Successfully forwarded to Cloud Forwarder for S3 storage")
                return response.json()
            else:
                logger.warning(f"Cloud Forwarder returned status {response.status_code}")
                return None
        except requests.exceptions.RequestException as e:
            logger.error(f"Error forwarding to Cloud Forwarder: {e}")
            return None

# Global Preprocessor instance
preprocessor = Preprocessor()

@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'service': 'preprocessor',
        'dynamodb_enabled': preprocessor.enable_dynamodb
    }), 200

@app.route('/process', methods=['POST'])
def process():
    """Process sensor data"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({'error': 'No data provided'}), 400
        
        # Preprocess data
        preprocessed = preprocessor.preprocess(data)
        
        # Write to DynamoDB if enabled
        if preprocessor.enable_dynamodb:
            preprocessor.write_to_dynamodb(preprocessed)
        
        # Forward to ML Inference
        ml_result = preprocessor.forward_to_ml_inference(preprocessed)
        
        # Forward to Cloud Forwarder for S3 storage
        cloud_result = preprocessor.forward_to_cloud_forwarder(preprocessed)
        
        return jsonify({
            'status': 'success',
            'preprocessed': preprocessed,
            'ml_result': ml_result,
            'cloud_result': cloud_result,
            'dynamodb_written': preprocessor.enable_dynamodb
        }), 200
        
    except Exception as e:
        logger.error(f"Error processing request: {e}")
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    port = int(os.getenv('PORT', '5001'))
    app.run(host='0.0.0.0', port=port, debug=False)

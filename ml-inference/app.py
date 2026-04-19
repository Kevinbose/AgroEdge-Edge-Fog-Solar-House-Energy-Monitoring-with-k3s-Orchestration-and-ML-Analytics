"""
ML Inference Application - Simple Models Version
Uses pure Python, stateless threshold-based models (NO pickle files)
"""

from flask import Flask, request, jsonify
import paho.mqtt.client as mqtt
import json
import os
import logging
import threading
import time
from datetime import datetime
import sys
import requests
from urllib.parse import urljoin

# Import simple models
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

app = Flask(__name__)

class MLInference:
    def __init__(self):
        self.mqtt_broker = os.getenv('MQTT_BROKER_HOST', 'mosquitto')
        self.mqtt_port = int(os.getenv('MQTT_BROKER_PORT', '1883'))
        
        # Prediction forwarding config
        self.enable_prediction_forwarding = os.getenv('ENABLE_PREDICTION_FORWARDING', 'false').lower() == 'true'
        self.prediction_forwarder_url = os.getenv('PREDICTION_FORWARDER_URL', 'http://cloud-forwarder:5004/forward/prediction')
        self.prediction_forwarder_timeout = float(os.getenv('PREDICTION_FORWARDER_TIMEOUT_SECONDS', '3.0'))
        
        self.mqtt_client = mqtt.Client(client_id='ml-inference-service')
        self.mqtt_client.on_connect = self._on_mqtt_connect
        self.mqtt_client.on_message = self._on_mqtt_message
        
        # Start MQTT in background
        self.mqtt_thread = threading.Thread(target=self._mqtt_loop, daemon=True)
        self.mqtt_thread.start()
        
        logger.info("✅ ML Inference Service initialized")
        logger.info(f"   Using SIMPLE MODELS (no pickle files)")
        logger.info(f"   Load thresholds: {anomaly_detector.load_thresholds['min']}-{anomaly_detector.load_thresholds['max']}W")
        logger.info(f"   Solar thresholds: {anomaly_detector.solar_thresholds['min']}-{anomaly_detector.solar_thresholds['max']}W")
        logger.info(f"   MQTT Broker: {self.mqtt_broker}:{self.mqtt_port}")
        logger.info(f"   Prediction forwarding: {'ENABLED' if self.enable_prediction_forwarding else 'DISABLED'}")
        if self.enable_prediction_forwarding:
            logger.info(f"   Forwarder URL: {self.prediction_forwarder_url}")
    
    def _mqtt_loop(self):
        """MQTT connection loop"""
        while True:
            try:
                self.mqtt_client.connect(self.mqtt_broker, self.mqtt_port, keepalive=60)
                self.mqtt_client.loop_forever()
            except Exception as e:
                logger.error(f"MQTT error: {e}")
                time.sleep(5)
    
    def _on_mqtt_connect(self, client, userdata, flags, rc):
        """MQTT connection handler"""
        if rc == 0:
            logger.info("✓ Connected to MQTT broker")
            client.subscribe('fog/preprocessed/data', qos=1)
            logger.info("✓ Subscribed to fog/preprocessed/data")
        else:
            logger.error(f"✗ MQTT connection failed: code {rc}")
    
    def _on_mqtt_message(self, client, userdata, msg):
        """MQTT message handler"""
        try:
            data = json.loads(msg.payload.decode())
            self._process_inference(data)
        except Exception as e:
            logger.error(f"Error processing message: {e}")
    
    def _process_inference(self, data):
        """Run ML inference on data and forward predictions to cloud if enabled"""
        try:
            # Extract values
            pv_power = float(data.get('pv_power', 0))
            load_power = float(data.get('load_power', 0))
            timestamp = data.get('timestamp', datetime.utcnow().isoformat())
            source_id = data.get('source_id', 'fog-system')
            
            # Run anomaly detection
            solar_anom = anomaly_detector.detect_solar_anomaly(pv_power)
            load_anom = anomaly_detector.detect_load_anomaly(load_power)
            
            # Log results
            solar_status = "🚨 ANOMALY" if solar_anom['is_anomaly'] else "✓ NORMAL"
            load_status = "🚨 ANOMALY" if load_anom['is_anomaly'] else "✓ NORMAL"
            
            logger.info(f"━ {solar_status} Solar: {pv_power:.1f}W (thresholds: <5W or >=115W)")
            logger.info(f"━ {load_status} Load: {load_power:.1f}W (thresholds: <50W or >3000W)")
            
            # Run predictions
            solar_predictor.add_value(pv_power)
            load_predictor.add_value(load_power)
            
            solar_h15 = solar_predictor.predict_h15()
            solar_h30 = solar_predictor.predict_h30()
            load_h15 = load_predictor.predict_h15()
            load_h30 = load_predictor.predict_h30()
            
            logger.info(f"  Solar forecast: h15={solar_h15:.1f}W, h30={solar_h30:.1f}W")
            logger.info(f"  Load forecast: h15={load_h15:.1f}W, h30={load_h30:.1f}W")
            
            # Efficiency
            eff = efficiency_calculator.calculate(pv_power, load_power)
            logger.info(f"  Efficiency: renewable={eff['renewable_utilization']:.1f}%, grid_dep={eff['grid_dependency']:.1f}%")
            
            # Forward predictions to cloud-forwarder if enabled
            if self.enable_prediction_forwarding:
                self._forward_prediction({
                    'timestamp': timestamp,
                    'source_id': source_id,
                    'solar_power': pv_power,
                    'load_power': load_power,
                    'solar_anomaly': solar_anom['is_anomaly'],
                    'load_anomaly': load_anom['is_anomaly'],
                    'solar_forecast_h15': solar_h15,
                    'solar_forecast_h30': solar_h30,
                    'load_forecast_h15': load_h15,
                    'load_forecast_h30': load_h30,
                    'renewable_utilization': eff['renewable_utilization'],
                    'grid_dependency': eff['grid_dependency'],
                    'model_version': 'simple_models_2.0'
                })
            
        except Exception as e:
            logger.error(f"Inference error: {e}")
    
    def _forward_prediction(self, prediction_data):
        """Send prediction to cloud-forwarder for DynamoDB storage"""
        try:
            response = requests.post(
                self.prediction_forwarder_url,
                json=prediction_data,
                timeout=self.prediction_forwarder_timeout
            )
            if response.status_code == 200:
                logger.info(f"✓ Prediction forwarded to cloud-forwarder")
            else:
                logger.warning(f"⚠ Cloud-forwarder returned status {response.status_code}")
        except Exception as e:
            logger.warning(f"⚠ Failed to forward prediction: {e}")


# Initialize service
ml_service = MLInference()

@app.route('/health', methods=['GET'])
def health():
    return jsonify({
        'status': 'healthy',
        'service': 'ml-inference',
        'model_type': 'simple_stateless',
        'load_thresholds': anomaly_detector.load_thresholds,
        'solar_thresholds': anomaly_detector.solar_thresholds
    }), 200

@app.route('/predict', methods=['POST'])
def predict():
    """HTTP endpoint for inference"""
    try:
        data = request.get_json()
        ml_service._process_inference(data)
        return jsonify({'status': 'processed'}), 200
    except Exception as e:
        logger.error(f"Error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/models', methods=['GET'])
def models():
    """Model information"""
    return jsonify({
        'type': 'simple_stateless',
        'version': '2.0_NEW',
        'description': 'Pure Python threshold-based models (NO pickle files)',
        'anomaly_detection': {
            'solar': {'min': 5, 'max': 115, 'unit': 'watts', 'note': 'max uses >= operator'},
            'load': {'min': 50, 'max': 3000, 'unit': 'watts'}
        },
        'forecasting': {
            'type': 'moving_average + linear_regression',
            'horizons': [15, 30],
            'horizons_unit': 'minutes',
            'signals': ['solar', 'load']
        },
        'efficiency': {
            'metrics': ['renewable_utilization', 'grid_dependency', 'net_power'],
            'unit': 'percentage'
        }
    }), 200

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5002, debug=False)

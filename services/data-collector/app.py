"""
Data Collector Service
Subscribes to all MQTT topics and aggregates sensor data
Forwards aggregated data to Preprocessor and Cloud Forwarder services
"""

from flask import Flask, jsonify
import paho.mqtt.client as mqtt
import json
import os
import requests
import threading
import time
from datetime import datetime, timezone
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

class DataCollector:
    def __init__(self):
        # MQTT Configuration
        self.mqtt_broker = os.getenv('MQTT_BROKER_HOST', 'mosquitto')
        self.mqtt_port = int(os.getenv('MQTT_BROKER_PORT', '1883'))
        
        # Service URLs
        self.preprocessor_url = os.getenv('PREPROCESSOR_URL', 'http://preprocessor:5001/process')
        self.cloud_forwarder_url = os.getenv('CLOUD_FORWARDER_URL', 'http://cloud-forwarder:5004/forward')
        
        # Subscribe broadly to ESP32 topics to support simulator + hardware payloads.
        raw_topics = os.getenv('MQTT_SUBSCRIBE_TOPICS', 'sensors/#,sensor/#')
        self.subscribe_topics = [topic.strip() for topic in raw_topics.split(',') if topic.strip()]

        # Required sensors for feature vector generation.
        self.required_sensors = {'pv_power', 'load_power'}

        # Protect against forwarding stale values when one device is disconnected.
        self.max_sensor_age_seconds = float(os.getenv('MAX_SENSOR_AGE_SECONDS', '300'))
        
        # Buffer to store recent sensor readings
        self.sensor_buffer = {}
        self.buffer_lock = threading.Lock()
        
        # Aggregation window (seconds)
        self.aggregation_window = float(os.getenv('AGGREGATION_WINDOW', '120.0'))
        
        # Initialize MQTT client
        self.mqtt_client = mqtt.Client(client_id='data-collector')
        self.mqtt_client.on_connect = self.on_mqtt_connect
        self.mqtt_client.on_message = self.on_mqtt_message
        
        # Start MQTT connection in background thread
        self.mqtt_thread = threading.Thread(target=self.start_mqtt_loop, daemon=True)
        self.mqtt_thread.start()
        
        # Start aggregation timer
        self.aggregation_thread = threading.Thread(target=self.aggregation_loop, daemon=True)
        self.aggregation_thread.start()
        
        logger.info(f"Data Collector initialized")
        logger.info(f"MQTT Broker: {self.mqtt_broker}:{self.mqtt_port}")
        logger.info(f"Preprocessor URL: {self.preprocessor_url}")
        logger.info(f"Cloud Forwarder URL: {self.cloud_forwarder_url}")
        logger.info(f"Aggregation window: {self.aggregation_window}s")
        logger.info(f"MQTT subscribe topics: {self.subscribe_topics}")
    
    def on_mqtt_connect(self, client, userdata, flags, rc):
        """Callback when connected to MQTT broker"""
        if rc == 0:
            logger.info("Connected to MQTT broker")
            # Subscribe to all topics
            for topic in self.subscribe_topics:
                client.subscribe(topic, qos=1)
                logger.info(f"Subscribed to topic: {topic}")
        else:
            logger.error(f"Failed to connect to MQTT broker, return code {rc}")

    def parse_timestamp(self, raw_ts):
        """Parse incoming timestamp; return aware UTC datetime or None."""
        if not isinstance(raw_ts, str) or not raw_ts:
            return None
        try:
            parsed = datetime.fromisoformat(raw_ts.replace('Z', '+00:00'))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return parsed.astimezone(timezone.utc)
        except ValueError:
            return None

    def as_float(self, value):
        """Best-effort numeric conversion for sensor values."""
        try:
            if value is None:
                return None
            return float(value)
        except (TypeError, ValueError):
            return None
    
    def on_mqtt_message(self, client, userdata, msg):
        """Callback when message received from MQTT"""
        try:
            topic = msg.topic
            payload = json.loads(msg.payload.decode())
            
            if not isinstance(payload, dict):
                logger.warning(f"Ignoring non-object payload on topic {topic}")
                return

            device_id = payload.get('device_id', 'unknown-device')
            sensor_timestamp_raw = payload.get('timestamp')
            parsed_sensor_ts = self.parse_timestamp(sensor_timestamp_raw)
            sensor_ts = parsed_sensor_ts.isoformat() if parsed_sensor_ts else datetime.now(timezone.utc).isoformat()

            sensors_in_payload = [name for name in self.required_sensors if name in payload]
            if not sensors_in_payload:
                logger.debug(f"Topic {topic} does not include required sensors; keys={list(payload.keys())}")
                return

            now_iso = datetime.now(timezone.utc).isoformat()
            with self.buffer_lock:
                for sensor_type in sensors_in_payload:
                    value = self.as_float(payload.get(sensor_type))
                    if value is None:
                        logger.warning(f"Invalid {sensor_type} value from {device_id}: {payload.get(sensor_type)}")
                        continue

                    self.sensor_buffer[sensor_type] = {
                        'value': value,
                        'unit': 'Wh/min',
                        'timestamp': sensor_ts,
                        'device_id': device_id,
                        'data_type': payload.get('data_type', 'UNKNOWN'),
                        'received_at': now_iso,
                        'topic': topic
                    }

                    logger.info(
                        f"Received {sensor_type}: {value:.2f} Wh/min from {device_id} "
                        f"(topic={topic}, data_type={payload.get('data_type', 'UNKNOWN')})"
                    )
            
        except Exception as e:
            logger.error(f"Error processing MQTT message: {e}")
    
    def start_mqtt_loop(self):
        """Start MQTT client loop"""
        try:
            self.mqtt_client.connect(self.mqtt_broker, self.mqtt_port, 60)
            self.mqtt_client.loop_forever()
        except Exception as e:
            logger.error(f"MQTT connection error: {e}")
            # Retry connection
            time.sleep(5)
            self.start_mqtt_loop()
    
    def create_feature_vector(self):
        """Create aggregated feature vector from sensor buffer"""
        with self.buffer_lock:
            # Wait for both pv_power and load_power to be available.
            available_sensors = set(self.sensor_buffer.keys())
            
            if not self.required_sensors.issubset(available_sensors):
                missing = self.required_sensors - available_sensors
                logger.debug(f"Waiting for sensors: {missing}")
                return None  # Not all required sensors have reported yet

            now = datetime.now(timezone.utc)
            timestamps = []
            for sensor_name in self.required_sensors:
                sensor_entry = self.sensor_buffer.get(sensor_name, {})

                received_at = self.parse_timestamp(sensor_entry.get('received_at'))
                if received_at is None:
                    logger.debug(f"Waiting for valid receive timestamp on {sensor_name}")
                    return None

                sensor_age = (now - received_at).total_seconds()
                if sensor_age > self.max_sensor_age_seconds:
                    logger.warning(
                        f"Sensor {sensor_name} is stale ({sensor_age:.1f}s old); "
                        "waiting for fresh ESP32 data"
                    )
                    return None

                sensor_ts = self.parse_timestamp(sensor_entry.get('timestamp'))
                if sensor_ts is not None:
                    timestamps.append(sensor_ts.isoformat())
                else:
                    timestamps.append(received_at.isoformat())

            aggregate_ts = max(timestamps) if timestamps else datetime.now(timezone.utc).isoformat()
            
            # Extract device_ids that contributed to this aggregation
            contributing_devices = set()
            for sensor_name in self.required_sensors:
                device_id = self.sensor_buffer[sensor_name].get('device_id', 'unknown')
                contributing_devices.add(device_id)
            
            feature_vector = {
                'timestamp': aggregate_ts,
                'pv_power': self.sensor_buffer['pv_power']['value'],
                'load_power': self.sensor_buffer['load_power']['value'],
                'source': 'esp32',
                'metadata': {
                    'contributing_devices': sorted(list(contributing_devices))
                }
            }
            
            logger.info(f"Aggregated: pv={feature_vector['pv_power']:.2f}, load={feature_vector['load_power']:.2f} Wh/min | devices={sorted(list(contributing_devices))}")
            
            return feature_vector
    
    def forward_to_preprocessor(self, feature_vector):
        """Forward aggregated data to Preprocessor service"""
        try:
            response = requests.post(
                self.preprocessor_url,
                json=feature_vector,
                timeout=5
            )
            if response.status_code == 200:
                logger.info("Successfully forwarded data to Preprocessor")
                return response.json()
            else:
                logger.warning(f"Preprocessor returned status {response.status_code}")
                return None
        except requests.exceptions.RequestException as e:
            logger.error(f"Error forwarding to Preprocessor: {e}")
            return None
    
    def forward_to_cloud_forwarder(self, feature_vector):
        """Forward aggregated data to Cloud Forwarder service"""
        try:
            response = requests.post(
                self.cloud_forwarder_url,
                json=feature_vector,
                timeout=5
            )
            if response.status_code == 200:
                logger.info("Successfully forwarded data to Cloud Forwarder")
                return response.json()
            else:
                logger.warning(f"Cloud Forwarder returned status {response.status_code}")
                return None
        except requests.exceptions.RequestException as e:
            logger.error(f"Error forwarding to Cloud Forwarder: {e}")
            return None
    
    def aggregation_loop(self):
        """Periodically aggregate sensor data and forward to services"""
        while True:
            time.sleep(self.aggregation_window)
            
            feature_vector = self.create_feature_vector()
            if feature_vector:
                logger.info(f"Aggregated: pv={feature_vector['pv_power']:.2f}, load={feature_vector['load_power']:.2f} Wh/min")
                
                # Forward to Preprocessor
                preprocessor_result = self.forward_to_preprocessor(feature_vector)
                if preprocessor_result:
                    logger.info("Data successfully processed by Preprocessor")
                
                # Forward to Cloud Forwarder (for AWS IoT Core)
                cloud_result = self.forward_to_cloud_forwarder(feature_vector)
                if cloud_result:
                    logger.info("Data successfully forwarded to Cloud Forwarder")
            else:
                logger.debug("Waiting for all sensors to report...")

# Global DataCollector instance
collector = DataCollector()

@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'service': 'data-collector',
        'sensors_received': len(collector.sensor_buffer),
        'required_sensors': sorted(list(collector.required_sensors)),
        'subscribed_topics': collector.subscribe_topics
    }), 200

@app.route('/sensors', methods=['GET'])
def get_sensors():
    """Get current sensor readings"""
    with collector.buffer_lock:
        return jsonify({
            'sensors': collector.sensor_buffer,
            'count': len(collector.sensor_buffer)
        }), 200

if __name__ == '__main__':
    port = int(os.getenv('PORT', '5000'))
    app.run(host='0.0.0.0', port=port, debug=False)

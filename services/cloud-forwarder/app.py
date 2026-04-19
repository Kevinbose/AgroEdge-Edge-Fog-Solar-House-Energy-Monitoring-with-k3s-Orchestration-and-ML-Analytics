"""
Cloud Forwarder Service
Receives aggregated data and publishes to AWS IoT Core
Stores data in S3 (with optional local log)
"""

from flask import Flask, request, jsonify
import atexit
import os
import json
import logging
from datetime import datetime
import gzip
from pathlib import Path
import boto3
from botocore.exceptions import ClientError
import uuid
import paho.mqtt.client as mqtt
import threading
import time

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

class CloudForwarder:
    def __init__(self):
        # AWS Configuration
        self.aws_region = os.getenv('AWS_REGION', 'us-east-1')
        self.s3_bucket_name = os.getenv('S3_BUCKET_NAME', 'sensor-data-bucket')
        self.s3_prefix = os.getenv('S3_PREFIX', 'raw')
        self.s3_batch_size = max(1, int(os.getenv('S3_BATCH_SIZE', '25')))
        self.s3_flush_interval_seconds = max(1.0, float(os.getenv('S3_FLUSH_INTERVAL_SECONDS', '30')))
        self.iot_endpoint = os.getenv('AWS_IOT_ENDPOINT', '')
        self.iot_topic = os.getenv('AWS_IOT_TOPIC', 'sensors/data')
        self.enable_s3 = os.getenv('ENABLE_S3', 'true').lower() == 'true'
        self.enable_iot_core = os.getenv('ENABLE_IOT_CORE', 'true').lower() == 'true'
        
        # IoT Core Certificate Paths
        self.iot_cert_path = os.getenv('AWS_IOT_CERT_PATH', '')
        self.iot_key_path = os.getenv('AWS_IOT_KEY_PATH', '')
        self.iot_ca_path = os.getenv('AWS_IOT_CA_PATH', '')
        
        # Local file logging (optional) - use a writable tmp dir by default for local runs
        self.output_dir = os.getenv('OUTPUT_DIR', '/tmp/fog_data/cloud-forwarder')
        self.output_file = os.getenv('OUTPUT_FILE', 'cloud_data.jsonl')
        self.enable_local_log = os.getenv('ENABLE_LOCAL_LOG', 'true').lower() == 'true'
        
        # Create output directory if needed (gracefully handle read-only filesystems)
        if self.enable_local_log:
            try:
                Path(self.output_dir).mkdir(parents=True, exist_ok=True)
                self.output_path = os.path.join(self.output_dir, self.output_file)
            except Exception as e:
                logger.warning(f"Cannot create output directory {self.output_dir}: {e}")
                logger.warning("Disabling local logging")
                self.enable_local_log = False
        
        # Initialize AWS clients
        self.s3_client = None
        self.s3_buffer = []
        self.s3_buffer_lock = threading.Lock()
        self.s3_last_flush = time.time()
        self.mqtt_client = None
        self.mqtt_connected = False
        self.mqtt_lock = threading.Lock()
        
        # DynamoDB Configuration (feature-flagged, disabled by default)
        self.enable_dynamodb = os.getenv('ENABLE_DYNAMODB', 'false').lower() == 'true'
        self.ddb_table_name = os.getenv('DDB_TABLE_NAME', 'fog-ml-predictions')
        self.ddb_write_timeout_ms = int(os.getenv('DDB_WRITE_TIMEOUT_MS', '500'))
        self.ddb_max_retries = int(os.getenv('DDB_MAX_RETRIES', '2'))
        self.ddb_writes_ok = 0
        self.ddb_writes_failed = 0
        
        # S3 Client
        if self.enable_s3:
            try:
                self.s3_client = boto3.client('s3', region_name=self.aws_region)
                logger.info(f"S3 client initialized for bucket: {self.s3_bucket_name}")
                threading.Thread(target=self._s3_flush_loop, daemon=True).start()
                atexit.register(self.flush_pending_s3_records)
            except Exception as e:
                logger.warning(f"Failed to initialize S3 client: {e}")
                self.enable_s3 = False
        
        # DynamoDB Client (optional, feature-flagged)
        self.ddb_client = None
        if self.enable_dynamodb:
            try:
                self.ddb_client = boto3.client('dynamodb', region_name=self.aws_region)
                self.ddb_client.describe_table(TableName=self.ddb_table_name)
                logger.info(f"DynamoDB client initialized for table: {self.ddb_table_name}")
            except Exception as e:
                logger.warning(f"Failed to initialize DynamoDB client: {e}")
                logger.warning("DynamoDB write disabled; S3 and local logging will continue")
                self.enable_dynamodb = False
                self.ddb_client = None
        
        # MQTT Client for IoT Core
        if self.enable_iot_core:
            try:
                if not self.iot_endpoint:
                    logger.warning("AWS_IOT_ENDPOINT not set, IoT Core publishing disabled")
                    self.enable_iot_core = False
                elif not all([self.iot_cert_path, self.iot_key_path, self.iot_ca_path]):
                    logger.warning("Missing certificate paths, IoT Core publishing disabled")
                    logger.warning(f"  Cert: {self.iot_cert_path}")
                    logger.warning(f"  Key: {self.iot_key_path}")
                    logger.warning(f"  CA: {self.iot_ca_path}")
                    self.enable_iot_core = False
                else:
                    # Verify certificate files exist
                    missing_files = []
                    if not os.path.exists(self.iot_cert_path):
                        missing_files.append(f"Certificate: {self.iot_cert_path}")
                    if not os.path.exists(self.iot_key_path):
                        missing_files.append(f"Key: {self.iot_key_path}")
                    if not os.path.exists(self.iot_ca_path):
                        missing_files.append(f"CA: {self.iot_ca_path}")
                    
                    if missing_files:
                        logger.warning("Missing certificate files:")
                        for f in missing_files:
                            logger.warning(f"  - {f}")
                        self.enable_iot_core = False
                    else:
                        # Initialize MQTT client for IoT Core
                        self.mqtt_client = mqtt.Client(client_id=f"fog-cloud-forwarder-{os.getenv('DEVICE_ID', 'default')}")
                        self.mqtt_client.on_connect = self._on_mqtt_connect
                        self.mqtt_client.on_disconnect = self._on_mqtt_disconnect
                        self.mqtt_client.on_publish = self._on_mqtt_publish
                        
                        # Set TLS certificates for mutual authentication
                        self.mqtt_client.tls_set(
                            ca_certs=self.iot_ca_path,
                            certfile=self.iot_cert_path,
                            keyfile=self.iot_key_path,
                            cert_reqs=mqtt.ssl.CERT_REQUIRED,
                            tls_version=mqtt.ssl.PROTOCOL_TLSv1_2,
                            ciphers=None
                        )
                        
                        # Disable insecure SSL (enforce certificate verification)
                        self.mqtt_client.tls_insecure = False
                        
                        # Set username/password to empty for certificate auth
                        self.mqtt_client.username_pw_set("", "")
                        
                        # Connect in background thread
                        threading.Thread(target=self._mqtt_connect_loop, daemon=True).start()
                        
                        logger.info(f"MQTT client initialized for IoT Core endpoint: {self.iot_endpoint}")
                        
            except Exception as e:
                logger.error(f"Failed to initialize IoT Core MQTT client: {e}")
                self.enable_iot_core = False
        
        self.record_count = 0
        
        logger.info("Cloud Forwarder initialized")
        logger.info(f"S3 enabled: {self.enable_s3}")
        logger.info(f"IoT Core enabled: {self.enable_iot_core}")
        logger.info(f"Local log enabled: {self.enable_local_log}")
        logger.info(f"DynamoDB enabled: {self.enable_dynamodb}")

    def _parse_event_time(self, timestamp_value):
        if isinstance(timestamp_value, str):
            try:
                return datetime.fromisoformat(timestamp_value.replace('Z', '+00:00'))
            except ValueError:
                pass
        return datetime.utcnow()

    def _extract_source_ids(self, data):
        sensors = data.get('sensors', {}) if isinstance(data, dict) else {}
        source_ids = set()
        for sensor_payload in sensors.values():
            if isinstance(sensor_payload, dict):
                sensor_id = sensor_payload.get('sensor_id') or sensor_payload.get('device_id')
                if sensor_id:
                    source_ids.add(str(sensor_id))
        return sorted(source_ids) or ['unknown']

    def _sanitize_partition_value(self, value):
        return ''.join(char if char.isalnum() or char in ('-', '_') else '-' for char in str(value)) or 'unknown'

    def _build_s3_record(self, data):
        event_time = self._parse_event_time(data.get('timestamp'))
        source_ids = self._extract_source_ids(data)
        return {
            'schema_version': 'v1',
            'event_timestamp': event_time.isoformat(),
            'ingested_at': datetime.utcnow().isoformat(),
            'source_ids': source_ids,
            'sensor_count': len(data.get('sensors', {})) if isinstance(data, dict) else 0,
            'payload': data,
        }

    def _build_s3_partition(self, record):
        event_time = self._parse_event_time(record.get('event_timestamp'))
        device_group = self._sanitize_partition_value('_'.join(record.get('source_ids', ['unknown'])))
        return {
            'year': event_time.strftime('%Y'),
            'month': event_time.strftime('%m'),
            'day': event_time.strftime('%d'),
            'hour': event_time.strftime('%H'),
            'device_group': device_group,
        }

    def _build_s3_key(self, partition, records):
        start_time = self._parse_event_time(records[0].get('event_timestamp'))
        end_time = self._parse_event_time(records[-1].get('event_timestamp'))
        filename = (
            f"batch-{start_time.strftime('%Y%m%dT%H%M%S')}-"
            f"{end_time.strftime('%Y%m%dT%H%M%S')}-"
            f"{uuid.uuid4().hex}.jsonl.gz"
        )
        return (
            f"{self.s3_prefix}/"
            f"year={partition['year']}/month={partition['month']}/day={partition['day']}/"
            f"hour={partition['hour']}/device_group={partition['device_group']}/{filename}"
        )

    def _flush_s3_buffer(self, force=False):
        if not self.enable_s3 or not self.s3_client:
            return False

        with self.s3_buffer_lock:
            should_flush = bool(self.s3_buffer) and (
                force
                or len(self.s3_buffer) >= self.s3_batch_size
                or (time.time() - self.s3_last_flush) >= self.s3_flush_interval_seconds
            )
            if not should_flush:
                return False

            buffered_records = self.s3_buffer
            self.s3_buffer = []
            self.s3_last_flush = time.time()

        partitioned_records = {}
        for record in buffered_records:
            partition = self._build_s3_partition(record)
            partition_key = tuple(sorted(partition.items()))
            partitioned_records.setdefault(partition_key, {'partition': partition, 'records': []})
            partitioned_records[partition_key]['records'].append(record)

        try:
            for partition_bundle in partitioned_records.values():
                records = partition_bundle['records']
                partition = partition_bundle['partition']
                payload = ''.join(json.dumps(record, separators=(',', ':')) + '\n' for record in records)
                compressed_payload = gzip.compress(payload.encode('utf-8'))
                s3_key = self._build_s3_key(partition, records)

                self.s3_client.put_object(
                    Bucket=self.s3_bucket_name,
                    Key=s3_key,
                    Body=compressed_payload,
                    ContentType='application/x-ndjson',
                    ContentEncoding='gzip'
                )

                logger.info(
                    "Stored %s records in S3 batch: s3://%s/%s",
                    len(records),
                    self.s3_bucket_name,
                    s3_key,
                )

            return True
        except ClientError as e:
            logger.error(f"S3 upload error: {e}")
        except Exception as e:
            logger.error(f"Error storing batched data in S3: {e}")

        with self.s3_buffer_lock:
            self.s3_buffer = buffered_records + self.s3_buffer
        return False

    def _s3_flush_loop(self):
        while self.enable_s3:
            try:
                time.sleep(self.s3_flush_interval_seconds)
                self._flush_s3_buffer()
            except Exception as e:
                logger.error(f"Background S3 flush error: {e}")

    def flush_pending_s3_records(self):
        self._flush_s3_buffer(force=True)
    
    def _on_mqtt_connect(self, client, userdata, flags, rc):
        """MQTT connection callback"""
        if rc == 0:
            logger.info("✅ Connected to AWS IoT Core MQTT broker")
            with self.mqtt_lock:
                self.mqtt_connected = True
        else:
            logger.error(f"❌ MQTT connection failed with code: {rc}")
            with self.mqtt_lock:
                self.mqtt_connected = False
    
    def _on_mqtt_disconnect(self, client, userdata, rc):
        """MQTT disconnection callback"""
        if rc != 0:
            logger.warning(f"Unexpected MQTT disconnection with code: {rc}")
        logger.info("Disconnected from MQTT broker")
        with self.mqtt_lock:
            self.mqtt_connected = False
    
    def _on_mqtt_publish(self, client, userdata, mid):
        """MQTT publish callback"""
        logger.debug(f"MQTT message published with id: {mid}")
    
    def _mqtt_connect_loop(self):
        """Background thread to maintain MQTT connection"""
        while self.enable_iot_core:
            try:
                if not self.mqtt_connected:
                    logger.info(f"Attempting to connect to MQTT broker: {self.iot_endpoint}")
                    self.mqtt_client.connect(self.iot_endpoint, port=8883, keepalive=60)
                    self.mqtt_client.loop_start()
                    time.sleep(1)
                else:
                    time.sleep(5)
            except Exception as e:
                logger.error(f"MQTT connection error: {e}")
                time.sleep(5)
    
    def publish_to_iot_core(self, data):
        """Publish data to AWS IoT Core via MQTT"""
        if not self.enable_iot_core or not self.mqtt_client:
            return False
        
        try:
            with self.mqtt_lock:
                if not self.mqtt_connected:
                    logger.warning("MQTT not connected, skipping publish")
                    return False
            
            # Prepare payload
            payload = json.dumps(data)
            
            # Publish to IoT Core topic
            result = self.mqtt_client.publish(
                topic=self.iot_topic,
                payload=payload,
                qos=1  # At-least-once delivery
            )
            
            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                logger.info(f"✅ Data published to IoT Core topic: {self.iot_topic}")
                return True
            else:
                logger.error(f"❌ MQTT publish failed with code: {result.rc}")
                return False
            
        except Exception as e:
            logger.error(f"Error publishing to IoT Core: {e}")
            return False
    
    def store_in_s3(self, data):
        """Store data in S3 as partitioned compressed JSONL batches."""
        if not self.enable_s3 or not self.s3_client:
            return False
        
        try:
            record = self._build_s3_record(data)
            with self.s3_buffer_lock:
                self.s3_buffer.append(record)

            self._flush_s3_buffer()
            return True
            
        except Exception as e:
            logger.error(f"Error queueing data for S3: {e}")
            return False
    
    def write_local_log(self, data):
        """Write data to local file (for debugging)"""
        if not self.enable_local_log:
            return False
        
        try:
            # Add metadata
            record = {
                'timestamp': data.get('timestamp', datetime.utcnow().isoformat()),
                'received_at': datetime.utcnow().isoformat(),
                'data': data
            }
            
            # Append to JSONL file
            with open(self.output_path, 'a') as f:
                f.write(json.dumps(record) + '\n')
            
            return True
            
        except Exception as e:
            logger.error(f"Error writing local log: {e}")
            return False
    
    def store_prediction_in_dynamodb(self, prediction_data):
        """Store ML prediction results in DynamoDB (feature-flagged, optional)"""
        if not self.enable_dynamodb or not self.ddb_client:
            return False
        
        try:
            # Extract key fields from flat ml-inference payload structure
            # ml-inference sends: timestamp, source_id, solar_power, load_power, solar_anomaly, load_anomaly, 
            # solar_forecast_h15, solar_forecast_h30, load_forecast_h15, load_forecast_h30, etc.
            
            # Extract timestamp and source_id
            event_ts = prediction_data.get('timestamp', datetime.utcnow().isoformat())
            source_id = prediction_data.get('source_id', 'unknown')  # From MQTT metadata or ml-inference
            
            # Extract power values
            solar_power = float(prediction_data.get('solar_power', 0.0))
            load_power = float(prediction_data.get('load_power', 0.0))
            
            # Extract anomaly detection results (direct booleans from ml-inference)
            solar_is_anomaly = prediction_data.get('solar_anomaly', False)
            load_is_anomaly = prediction_data.get('load_anomaly', False)
            
            # Extract anomaly scores (compute from model if available, else use defaults)
            # ml-inference doesn't send scores directly, so derive from thresholds
            solar_anomaly_score = 1.0 if solar_is_anomaly else 0.0
            load_anomaly_score = 1.0 if load_is_anomaly else 0.0
            
            # Extract forecast values (direct floats from ml-inference)
            solar_h15_avg = float(prediction_data.get('solar_forecast_h15', 0.0))
            solar_h30_avg = float(prediction_data.get('solar_forecast_h30', 0.0))
            load_h15_avg = float(prediction_data.get('load_forecast_h15', 0.0))
            load_h30_avg = float(prediction_data.get('load_forecast_h30', 0.0))
            
            # Extract efficiency metrics
            renewable_utilization = float(prediction_data.get('renewable_utilization', 0.0))
            grid_dependency = float(prediction_data.get('grid_dependency', 0.0))
            
            # Compute TTL (expire after 90 days)
            ttl_epoch = int(time.time()) + (90 * 24 * 3600)
            
            # Build DynamoDB item - SINGLE entry per prediction
            item = {
                'source_id': {'S': source_id},
                'event_ts': {'S': str(event_ts)},
                'gsi_prediction_type': {'S': 'ml_prediction'},
                'gsi_anomaly_flag': {'S': 'true' if load_is_anomaly or solar_is_anomaly else 'false'},
                'ttl_epoch': {'N': str(ttl_epoch)},
                'solar_power': {'N': str(solar_power)},
                'load_power': {'N': str(load_power)},
                'solar_anomaly': {'BOOL': bool(solar_is_anomaly)},
                'load_anomaly': {'BOOL': bool(load_is_anomaly)},
                'solar_anomaly_score': {'N': str(solar_anomaly_score)},
                'load_anomaly_score': {'N': str(load_anomaly_score)},
                'solar_is_anomaly': {'BOOL': bool(solar_is_anomaly)},
                'load_is_anomaly': {'BOOL': bool(load_is_anomaly)},
                'solar_h15_avg': {'N': str(solar_h15_avg)},
                'solar_h30_avg': {'N': str(solar_h30_avg)},
                'load_h15_avg': {'N': str(load_h15_avg)},
                'load_h30_avg': {'N': str(load_h30_avg)},
                'renewable_utilization': {'N': str(renewable_utilization)},
                'grid_dependency': {'N': str(grid_dependency)},
                'raw_payload': {'S': json.dumps(prediction_data)}
            }
            
            # Write to DynamoDB with retry logic
            retry_count = 0
            while retry_count < self.ddb_max_retries:
                try:
                    self.ddb_client.put_item(
                        TableName=self.ddb_table_name,
                        Item=item
                    )
                    self.ddb_writes_ok += 1
                    logger.info(f"✅ Prediction stored in DynamoDB (source={source_id}, ts={event_ts}, solar={solar_power:.1f}W, load={load_power:.1f}W)")
                    break
                except Exception as e:
                    retry_count += 1
                    if retry_count < self.ddb_max_retries:
                        logger.warning(f"DynamoDB write retry {retry_count}/{self.ddb_max_retries}: {e}")
                        time.sleep(0.1)
                    else:
                        raise
            
            return True
                        
        except Exception as e:
            self.ddb_writes_failed += 1
            logger.warning(f"⚠️  Failed to store prediction in DynamoDB (non-fatal): {e}")
            # Do not raise - allow pipeline to continue
            return False
    
    def forward_to_cloud(self, data):
        """Forward data to AWS cloud services"""
        success_count = 0
        
        # Publish to IoT Core
        if self.publish_to_iot_core(data):
            success_count += 1
        
        # Store in S3
        if self.store_in_s3(data):
            success_count += 1
        
        # Write local log (optional)
        if self.write_local_log(data):
            success_count += 1
        
        self.record_count += 1
        
        logger.info(f"Data forwarded to cloud (record #{self.record_count}, {success_count} destinations)")
        
        return {
            'status': 'success',
            'record_id': self.record_count,
            'destinations': {
                'iot_core': self.enable_iot_core,
                's3': self.enable_s3,
                'local_log': self.enable_local_log
            },
            'success_count': success_count
        }
    
    def get_stats(self):
        """Get statistics about forwarded data"""
        stats = {
            'records_forwarded': self.record_count,
            'destinations': {
                'iot_core_enabled': self.enable_iot_core,
                's3_enabled': self.enable_s3,
                'local_log_enabled': self.enable_local_log,
                'dynamodb_enabled': self.enable_dynamodb
            },
            'pending_s3_records': len(self.s3_buffer) if self.enable_s3 else 0,
            'dynamodb_stats': {
                'writes_ok': self.ddb_writes_ok,
                'writes_failed': self.ddb_writes_failed
            } if self.enable_dynamodb else {}
        }
        
        if self.enable_local_log and os.path.exists(self.output_path):
            stats['local_file_size_bytes'] = os.path.getsize(self.output_path)
            stats['local_file'] = self.output_file
        
        return stats

# Global CloudForwarder instance
cloud_forwarder = CloudForwarder()

@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'service': 'cloud-forwarder',
        'records_forwarded': cloud_forwarder.record_count
    }), 200

@app.route('/forward', methods=['POST'])
def forward():
    """Receive and forward data to cloud"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({'error': 'No data provided'}), 400
        
        # Forward to cloud
        result = cloud_forwarder.forward_to_cloud(data)
        
        return jsonify(result), 200
        
    except Exception as e:
        logger.error(f"Error forwarding data: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/forward/prediction', methods=['POST'])
def forward_prediction():
    """Receive ML predictions and store in DynamoDB"""
    try:
        prediction_data = request.get_json()
        
        if not prediction_data:
            return jsonify({'error': 'No prediction data provided'}), 400
        
        # Store prediction in DynamoDB (feature-flagged, optional)
        if cloud_forwarder.enable_dynamodb:
            cloud_forwarder.store_prediction_in_dynamodb(prediction_data)
        
        return jsonify({
            'status': 'processed',
            'dynamodb_enabled': cloud_forwarder.enable_dynamodb,
            'timestamp': datetime.utcnow().isoformat()
        }), 200
        
    except Exception as e:
        logger.error(f"Error forwarding prediction: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/stats', methods=['GET'])
def stats():
    """Get forwarding statistics"""
    stats_data = cloud_forwarder.get_stats()
    return jsonify(stats_data), 200

if __name__ == '__main__':
    port = int(os.getenv('PORT', '5004'))
    app.run(host='0.0.0.0', port=port, debug=False)

"""
ESP32 Simulator 1 - PV Power Publisher (Residential3)
Reads pv_power from residential3 CSV and publishes to MQTT
"""

import paho.mqtt.client as mqtt
import json
import time
import os
import signal
import sys
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd
import numpy as np

class PVPowerSimulator:
    def __init__(self):
        # MQTT Configuration
        self.broker_host = os.getenv('MQTT_BROKER_HOST', 'mosquitto')
        self.broker_port = int(os.getenv('MQTT_BROKER_PORT', '1883'))
        self.client_id = os.getenv('CLIENT_ID', 'pv-simulator')
        self.device_id = os.getenv('DEVICE_ID', 'esp32-1')
        
        # Topic for publishing pv_power
        self.topic_pv = os.getenv('TOPIC_PV_POWER', 'sensors/esp32-1/pv_power')
        
        # Publishing interval (seconds)
        self.interval = float(os.getenv('PUBLISH_INTERVAL', '60'))
        self.sample_rows = int(os.getenv('SIM_ROWS', '100'))
        self.dataset_path = os.getenv('DATASET_PATH', '/app/dataset.csv')
        
        # Initialize MQTT client
        self.client = mqtt.Client(client_id=self.client_id)
        self.client.on_connect = self.on_connect
        self.client.on_disconnect = self.on_disconnect
        self.connected = False  # Track connection state
        
        # Load dataset
        self.df = None
        self.current_index = 0
        self.load_dataset()
        
        self.running = True
        
        # Setup signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self.signal_handler)
        signal.signal(signal.SIGTERM, self.signal_handler)
    
    def load_dataset(self):
        """Load residential3 training dataset"""
        csv_paths = [
            self.dataset_path,
            '/app/dataset.csv',
            '/Users/anirudh_44/PROJECTS/fog/ml/processed_1min_residential3_training.csv',
        ]
        
        csv_path = None
        for path in csv_paths:
            if Path(path).exists():
                csv_path = path
                break
        
        if csv_path is None:
            print(f"[ESP32-1 PV] Warning: Dataset not found")
            print("[ESP32-1 PV] Creating mock PV data instead")
            self.create_mock_data()
            return
        
        try:
            self.df = pd.read_csv(csv_path)
            if 'pv_power' not in self.df.columns:
                raise ValueError("Column 'pv_power' missing in dataset")

            self.df['pv_power'] = pd.to_numeric(self.df['pv_power'], errors='coerce').fillna(0.0).clip(lower=0.0)

            if self.sample_rows > 0 and len(self.df) > self.sample_rows:
                self.df = self.df.head(self.sample_rows).copy()

            print(f"[ESP32-1 PV] Loaded dataset with {len(self.df)} rows")
            print(f"[ESP32-1 PV] PV Power range: {self.df['pv_power'].min():.2f} -> {self.df['pv_power'].max():.2f} Wh/min")
        except Exception as e:
            print(f"[ESP32-1 PV] Error loading dataset: {e}")
            self.create_mock_data()
    
    def create_mock_data(self):
        """Create synthetic PV data if dataset not available"""
        print("[ESP32-1 PV] Creating mock PV data for testing")
        timestamps = pd.date_range('2014-12-11', periods=1440, freq='1min')
        
        # Create realistic PV data: 0 at night, peaks at midday (~12000)
        hour_of_day = timestamps.hour + timestamps.minute / 60.0
        pv_power = np.where(
            (hour_of_day >= 6) & (hour_of_day < 18),
            12000 * np.sin(np.pi * (hour_of_day - 6) / 12),
            0
        )
        
        mock_pv = np.abs(pv_power) + np.random.normal(0, 500, len(pv_power))
        mock_pv = np.clip(mock_pv, 0.0, None)

        self.df = pd.DataFrame({
            'utc_timestamp': timestamps,
            'pv_power': mock_pv,
        })
    
    def on_connect(self, client, userdata, flags, rc):
        """Callback when connected to MQTT broker"""
        if rc == 0:
            self.connected = True
            print(f"[ESP32-1 PV] Connected to MQTT broker at {self.broker_host}:{self.broker_port}")
        else:
            self.connected = False
            print(f"[ESP32-1 PV] Failed to connect, return code {rc}")
    
    def on_disconnect(self, client, userdata, rc):
        """Callback when disconnected from MQTT broker"""
        self.connected = False
        print(f"[ESP32-1 PV] Disconnected from MQTT broker")
    
    def signal_handler(self, sig, frame):
        """Handle shutdown signals"""
        print("\n[ESP32-1 PV] Shutting down...")
        self.running = False
        self.client.disconnect()
        sys.exit(0)
    
    def get_pv_power(self):
        """Get PV power value from dataset"""
        if self.df is None or self.current_index >= len(self.df):
            return None, None
        
        current_row = self.df.iloc[self.current_index]
        pv_power = max(0.0, float(current_row.get('pv_power', 0.0)))
        
        return pv_power, current_row

    def row_timestamp(self, current_row):
        """Return normalized UTC timestamp from dataset row; fallback to now."""
        row_ts = current_row.get('utc_timestamp') if current_row is not None else None
        if isinstance(row_ts, str) and row_ts:
            try:
                parsed = datetime.fromisoformat(row_ts.replace('Z', '+00:00'))
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=timezone.utc)
                return parsed.astimezone(timezone.utc).isoformat()
            except ValueError:
                pass
        return datetime.now(timezone.utc).isoformat()
    
    def publish_pv_data(self):
        """Publish PV power to MQTT"""
        if not self.connected:
            return
        
        pv_power, current_row = self.get_pv_power()
        
        if current_row is None:
            print("[ESP32-1 PV] No more data, resetting to beginning")
            self.current_index = 0
            pv_power, current_row = self.get_pv_power()
        
        timestamp = self.row_timestamp(current_row)
        
        payload = {
            'device_id': self.device_id,
            'timestamp': timestamp,
            'pv_power': round(pv_power, 2),
        }
        
        try:
            result = self.client.publish(self.topic_pv, json.dumps(payload), qos=1)
            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                print(f"[ESP32-1 PV] Published: pv={pv_power:.2f} Wh/min (row {self.current_index})")
            else:
                print(f"[ESP32-1 PV] Failed to publish: {result.rc}")
        except Exception as e:
            print(f"[ESP32-1 PV] Error publishing: {e}")
        
        # Move to next row
        self.current_index += 1
    def run(self):
        """Main loop"""
        print(f"[ESP32-1 PV] Starting PV Power Simulator (ESP32-1)")
        print(f"[ESP32-1 PV] Device ID: {self.device_id}")
        print(f"[ESP32-1 PV] MQTT Broker: {self.broker_host}:{self.broker_port}")
        print(f"[ESP32-1 PV] Publishing interval: {self.interval}s")
        print(f"[ESP32-1 PV] Topic: {self.topic_pv}")
        print(f"[ESP32-1 PV] Dataset rows: {len(self.df) if self.df is not None else 'N/A'}")
        
        try:
            self.client.connect(self.broker_host, self.broker_port, 60)
            self.client.loop_start()
            
            # Wait for connection with timeout
            max_wait = 10
            waited = 0
            while not self.connected and waited < max_wait:
                time.sleep(0.5)
                waited += 0.5
            
            if not self.connected:
                print("[ESP32-1 PV] Warning: Failed to connect after 10s, continuing anyway")
            
            # Main publishing loop
            while self.running:
                self.publish_pv_data()
                time.sleep(self.interval)
                
        except KeyboardInterrupt:
            print("\n[ESP32-1 PV] Interrupted by user")
        except Exception as e:
            print(f"[ESP32-1 PV] Error: {e}")
        finally:
            self.client.loop_stop()
            self.client.disconnect()
            print("[ESP32-1 PV] Stopped")

if __name__ == '__main__':
    simulator = PVPowerSimulator()
    simulator.run()

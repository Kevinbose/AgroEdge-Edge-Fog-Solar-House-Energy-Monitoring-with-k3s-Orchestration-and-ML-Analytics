"""
ESP32 Simulator 2 - Load Power Publisher (Residential3)
Reads load_power from residential3 CSV and publishes to MQTT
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

class LoadPowerSimulator:
    def __init__(self):
        # MQTT Configuration
        self.broker_host = os.getenv('MQTT_BROKER_HOST', 'mosquitto')
        self.broker_port = int(os.getenv('MQTT_BROKER_PORT', '1883'))
        self.client_id = os.getenv('CLIENT_ID', 'load-simulator')
        self.device_id = os.getenv('DEVICE_ID', 'esp32-2')
        
        # Topic for publishing load_power
        self.topic_load = os.getenv('TOPIC_LOAD_POWER', 'sensors/esp32-2/load_power')
        
        # Publishing interval (seconds)
        self.interval = float(os.getenv('PUBLISH_INTERVAL', '60'))
        self.sample_rows = int(os.getenv('SIM_ROWS', '100'))
        self.dataset_path = os.getenv('DATASET_PATH', '/app/dataset.csv')
        
        # Initialize MQTT client
        self.client = mqtt.Client(client_id=self.client_id)
        self.client.on_connect = self.on_connect
        self.client.on_disconnect = self.on_disconnect
        self.connected = False
        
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
            print(f"[ESP32-2 Load] Warning: Dataset not found")
            print("[ESP32-2 Load] Creating mock Load data instead")
            self.create_mock_data()
            return
        
        try:
            self.df = pd.read_csv(csv_path)
            if 'load_power' not in self.df.columns:
                raise ValueError("Column 'load_power' missing in dataset")

            self.df['load_power'] = pd.to_numeric(self.df['load_power'], errors='coerce').fillna(0.0).clip(lower=0.0)

            if self.sample_rows > 0 and len(self.df) > self.sample_rows:
                self.df = self.df.head(self.sample_rows).copy()

            print(f"[ESP32-2 Load] Loaded dataset with {len(self.df)} rows")
            print(f"[ESP32-2 Load] Load Power range: {self.df['load_power'].min():.2f} -> {self.df['load_power'].max():.2f} Wh/min")
        except Exception as e:
            print(f"[ESP32-2 Load] Error loading dataset: {e}")
            self.create_mock_data()
    
    def create_mock_data(self):
        """Create synthetic Load data if dataset not available"""
        print("[ESP32-2 Load] Creating mock Load data for testing")
        timestamps = pd.date_range('2014-12-11', periods=1440, freq='1min')
        
        # Create realistic load data: ~5700 Wh/min baseline
        self.df = pd.DataFrame({
            'utc_timestamp': timestamps,
            'load_power': np.clip(np.random.normal(5700, 1000, len(timestamps)), 0.0, None),
        })
    
    def on_connect(self, client, userdata, flags, rc):
        """Callback when connected to MQTT broker"""
        if rc == 0:
            self.connected = True
            print(f"[ESP32-2 Load] Connected to MQTT broker at {self.broker_host}:{self.broker_port}")
        else:
            self.connected = False
            print(f"[ESP32-2 Load] Failed to connect, return code {rc}")
    
    def on_disconnect(self, client, userdata, rc):
        """Callback when disconnected from MQTT broker"""
        self.connected = False
        print(f"[ESP32-2 Load] Disconnected from MQTT broker")
    
    def signal_handler(self, sig, frame):
        """Handle shutdown signals"""
        print("\n[ESP32-2 Load] Shutting down...")
        self.running = False
        self.client.disconnect()
        sys.exit(0)
    
    def generate_current(self):
        """Generate realistic RMS current data (0-15 A)"""
        # Simulate appliance usage patterns
        hour = datetime.now().hour
        
        # Higher usage during day (8-22)
        if 8 <= hour <= 22:
            target_current = random.uniform(8, 15)
        else:
            target_current = random.uniform(2, 8)
        
        # Smooth transition
        self.current_base = 0.8 * self.current_base + 0.2 * target_current
        self.current_base = max(0.0, min(15.0, self.current_base))
        
        # Add noise
        noise = random.uniform(-0.3, 0.3)
        return round(max(0.0, min(15.0, self.current_base + noise)), 2)
    
    def generate_voltage(self):
        """Generate realistic RMS voltage data (220-240 V)"""
        # Voltage is relatively stable
        drift = random.uniform(-0.5, 0.5)
        self.voltage_base += drift
        self.voltage_base = max(220.0, min(240.0, self.voltage_base))
        
        # Add small noise
        noise = random.uniform(-1, 1)
        return round(max(220.0, min(240.0, self.voltage_base + noise)), 2)
    
    def generate_power(self, current, voltage):
        """Generate active power from current and voltage"""
        # P = V * I (simplified, assuming unity power factor)
        power = current * voltage
        
        # Add some variation (power factor, harmonics, etc.)
        variation = random.uniform(0.95, 1.05)
        power *= variation
        
        self.power_base = power
        return round(max(0.0, min(3600.0, power)), 2)  # Max 3.6 kW
    
    def generate_energy(self, power):
        """Calculate cumulative energy"""
        current_time = time.time()
        delta_time = current_time - self.last_update_time  # seconds
        self.last_update_time = current_time
        
        # Energy = Power * Time (convert to Wh)
        delta_energy = (power * delta_time) / 3600.0  # Wh
        self.energy_total += delta_energy
        
        return round(self.energy_total, 3)
    
    def get_load_power(self):
        """Get load power value from dataset"""
        if self.df is None or self.current_index >= len(self.df):
            return None, None
        
        current_row = self.df.iloc[self.current_index]
        load_power = max(0.0, float(current_row.get('load_power', 0.0)))
        
        return load_power, current_row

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
    
    def publish_load_data(self):
        """Publish load power to MQTT"""
        load_power, current_row = self.get_load_power()
        
        if current_row is None:
            self.current_index = 0
            load_power, current_row = self.get_load_power()

        if load_power is None:
            load_power = 0.0

        timestamp = self.row_timestamp(current_row)
        
        payload = {
            'device_id': self.device_id,
            'timestamp': timestamp,
            'load_power': round(load_power, 2)
        }
        
        try:
            result = self.client.publish(self.topic_load, json.dumps(payload), qos=1)
            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                print(f"[ESP32-2 Load] Published: load={load_power:.2f} Wh/min (row {self.current_index})")
                self.current_index = (self.current_index + 1) % len(self.df)
            else:
                print(f"[ESP32-2 Load] Publish failed: {result.rc}")
        except Exception as e:
            print(f"[ESP32-2 Load] Error: {e}")
    def run(self):
        """Main loop"""
        print(f"[ESP32-2 Load] Starting Load Power Simulator (ESP32-2)")
        print(f"[ESP32-2 Load] Device ID: {self.device_id}")
        print(f"[ESP32-2 Load] MQTT Broker: {self.broker_host}:{self.broker_port}")
        print(f"[ESP32-2 Load] Publishing interval: {self.interval}s")
        print(f"[ESP32-2 Load] Topic: {self.topic_load}")
        print(f"[ESP32-2 Load] Dataset rows: {len(self.df) if self.df is not None else 'N/A'}")
        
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
                print("[ESP32-2 Load] Warning: Failed to connect after 10s, continuing anyway")
            
            # Main publishing loop
            while self.running:
                self.publish_load_data()
                time.sleep(self.interval)
                
        except KeyboardInterrupt:
            print("\n[ESP32-2 Load] Interrupted by user")
        except Exception as e:
            print(f"[ESP32-2 Load] Error: {e}")
        finally:
            self.client.loop_stop()
            self.client.disconnect()
            print("[ESP32-2 Load] Stopped")

if __name__ == '__main__':
    simulator = LoadPowerSimulator()
    simulator.run()

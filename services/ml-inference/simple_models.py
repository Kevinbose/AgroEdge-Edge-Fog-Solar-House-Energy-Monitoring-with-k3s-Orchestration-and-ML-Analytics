"""
Simple ML Models for FOG System v2.0
Pure Python, stateless, threshold-based models (NO pickle files!)
- Anomaly Detection: Rule-based thresholds
- Prediction: Moving average + linear regression
- Renewable Efficiency: Solar/Load ratio
"""

import numpy as np
from collections import deque
from scipy import stats


class AnomalyDetector:
    """Simple threshold-based anomaly detection (FIXED THRESHOLDS)"""
    
    def __init__(self):
        # FIXED THRESHOLDS - updated April 14, 2026
        self.load_thresholds = {'min': 50, 'max': 3000}      # watts
        self.solar_thresholds = {'min': 5, 'max': 115}       # watts (max changed 110->115, operator >= not >)
    
    def detect_load_anomaly(self, load_power):
        """Detect load anomaly: <50W or >3000W"""
        is_anomaly = load_power < self.load_thresholds['min'] or load_power > self.load_thresholds['max']
        score = 1.0 if is_anomaly else 0.0
        return {
            'is_anomaly': is_anomaly,
            'score': score,
            'thresholds': self.load_thresholds,
            'value': load_power
        }
    
    def detect_solar_anomaly(self, solar_power):
        """Detect solar anomaly: <5W or >=115W (NOTE: >= not >)"""
        is_anomaly = solar_power < self.solar_thresholds['min'] or solar_power >= self.solar_thresholds['max']
        score = 1.0 if is_anomaly else 0.0
        return {
            'is_anomaly': is_anomaly,
            'score': score,
            'thresholds': self.solar_thresholds,
            'value': solar_power
        }


class PowerPredictor:
    """Predict next power value using moving average + linear regression"""
    
    def __init__(self, window_size=10):
        self.window_size = window_size
        self.history = deque(maxlen=window_size)
    
    def add_value(self, value):
        """Add observation to history"""
        self.history.append(float(value))
    
    def predict_next(self):
        """Predict next value using moving average + trend"""
        if len(self.history) < 2:
            return float(np.mean(self.history)) if self.history else 0.0
        
        history_array = np.array(list(self.history))
        
        # Moving average (current + next expected based on trend)
        ma = float(np.mean(history_array))
        
        # Linear regression for trend
        x = np.arange(len(history_array)).reshape(-1, 1)
        y = history_array
        try:
            # Simple linear regression: slope
            slope, intercept = np.polyfit(x.flatten(), y, 1)
            next_idx = len(history_array)
            prediction = slope * next_idx + intercept
            return max(0.0, float(prediction))  # Ensure non-negative
        except:
            return ma
    
    def predict_h15(self):
        """Predict average for next 15 minutes (6 readings at 60-sec intervals)"""
        base = self.predict_next()
        # Add small variance based on history
        if len(self.history) > 1:
            variance = float(np.std(list(self.history)))
            return base + variance * 0.1
        return base
    
    def predict_h30(self):
        """Predict average for next 30 minutes (12 readings at 60-sec intervals)"""
        base = self.predict_next()
        # Assume more variance over longer period
        if len(self.history) > 1:
            variance = float(np.std(list(self.history)))
            return base + variance * 0.2
        return base


class RenewableEfficiency:
    """Calculate renewable energy utilization efficiency"""
    
    def __init__(self):
        self.efficiency_history = deque(maxlen=100)
    
    def calculate(self, solar_power, load_power):
        """
        Calculate efficiency metrics
        - renewable_utilization: (solar / (solar + load)) * 100
        - grid_dependency: (load - solar) / load if load > solar else 0
        """
        if load_power <= 0:
            return {
                'renewable_utilization': 0.0,
                'grid_dependency': 100.0,
                'renewable_percentage': 0.0,
                'net_power': -solar_power
            }
        
        # How much of load is met by solar
        utilization = (min(solar_power, load_power) / load_power) * 100.0
        
        # Grid dependency (how much load comes from grid)
        grid_dep = max(0.0, load_power - solar_power) / load_power * 100.0
        
        # Net power (positive = export, negative = import)
        net = solar_power - load_power
        
        efficiency = {
            'renewable_utilization': float(utilization),
            'grid_dependency': float(grid_dep),
            'renewable_percentage': float(utilization),
            'net_power': float(net),
            'solar_power': float(solar_power),
            'load_power': float(load_power)
        }
        
        self.efficiency_history.append(efficiency)
        return efficiency
    
    def get_average_efficiency(self):
        """Get average efficiency over history"""
        if not self.efficiency_history:
            return 0.0
        return float(np.mean([e['renewable_utilization'] for e in self.efficiency_history]))


# Global model instances (stateless, reusable)
anomaly_detector = AnomalyDetector()
load_predictor = PowerPredictor(window_size=10)
solar_predictor = PowerPredictor(window_size=10)
efficiency_calculator = RenewableEfficiency()

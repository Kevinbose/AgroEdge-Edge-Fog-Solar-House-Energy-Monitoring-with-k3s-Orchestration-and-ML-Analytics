#!/usr/bin/env python3
"""
Verify DynamoDB data for correctness.

Checks:
1. All required fields present
2. Values in expected ranges
3. Anomaly detection logic applied correctly
4. Predictions are reasonable
5. Efficiency metrics are valid
"""

import boto3
import sys
from pathlib import Path
import logging
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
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

# Initialize DynamoDB
ddb_client = boto3.client(
    'dynamodb',
    region_name=AWS_REGION,
    aws_access_key_id=AWS_ACCESS_KEY_ID,
    aws_secret_access_key=AWS_SECRET_ACCESS_KEY
)

class DataValidator:
    def __init__(self):
        self.errors = []
        self.warnings = []
        self.total_items = 0
        self.valid_items = 0
    
    def validate_item(self, item):
        """Validate a single DynamoDB item"""
        try:
            self.total_items += 1
            
            # Extract values (DynamoDB format: {'S': 'value'}, {'N': '123.45'}, etc.)
            source_id = item.get('source_id', {}).get('S')
            event_ts = item.get('event_ts', {}).get('S')
            
            if not source_id or not event_ts:
                self.errors.append(f"Item {self.total_items}: Missing source_id or event_ts")
                return False
            
            # Verify source_id is esp32-combined
            if source_id != 'esp32-combined':
                self.errors.append(f"Item {self.total_items}: source_id should be 'esp32-combined', got '{source_id}'")
                return False
            
            # Extract numeric values
            pv_power = float(item.get('pv_power', {}).get('N', 0))
            load_power = float(item.get('load_power', {}).get('N', 0))
            
            # Check range validity
            if not (0 <= pv_power <= 150):
                self.warnings.append(f"Item {self.total_items}: pv_power {pv_power:.2f}W outside typical range [0-150]")
            
            if not (10 <= load_power <= 5000):
                self.warnings.append(f"Item {self.total_items}: load_power {load_power:.2f}W outside typical range [10-5000]")
            
            # Check anomaly flags
            load_anomaly = item.get('load_is_anomaly', {}).get('BOOL', False)
            solar_anomaly = item.get('solar_is_anomaly', {}).get('BOOL', False)
            
            # Verify anomaly detection logic
            load_is_anomaly_expected = load_power < 50 or load_power > 3100
            solar_is_anomaly_expected = pv_power < 5 or pv_power > 115
            
            if load_is_anomaly_expected != load_anomaly:
                self.errors.append(
                    f"Item {self.total_items}: Load anomaly mismatch. "
                    f"load_power={load_power:.2f}W, expected_anomaly={load_is_anomaly_expected}, got={load_anomaly}"
                )
                return False
            
            if solar_is_anomaly_expected != solar_anomaly:
                self.errors.append(
                    f"Item {self.total_items}: Solar anomaly mismatch. "
                    f"pv_power={pv_power:.2f}W, expected_anomaly={solar_is_anomaly_expected}, got={solar_anomaly}"
                )
                return False
            
            # Check predictions are present and reasonable
            load_h15 = float(item.get('load_h15_avg', {}).get('N', 0))
            load_h30 = float(item.get('load_h30_avg', {}).get('N', 0))
            solar_h15 = float(item.get('solar_h15_avg', {}).get('N', 0))
            solar_h30 = float(item.get('solar_h30_avg', {}).get('N', 0))
            
            # Predictions should be positive
            if load_h15 < 0 or load_h30 < 0 or solar_h15 < 0 or solar_h30 < 0:
                self.errors.append(
                    f"Item {self.total_items}: Negative predictions detected. "
                    f"load_h15={load_h15}, load_h30={load_h30}, solar_h15={solar_h15}, solar_h30={solar_h30}"
                )
                return False
            
            # Check efficiency metrics
            renewable_util = float(item.get('renewable_utilization', {}).get('N', 0))
            grid_dep = float(item.get('grid_dependency', {}).get('N', 0))
            net_power = float(item.get('net_power', {}).get('N', 0))
            
            # Renewable utilization should be 0-100%
            if not (0 <= renewable_util <= 100):
                self.errors.append(
                    f"Item {self.total_items}: renewable_utilization {renewable_util:.2f}% out of range [0-100]"
                )
                return False
            
            # Grid dependency should be 0-100%
            if not (0 <= grid_dep <= 100):
                self.errors.append(
                    f"Item {self.total_items}: grid_dependency {grid_dep:.2f}% out of range [0-100]"
                )
                return False
            
            # Net power is solar - load (can be negative)
            net_power_expected = pv_power - load_power
            if abs(net_power - net_power_expected) > 0.1:
                self.warnings.append(
                    f"Item {self.total_items}: net_power mismatch. "
                    f"Expected {net_power_expected:.2f}W, got {net_power:.2f}W"
                )
            
            # Check TTL is present and reasonable
            ttl_epoch = int(item.get('ttl_epoch', {}).get('N', 0))
            current_epoch = int(datetime.utcnow().timestamp())
            ttl_days = (ttl_epoch - current_epoch) / (24 * 3600)
            
            if not (80 <= ttl_days <= 92):  # Should be ~90 days
                self.warnings.append(
                    f"Item {self.total_items}: TTL is {ttl_days:.1f} days (expected ~90)"
                )
            
            self.valid_items += 1
            return True
            
        except Exception as e:
            self.errors.append(f"Item {self.total_items}: Exception during validation: {e}")
            return False
    
    def print_report(self):
        """Print validation report"""
        logger.info("=" * 80)
        logger.info("DynamoDB DATA VALIDATION REPORT")
        logger.info("=" * 80)
        logger.info(f"Total items: {self.total_items}")
        logger.info(f"Valid items: {self.valid_items}")
        logger.info(f"Invalid items: {self.total_items - self.valid_items}")
        
        if self.errors:
            logger.error(f"\n❌ ERRORS ({len(self.errors)}):")
            for error in self.errors:
                logger.error(f"  - {error}")
        else:
            logger.info("\n✅ No errors found!")
        
        if self.warnings:
            logger.warning(f"\n⚠️  WARNINGS ({len(self.warnings)}):")
            for warning in self.warnings[:10]:  # Show first 10
                logger.warning(f"  - {warning}")
            if len(self.warnings) > 10:
                logger.warning(f"  ... and {len(self.warnings) - 10} more warnings")
        
        logger.info("=" * 80)
        return len(self.errors) == 0


def verify_dynamodb():
    """Scan and verify all DynamoDB items"""
    try:
        logger.info(f"Connecting to DynamoDB table: {DYNAMODB_TABLE}")
        
        validator = DataValidator()
        
        # Scan entire table
        response = ddb_client.scan(TableName=DYNAMODB_TABLE)
        items = response.get('Items', [])
        
        logger.info(f"Found {len(items)} items in DynamoDB")
        
        # Validate each item
        for item in items:
            validator.validate_item(item)
        
        # Print report
        success = validator.print_report()
        
        if success:
            logger.info("✅ All data is valid!")
            return True
        else:
            logger.error(f"❌ Found {len(validator.errors)} validation errors")
            return False
        
    except Exception as e:
        logger.error(f"Error during verification: {e}")
        return False


if __name__ == '__main__':
    success = verify_dynamodb()
    sys.exit(0 if success else 1)

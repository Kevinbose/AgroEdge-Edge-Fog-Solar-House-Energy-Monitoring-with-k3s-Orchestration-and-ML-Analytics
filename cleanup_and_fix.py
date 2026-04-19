#!/usr/bin/env python3
"""
Cleanup and Fix DynamoDB Data Pipeline

This script:
1. Deletes ALL items from DynamoDB fog-ml-predictions table
2. Removes the duplicate script section from load_historical_data_to_dynamodb.py
3. Verifies the fix with the anomaly detector
4. Provides step-by-step instructions
"""

import boto3
import sys
from pathlib import Path
from datetime import datetime
import logging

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

def delete_all_items():
    """Delete all items from DynamoDB table"""
    logger.info(f"Starting cleanup of {DYNAMODB_TABLE}...")
    
    try:
        # Scan all items
        deleted_count = 0
        last_key = None
        
        while True:
            # Scan with pagination
            scan_kwargs = {
                'TableName': DYNAMODB_TABLE,
                'Limit': 100
            }
            if last_key:
                scan_kwargs['ExclusiveStartKey'] = last_key
            
            response = ddb_client.scan(**scan_kwargs)
            items = response.get('Items', [])
            
            if not items:
                logger.info(f"✅ Scan complete. Total deleted: {deleted_count}")
                break
            
            # Delete each item
            for item in items:
                try:
                    ddb_client.delete_item(
                        TableName=DYNAMODB_TABLE,
                        Key={
                            'source_id': item['source_id'],
                            'event_ts': item['event_ts']
                        }
                    )
                    deleted_count += 1
                except Exception as e:
                    logger.error(f"Error deleting item: {e}")
            
            logger.info(f"  Deleted {len(items)} items (total: {deleted_count})...")
            
            # Check for more items
            if 'LastEvaluatedKey' not in response:
                logger.info(f"✅ Cleanup complete! Deleted {deleted_count} total items")
                break
            
            last_key = response['LastEvaluatedKey']
        
        return deleted_count
        
    except Exception as e:
        logger.error(f"❌ Cleanup failed: {e}")
        return -1

def cleanup_loader_file():
    """Remove duplicate script section from load_historical_data_to_dynamodb.py"""
    loader_file = Path(__file__).parent / 'load_historical_data_to_dynamodb.py'
    
    logger.info(f"Cleaning up {loader_file.name}...")
    
    try:
        with open(loader_file, 'r') as f:
            content = f.read()
        
        # Find the second shebang (start of duplicate)
        first_shebang_idx = content.find('#!/usr/bin/env python3')
        second_shebang_idx = content.find('#!/usr/bin/env python3', first_shebang_idx + 1)
        
        if second_shebang_idx == -1:
            logger.info("  No duplicate script found - file is clean")
            return True
        
        # Find the end of first script (look for the last line of first __main__ section)
        first_main_idx = content.find('if __name__ == \'__main__\':', first_shebang_idx)
        first_main_end = content.find('\n' + '#!/usr/bin/env python3', first_main_idx)
        
        if first_main_end == -1:
            logger.error("  Could not find script boundaries")
            return False
        
        # Keep only the first script
        cleaned_content = content[:first_main_end + 1]  # +1 to include newline
        cleaned_content += '\n'  # Add final newline
        
        # Write cleaned file
        with open(loader_file, 'w') as f:
            f.write(cleaned_content)
        
        logger.info(f"  ✅ Removed duplicate script (was {len(content)} chars, now {len(cleaned_content)} chars)")
        return True
        
    except Exception as e:
        logger.error(f"  ❌ Cleanup failed: {e}")
        return False

def verify_simple_models():
    """Verify simple_models.py works correctly"""
    logger.info("Verifying simple models...")
    
    try:
        sys.path.insert(0, 'ml')
        from simple_models import anomaly_detector
        
        # Test cases
        test_cases = [
            (0.0, 'load', True, 'Zero load should be anomaly'),
            (25.0, 'load', True, '25W load should be anomaly (< 50W)'),
            (100.0, 'load', False, '100W load should be normal'),
            (3000.0, 'load', False, '3000W load should be normal'),
            (3100.0, 'load', True, '3100W load should be anomaly (> 3000W)'),
            (0.0, 'solar', True, '0W solar should be anomaly (< 5W)'),
            (5.0, 'solar', False, '5W solar should be normal (at min threshold)'),
            (50.0, 'solar', False, '50W solar should be normal'),
            (114.99, 'solar', False, '114.99W solar should be normal (< 115W)'),
            (115.0, 'solar', True, '115W solar should be anomaly (>= 115W)'),
        ]
        
        all_passed = True
        for value, sensor_type, expected_anomaly, description in test_cases:
            if sensor_type == 'load':
                result = anomaly_detector.detect_load_anomaly(value)
            else:
                result = anomaly_detector.detect_solar_anomaly(value)
            
            is_anomaly = result['is_anomaly']
            status = '✅' if is_anomaly == expected_anomaly else '❌'
            
            if is_anomaly != expected_anomaly:
                all_passed = False
                logger.error(f"  {status} {description} - GOT {is_anomaly}, EXPECTED {expected_anomaly}")
            else:
                logger.info(f"  {status} {description}")
        
        return all_passed
        
    except Exception as e:
        logger.error(f"  ❌ Verification failed: {e}")
        return False

if __name__ == '__main__':
    logger.info("=" * 70)
    logger.info("FOG ML Pipeline - Cleanup and Fix")
    logger.info("=" * 70)
    
    # Step 1: Verify simple models
    logger.info("\n[STEP 1] Verifying anomaly detector...")
    if not verify_simple_models():
        logger.error("❌ Simple models verification FAILED - fix required")
        sys.exit(1)
    logger.info("✅ Simple models verified\n")
    
    # Step 2: Delete all bad data
    logger.info("[STEP 2] Cleaning DynamoDB...")
    deleted_count = delete_all_items()
    if deleted_count < 0:
        logger.error("❌ DynamoDB cleanup FAILED")
        sys.exit(1)
    logger.info(f"✅ DynamoDB cleaned ({deleted_count} items deleted)\n")
    
    # Step 3: Clean up loader file
    logger.info("[STEP 3] Cleaning loader script...")
    if not cleanup_loader_file():
        logger.error("❌ Loader script cleanup FAILED")
        sys.exit(1)
    logger.info("✅ Loader script cleaned\n")
    
    # Summary
    logger.info("=" * 70)
    logger.info("✅ CLEANUP COMPLETE!")
    logger.info("=" * 70)
    logger.info("\nNext steps:")
    logger.info("1. Run: python load_historical_data_to_dynamodb.py")
    logger.info("2. Run: python verify_dynamodb_data.py")
    logger.info("3. Check for errors or warnings")
    logger.info("=" * 70)

# AWS Configuration Guide

This document lists all TODO markers where you need to fill in your AWS configuration.

## Quick Summary

All AWS-related configuration is marked with `TODO:` comments in the code. Search for "TODO" in each service file to find them.

## Preprocessor Service (`preprocessor/app.py`)

**Purpose:** Writes preprocessed features to DynamoDB

### TODO Markers:

1. **Line ~30**: `self.aws_region`
   ```python
   self.aws_region = os.getenv('AWS_REGION', 'us-east-1')  # TODO: Set your AWS region
   ```

2. **Line ~31**: `self.dynamodb_table_name`
   ```python
   self.dynamodb_table_name = os.getenv('DYNAMODB_TABLE_NAME', 'sensor-features')  # TODO: Set your DynamoDB table name
   ```

3. **Line ~40**: AWS Credentials Configuration
   ```python
   # TODO: Configure AWS credentials via environment variables or IAM role
   # AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY should be set
   ```

### Environment Variables to Set:

```bash
export ENABLE_DYNAMODB=true
export DYNAMODB_TABLE_NAME=your-table-name
export AWS_REGION=us-east-1
export AWS_ACCESS_KEY_ID=your_key
export AWS_SECRET_ACCESS_KEY=your_secret
```

### DynamoDB Table Schema:

- **Table Name**: `sensor-features` (or your custom name)
- **Partition Key**: `timestamp` (String)
- **Attributes**:
  - `features` (Number Set) - Normalized feature vector
  - `raw_values` (Map) - Original sensor values

---

## ML Inference Service (`ml-inference/app.py`)

**Purpose:** Optionally invokes AWS Lambda or SageMaker for ML predictions

### TODO Markers:

1. **Line ~20**: `self.aws_region`
   ```python
   self.aws_region = os.getenv('AWS_REGION', 'us-east-1')  # TODO: Set your AWS region
   ```

2. **Line ~22**: `self.lambda_function_name`
   ```python
   self.lambda_function_name = os.getenv('LAMBDA_FUNCTION_NAME', 'ml-inference')  # TODO: Set your Lambda function name
   ```

3. **Line ~23**: `self.sagemaker_endpoint_name`
   ```python
   self.sagemaker_endpoint_name = os.getenv('SAGEMAKER_ENDPOINT_NAME', 'ml-endpoint')  # TODO: Set your SageMaker endpoint name
   ```

4. **Line ~30**: AWS Credentials Configuration
   ```python
   # TODO: Configure AWS credentials via environment variables or IAM role
   ```

### Environment Variables to Set:

```bash
# For Lambda
export ENABLE_LAMBDA=true
export LAMBDA_FUNCTION_NAME=your-lambda-function-name

# For SageMaker
export ENABLE_SAGEMAKER=true
export SAGEMAKER_ENDPOINT_NAME=your-endpoint-name

export AWS_REGION=us-east-1
export AWS_ACCESS_KEY_ID=your_key
export AWS_SECRET_ACCESS_KEY=your_secret
```

### Lambda Function Requirements:

- **Input Format**: JSON with `features` array and `timestamp`
- **Output Format**: JSON with `anomaly_score`, `is_anomaly`, `predicted_power`, `confidence`

### SageMaker Endpoint Requirements:

- **Input Format**: JSON with `features` array
- **Output Format**: JSON with prediction results

---

## Cloud Forwarder Service (`cloud-forwarder/app.py`)

**Purpose:** Publishes to AWS IoT Core and stores data in S3

### TODO Markers:

1. **Line ~15**: `self.aws_region`
   ```python
   self.aws_region = os.getenv('AWS_REGION', 'us-east-1')  # TODO: Set your AWS region
   ```

2. **Line ~16**: `self.s3_bucket_name`
   ```python
   self.s3_bucket_name = os.getenv('S3_BUCKET_NAME', 'sensor-data-bucket')  # TODO: Set your S3 bucket name
   ```

3. **Line ~17**: `self.iot_endpoint`
   ```python
   self.iot_endpoint = os.getenv('AWS_IOT_ENDPOINT', '')  # TODO: Set your AWS IoT Core endpoint
   ```

4. **Line ~18**: `self.iot_topic`
   ```python
   self.iot_topic = os.getenv('AWS_IOT_TOPIC', 'sensors/data')  # TODO: Set your IoT topic
   ```

5. **Line ~40**: AWS Credentials and IoT Certificates
   ```python
   # TODO: Configure AWS credentials and IoT certificates
   # For IoT Core, you'll need:
   # - AWS_ACCESS_KEY_ID
   # - AWS_SECRET_ACCESS_KEY
   # - IoT device certificates (if using mutual TLS)
   ```

### Environment Variables to Set:

```bash
# IoT Core
export ENABLE_IOT_CORE=true
export AWS_IOT_ENDPOINT=your-endpoint.iot.us-east-1.amazonaws.com
export AWS_IOT_TOPIC=sensors/data

# S3
export ENABLE_S3=true
export S3_BUCKET_NAME=your-bucket-name

export AWS_REGION=us-east-1
export AWS_ACCESS_KEY_ID=your_key
export AWS_SECRET_ACCESS_KEY=your_secret
```

### AWS IoT Core Setup:

1. **Create IoT Thing:**
   - Go to AWS IoT Core Console
   - Create a thing (e.g., `fog-layer-device`)
   - Download certificates and keys

2. **Get Endpoint:**
   - In IoT Core Console, go to Settings
   - Copy the Device data endpoint (e.g., `xxxxx-ats.iot.us-east-1.amazonaws.com`)

3. **Create Policy:**
   - Allow `iot:Publish` on topic `sensors/data`
   - Attach policy to your thing

4. **If using mutual TLS:**
   - Mount certificates in Docker container
   - Configure `iot_data_client` with certificate paths

### S3 Bucket Setup:

1. **Create Bucket:**
   - Create S3 bucket in your region
   - Set appropriate permissions

2. **IAM Permissions:**
   - Allow `s3:PutObject` on your bucket
   - Allow `s3:PutObjectAcl` (if needed)

---

## How to Find All TODO Markers

### Using grep:

```bash
# Find all TODO markers
grep -r "TODO" services/

# Find TODO markers in specific service
grep -n "TODO" services/preprocessor/app.py
grep -n "TODO" services/ml-inference/app.py
grep -n "TODO" services/cloud-forwarder/app.py
```

### Using VS Code:

1. Press `Cmd+Shift+F` (Mac) or `Ctrl+Shift+F` (Windows/Linux)
2. Search for: `TODO`
3. Filter to: `services/`

---

## Testing Without AWS

You can test all services locally without AWS by disabling AWS features:

```bash
# Preprocessor
export ENABLE_DYNAMODB=false

# ML Inference
export ENABLE_LAMBDA=false
export ENABLE_SAGEMAKER=false

# Cloud Forwarder
export ENABLE_IOT_CORE=false
export ENABLE_S3=false
export ENABLE_LOCAL_LOG=true  # This will still log locally
```

---

## AWS Resources Checklist

Before deploying, ensure you have:

- [ ] AWS Account with appropriate permissions
- [ ] AWS Access Key ID and Secret Access Key (or IAM role)
- [ ] DynamoDB table created (if using Preprocessor)
- [ ] S3 bucket created (if using Cloud Forwarder)
- [ ] AWS IoT Core thing and endpoint (if using Cloud Forwarder)
- [ ] Lambda function deployed (if using ML Inference with Lambda)
- [ ] SageMaker endpoint deployed (if using ML Inference with SageMaker)
- [ ] IAM roles/policies configured for all services

---

## Security Best Practices

1. **Never commit AWS credentials to git**
   - Use environment variables or IAM roles
   - Use Kubernetes secrets for sensitive data

2. **Use IAM Roles (Recommended)**
   - Create IAM roles for each service
   - Attach minimal required permissions
   - Use role assumption in Kubernetes

3. **Rotate Credentials Regularly**
   - Set up credential rotation
   - Monitor access logs

4. **Use Least Privilege**
   - Only grant necessary permissions
   - Review IAM policies regularly

---

**End of AWS Configuration Guide**


# Multi-stage build for ML Inference service
FROM python:3.11-slim as base

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY services/ml-inference/requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY services/ml-inference/app.py .

# Copy simple ML models (stateless threshold-based models)
RUN mkdir -p /app/ml
COPY ml/simple_models.py /app/ml/

# Expose port
EXPOSE 5002

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import requests; requests.get('http://localhost:5002/health')" || exit 1

# Run application
CMD ["gunicorn", "--bind", "0.0.0.0:5002", "--timeout", "120", "--workers", "1", "app:app"]

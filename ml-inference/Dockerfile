FROM python:3.11-slim

WORKDIR /app

# Install dependencies
RUN pip install --no-cache-dir flask paho-mqtt numpy scipy gunicorn requests

# Copy simple models (NEW - no pickle files!)
COPY simple_models.py .

# Copy application code
COPY app.py .

# Expose port
EXPOSE 5002

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import requests; requests.get('http://localhost:5002/health')" || exit 1

# Run with gunicorn
CMD ["gunicorn", "--bind", "0.0.0.0:5002", "--timeout", "120", "--workers", "1", "app:app"]

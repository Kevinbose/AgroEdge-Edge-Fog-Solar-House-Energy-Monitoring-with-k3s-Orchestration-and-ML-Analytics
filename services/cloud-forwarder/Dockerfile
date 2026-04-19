FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Create data directory for local logging
RUN mkdir -p /app/data

# Copy application code
COPY app.py .

# Expose port
EXPOSE 5004

# Run application
CMD ["python", "app.py"]

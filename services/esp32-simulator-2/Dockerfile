FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY simulator.py .
COPY dataset.csv /app/dataset.csv

# Use bundled 100-row sample by default
ENV DATASET_PATH=/app/dataset.csv
ENV SIM_ROWS=100

# Run simulator
CMD ["python", "-u", "simulator.py"]

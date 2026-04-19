#!/bin/bash

# Build script for all Docker images

set -e

echo "Building all Docker images for fog layer services..."

# ESP32 Simulators
echo "Building ESP32 Simulator 1..."
cd esp32-simulator-1
docker build -t esp32-simulator-1:latest .
cd ..

echo "Building ESP32 Simulator 2..."
cd esp32-simulator-2
docker build -t esp32-simulator-2:latest .
cd ..

# Microservices
echo "Building Data Collector..."
cd data-collector
docker build -t data-collector:latest .
cd ..

echo "Building Preprocessor..."
cd preprocessor
docker build -t preprocessor:latest .
cd ..

echo "Building ML Inference..."
cd ml-inference
docker build -t ml-inference:latest .
cd ..

echo "Building Alert Manager..."
cd alert-manager
docker build -t alert-manager:latest .
cd ..

echo "Building Cloud Forwarder..."
cd cloud-forwarder
docker build -t cloud-forwarder:latest .
cd ..

echo ""
echo "✅ All images built successfully!"
echo ""
echo "Available images:"
docker images | grep -E "(esp32-simulator|data-collector|preprocessor|ml-inference|alert-manager|cloud-forwarder)"

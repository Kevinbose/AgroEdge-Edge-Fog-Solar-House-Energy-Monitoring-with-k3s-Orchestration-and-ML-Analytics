#!/bin/bash
# ESP32 MQTT Verification Script
# Run this to verify both ESP32 boards are publishing data

echo "=========================================="
echo "  FOG PROJECT - ESP32 MQTT VERIFICATION"
echo "=========================================="
echo ""

# Check if mosquitto-clients is installed
if ! command -v mosquitto_sub &> /dev/null; then
    echo "❌ mosquitto-clients not found"
    echo "   Install: apt-get install mosquitto-clients (Linux)"
    echo "   Or:      brew install mosquitto (Mac)"
    echo "   Or:      Download from: https://mosquitto.org/download/"
    exit 1
fi

echo "📡 MQTT Server: 192.168.29.55:1883"
echo ""
echo "Listening for ESP32 messages (press Ctrl+C to stop)..."
echo ""
echo "Expected messages:"
echo "  - sensors/esp32-1/pv_power     (every 60 seconds)"
echo "  - sensors/esp32-2/load_power   (every 120 seconds)"
echo ""
echo "=========================================="
echo ""

# Subscribe to all sensor topics with timeout for first message
timeout 300 mosquitto_sub -h 192.168.29.55 -p 1883 -t "sensors/#" -v

echo ""
echo "=========================================="

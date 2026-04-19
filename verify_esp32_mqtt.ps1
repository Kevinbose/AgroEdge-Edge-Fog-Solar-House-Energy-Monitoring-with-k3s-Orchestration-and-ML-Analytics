# PowerShell ESP32 MQTT Verification Script
# Run this on Windows to verify ESP32 boards are publishing

Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "  FOG PROJECT - ESP32 MQTT VERIFICATION" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""

# Check if mosquitto is available
$mosquittoPath = "C:\Program Files\mosquitto\mosquitto_sub.exe"
if (-not (Test-Path $mosquittoPath)) {
    $mosquittoPath = "C:\Program Files (x86)\mosquitto\mosquitto_sub.exe"
}

if (-not (Test-Path $mosquittoPath)) {
    Write-Host "❌ mosquitto not found at: C:\Program Files\mosquitto\" -ForegroundColor Red
    Write-Host ""
    Write-Host "Install steps:" -ForegroundColor Yellow
    Write-Host "1. Download from: https://mosquitto.org/download/" -ForegroundColor Yellow
    Write-Host "2. Install to: C:\Program Files\mosquitto" -ForegroundColor Yellow
    Write-Host "3. Add to PATH or use full path" -ForegroundColor Yellow
    exit 1
}

Write-Host "📡 MQTT Server: 192.168.29.55:1883" -ForegroundColor Green
Write-Host ""
Write-Host "Listening for ESP32 messages (press Ctrl+C to stop)..." -ForegroundColor Yellow
Write-Host ""
Write-Host "Expected messages:" -ForegroundColor Cyan
Write-Host "  - sensors/esp32-1/pv_power     (every 60 seconds)" -ForegroundColor Cyan
Write-Host "  - sensors/esp32-2/load_power   (every 120 seconds)" -ForegroundColor Cyan
Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""

# Subscribe to all sensor topics
& $mosquittoPath -h 192.168.29.55 -p 1883 -t "sensors/#" -v

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan

#!/usr/bin/env pwsh
<#
.SYNOPSIS
Gracefully pause all FOG system pods without deleting them or any data.

.DESCRIPTION
This script scales down all FOG deployments to 0 replicas.
Data in DynamoDB, S3, and persistent volumes NOT deleted.
When you restart, simply run deploy-k3s.sh again to bring everything back.

.EXAMPLE
.\pause-fog-system.ps1
#>

$ErrorActionPreference = "Stop"

$namespace = "fog-system"

Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "  FOG System - Safe Pause (All Pods Stop)" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "WARNING: This will pause all FOG pods." -ForegroundColor Yellow
Write-Host "  - No data will be deleted" -ForegroundColor Yellow
Write-Host "  - DynamoDB data preserved" -ForegroundColor Yellow
Write-Host "  - S3 data preserved" -ForegroundColor Yellow
Write-Host "  - MQTT messages not persisted" -ForegroundColor Yellow
Write-Host ""
Write-Host "After closing Docker Desktop and restarting:" -ForegroundColor Cyan
Write-Host "  1. Restart Docker Desktop" -ForegroundColor Cyan
Write-Host "  2. Run: .\\deploy-k3s.sh" -ForegroundColor Cyan
Write-Host "  3. All pods will restart with same configuration" -ForegroundColor Cyan
Write-Host ""
$confirm = Read-Host "Continue? (yes/no)"

if ($confirm -ne "yes") {
    Write-Host "Cancelled" -ForegroundColor Yellow
    exit 0
}

Write-Host ""
Write-Host "Scaling down deployments..." -ForegroundColor Yellow

$deployments = @(
    "mosquitto",
    "data-collector",
    "preprocessor",
    "cloud-forwarder",
    "ml-inference"
)

foreach ($deployment in $deployments) {
    Write-Host "  - Scaling $deployment to 0 replicas..."
    kubectl scale deployment $deployment -n $namespace --replicas=0
    Start-Sleep -Seconds 1
}

Write-Host ""
Write-Host "Waiting for pods to stop..." -ForegroundColor Yellow
Start-Sleep -Seconds 5

Write-Host ""
Write-Host "Current pod status:" -ForegroundColor Cyan
kubectl get pods -n $namespace

Write-Host ""
Write-Host "✓ All FOG pods paused successfully" -ForegroundColor Green
Write-Host "✓ All data preserved" -ForegroundColor Green
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Green
Write-Host "  1. Close Docker Desktop safely" -ForegroundColor Green
Write-Host "  2. Shut down your laptop" -ForegroundColor Green
Write-Host "  3. Later: Restart Docker Desktop" -ForegroundColor Green
Write-Host "  4. Then run: .\\deploy-k3s.sh" -ForegroundColor Green

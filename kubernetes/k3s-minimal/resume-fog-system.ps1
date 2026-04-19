#!/usr/bin/env pwsh
<#
.SYNOPSIS
Resume all FOG system pods after restart.

.DESCRIPTION
Scale all FOG deployments back to 1 replica.
Use this after restarting Docker Desktop to bring pods back online.

.EXAMPLE
.\resume-fog-system.ps1
#>

$ErrorActionPreference = "Stop"

$namespace = "fog-system"

Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "  FOG System - Resume Pods" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""

Write-Host "Scaling up deployments..." -ForegroundColor Yellow

$deployments = @(
    "mosquitto",
    "data-collector",
    "preprocessor",
    "cloud-forwarder",
    "ml-inference"
)

foreach ($deployment in $deployments) {
    Write-Host "  - Scaling $deployment to 1 replica..."
    kubectl scale deployment $deployment -n $namespace --replicas=1
    Start-Sleep -Seconds 1
}

Write-Host ""
Write-Host "Waiting for pods to start..." -ForegroundColor Yellow
Start-Sleep -Seconds 10

Write-Host ""
Write-Host "Checking pod status..." -ForegroundColor Cyan
kubectl get pods -n $namespace
Write-Host ""

Write-Host "Waiting for pods to be ready..." -ForegroundColor Yellow
kubectl wait --for=condition=ready pod --all -n $namespace --timeout=60s || Write-Host "Some pods may still be starting"

Write-Host ""
Write-Host "Current pod status:" -ForegroundColor Cyan
kubectl get pods -n $namespace

Write-Host ""
Write-Host "✓ FOG pods resumed" -ForegroundColor Green

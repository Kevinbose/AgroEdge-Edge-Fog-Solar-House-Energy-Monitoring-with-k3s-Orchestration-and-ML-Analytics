# Safe Shutdown & Restart Guide

## Scenario: You want to close Docker Desktop and shut down your laptop

### Option 1: Quick Pause (Recommended for Short Breaks)

Use this if you're just stepping away and will come back soon.

```powershell
# From kubernetes/k3s-minimal/ folder:
.\pause-fog-system.ps1
```

This command:
- Scales all pods down to 0 replicas (graceful stop)
- Does NOT delete any data
- Does NOT delete k3s cluster
- Pods are paused but not terminated

Then:
1. Close Docker Desktop
2. Shut down laptop
3. Later: Restart Docker Desktop
4. Run `.\resume-fog-system.ps1` to bring pods back online

**Data Safety:**
- ✅ DynamoDB data: PRESERVED
- ✅ S3 uploads: PRESERVED
- ✅ Docker images: PRESERVED
- ✅ k3s cluster state: PRESERVED
- ✅ ConfigMaps: PRESERVED
- ⚠️ MQTT broker state: Not persisted (new messages only)

### Option 2: Full Clean Restart (For Major Changes)

Use this if you want to completely restart the entire system.

```powershell
# From kubernetes/k3s-minimal/ folder:
.\delete-k3s.sh         # Delete all pods and namespace
.\deploy-k3s.sh         # Rebuild images and deploy fresh
```

This command:
- Deletes all FOG pods and namespace
- Does NOT delete external data (DynamoDB, S3)
- Rebuilds Docker images
- Redeploys everything fresh

**Data Safety:**
- ✅ DynamoDB data: PRESERVED
- ✅ S3 uploads: PRESERVED
- ✅ ConfigMaps: Redeployed from YAML files
- ❌ Running pod state: Cleared

---

## Step-by-Step: Safe Shutdown for Laptop

### Before shutting down:

1. **Option 1a: Pause Everything (Quick - 30 seconds)**
   ```powershell
   cd .\kubernetes\k3s-minimal\
   .\pause-fog-system.ps1
   ```

   Wait for confirmation message, then:

2. **Option 1b: Wait for pods to stop**
   ```powershell
   kubectl get pods -n fog-system
   ```
   All should show 0/1 or Terminating

3. **Close Docker Desktop**
   - Right-click Docker icon in taskbar
   - Click "Quit Docker Desktop"

4. **Wait for shutdown** (~10 seconds)

5. **Shut down laptop** normally

---

## Step-by-Step: Safe Restart After Shutdown

### When you restart:

1. **Start Docker Desktop**
   - Click Docker icon in taskbar or search "Docker Desktop"
   - Wait for it to fully load (check taskbar icon is steady)

2. **Verify k3s is running** (wait 1-2 minutes)
   ```powershell
   kubectl cluster-info
   ```
   If error: k3s is still starting, wait more

3. **Bring pods back online**
   ```powershell
   cd .\kubernetes\k3s-minimal\
   .\resume-fog-system.ps1
   ```

4. **Check pod status**
   ```powershell
   kubectl get pods -n fog-system
   ```
   All should show 1/1 Running

5. **Verify connectivity** (wait 30 seconds for startup)
   ```powershell
   .\status.sh
   ```

---

## What Gets Preserved?

| Component | Pause | Delete |
|-----------|-------|--------|
| Pod definitions (Deployments) | ✅ YES | ❌ NO |
| ConfigMaps | ✅ YES | ❌ NO |
| Docker images | ✅ YES | ❌ NO |
| DynamoDB data | ✅ YES | ✅ YES |
| S3 uploads | ✅ YES | ✅ YES |
| k3s cluster | ✅ YES | ❌ NO |
| MQTT messages | ❌ NO | ❌ NO |
| Pod logs | ✅ (until scale down) | ❌ NO |

---

## Troubleshooting

### Issue: kubectl not found after Docker restart
**Solution:** Docker Desktop can take 1-2 minutes to fully start. Wait and try again.

### Issue: Pods not restarting properly
**Solution:** Run fresh deploy
```powershell
.\deploy-k3s.sh
```

### Issue: Data missing from DynamoDB
**Solution:** Data is safe in AWS. Check AWS Console → DynamoDB → fog-ml-predictions

### Issue: DynamoDB writes not working after restart
**Solution:** Verify AWS credentials are still set in pod env vars:
```powershell
kubectl get configmap cloud-forwarder-config -n fog-system -o yaml
```

---

## Quick Reference Commands

```powershell
# Check all pod status
kubectl get pods -n fog-system

# Check specific pod logs
kubectl logs -n fog-system deployment/data-collector

# Manually scale a deployment
kubectl scale deployment data-collector -n fog-system --replicas=1

# Check k3s cluster
kubectl cluster-info

# View all resources
kubectl get all -n fog-system
```

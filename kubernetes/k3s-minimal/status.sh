#!/bin/bash
# View k3s deployment status

NAMESPACE="fog-system"

echo "=== Pods ==="
kubectl get pods -n ${NAMESPACE} -o wide

echo ""
echo "=== Services ==="
kubectl get svc -n ${NAMESPACE}

echo ""
echo "=== ConfigMaps ==="
kubectl get configmap -n ${NAMESPACE}

echo ""
echo "=== Recent Events ==="
kubectl get events -n ${NAMESPACE} --sort-by='.lastTimestamp' | tail -10

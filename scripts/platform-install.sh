#!/usr/bin/env bash
# 컨트롤 노드에서 실행한다. 플랫폼 구성요소를 버전 고정으로 설치한다(다시 실행해도 된다).
set -euo pipefail
cd "$(dirname "$0")/../config/platform"
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts >/dev/null
helm repo add kedacore https://kedacore.github.io/charts >/dev/null
helm repo add cnpg https://cloudnative-pg.github.io/charts >/dev/null
helm repo add metrics-server https://kubernetes-sigs.github.io/metrics-server/ >/dev/null
helm repo update >/dev/null

# 스토리지: CKS에 StorageClass가 없어 노드 디스크를 쓰는 local-path를 둔다(새 볼륨을 만들지 않아 한도에 안 걸린다).
kubectl apply -f https://raw.githubusercontent.com/rancher/local-path-provisioner/v0.0.38/deploy/local-path-storage.yaml
kubectl annotate sc local-path storageclass.kubernetes.io/is-default-class=true --overwrite

helm upgrade --install metrics-server metrics-server/metrics-server --version 3.14.0 -n kube-system -f values-metrics-server.yaml
helm upgrade --install kps prometheus-community/kube-prometheus-stack --version 96.2.0 -n monitoring --create-namespace -f values-kube-prometheus-stack.yaml --wait --timeout 10m
helm upgrade --install keda kedacore/keda --version 2.18.3 -n keda --create-namespace -f values-keda.yaml --wait
helm upgrade --install cnpg cnpg/cloudnative-pg --version 0.30.0 -n cnpg-system --create-namespace -f values-cnpg.yaml --wait

kubectl create namespace judge --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f valkey.yaml
kubectl apply -f postgres.yaml
kubectl apply -f db-backup.yaml
kubectl -n judge rollout status statefulset/valkey --timeout=180s
kubectl -n judge wait --for=condition=Ready cluster/judge-db --timeout=300s
kubectl apply -f dashboard-judge.yaml

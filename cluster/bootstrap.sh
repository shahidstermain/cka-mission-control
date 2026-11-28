#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CLUSTER_NAME="cka"
CONTEXT_NAME="kind-${CLUSTER_NAME}"
WORKSPACE_DIR="${HOME}/.cka-mission-control/workspace"

echo "=== K8s Mission Control: Cluster Bootstrap ==="

for tool in podman kind kubectl helm; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    echo "ERROR: '$tool' is not installed. Run: brew install $tool"
    exit 1
  fi
done

mkdir -p "$WORKSPACE_DIR"

# Ensure Podman machine exists and is running (rootful required for multi-node kind)
if ! podman machine list --format "{{.Name}}" | grep -q .; then
  echo "-> Initializing rootful Podman machine (4 CPU, 6GB RAM, 30GB disk)..."
  podman machine init --cpus 4 --memory 6144 --disk-size 30 --rootful
fi

if ! podman machine list --format "{{.Running}}" | grep -qi "true"; then
  echo "-> Starting Podman machine..."
  podman machine start
fi

export KIND_EXPERIMENTAL_PROVIDER=podman

if kind get clusters 2>/dev/null | grep -qx "$CLUSTER_NAME"; then
  echo "-> Kind cluster '$CLUSTER_NAME' already exists. Ensuring nodes are running..."
  for node in cka-control-plane cka-worker cka-worker2; do
    podman start "$node" >/dev/null 2>&1 || true
  done
else
  echo "-> Creating 3-node Kind cluster '$CLUSTER_NAME'..."
  kind create cluster --name "$CLUSTER_NAME" --config "${SCRIPT_DIR}/kind-config.yaml"
fi

kubectl config use-context "$CONTEXT_NAME" >/dev/null
kubectl config set-context "$CONTEXT_NAME" --namespace=default >/dev/null

# Secondary context ('cka-restricted') so multi-context CKA habits can be practiced
CLUSTER_SERVER=$(kubectl config view -o jsonpath="{.clusters[?(@.name=='${CONTEXT_NAME}')].cluster.server}")
kubectl config set-credentials cka-readonly --token="cka-readonly-demo-token" >/dev/null
kubectl config set-context cka-restricted --cluster="$CONTEXT_NAME" --user=cka-readonly --namespace=default >/dev/null
kubectl config use-context "$CONTEXT_NAME" >/dev/null

# Install Calico CNI if not present
if ! kubectl --context "$CONTEXT_NAME" -n kube-system get daemonset calico-node >/dev/null 2>&1; then
  echo "-> Installing Calico CNI (enables real NetworkPolicy enforcement)..."
  kubectl --context "$CONTEXT_NAME" apply -f https://raw.githubusercontent.com/projectcalico/calico/v3.28.2/manifests/calico.yaml
fi

# Install Metrics Server if not present
if ! kubectl --context "$CONTEXT_NAME" -n kube-system get deployment metrics-server >/dev/null 2>&1; then
  echo "-> Installing Metrics Server (enables kubectl top & HPA)..."
  kubectl --context "$CONTEXT_NAME" apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
  kubectl --context "$CONTEXT_NAME" -n kube-system patch deployment metrics-server \
    --type='json' \
    -p='[{"op":"add","path":"/spec/template/spec/containers/0/args/-","value":"--kubelet-insecure-tls"}]'
fi

# Install Gateway API CRDs (standard channel) for CKA Gateway API labs
if ! kubectl --context "$CONTEXT_NAME" get crd gateways.gateway.networking.k8s.io >/dev/null 2>&1; then
  echo "-> Installing Kubernetes Gateway API CRDs..."
  kubectl --context "$CONTEXT_NAME" apply -f https://github.com/kubernetes-sigs/gateway-api/releases/download/v1.2.1/standard-install.yaml
fi

echo "-> Waiting for all 3 nodes to become Ready..."
kubectl --context "$CONTEXT_NAME" wait --for=condition=Ready nodes --all --timeout=240s

# Copy etcdctl & etcdutl from distroless etcd image onto cka-control-plane /usr/local/bin
echo "-> Installing etcdctl & etcdutl onto cka-control-plane..."
podman exec cka-control-plane sh -c '
  mkdir -p /var/backups/etcd
  ID=$(crictl ps --name etcd -q | head -1)
  if [ -n "$ID" ]; then
    R="/run/containerd/io.containerd.runtime.v2.task/k8s.io/${ID}/rootfs/usr/local/bin"
    cp "$R/etcdctl" "$R/etcdutl" /usr/local/bin/
    chmod +x /usr/local/bin/etcdctl /usr/local/bin/etcdutl
  fi
'

echo "=== Cluster '$CLUSTER_NAME' is READY (Workspace: $WORKSPACE_DIR, Server: $CLUSTER_SERVER) ==="
kubectl --context "$CONTEXT_NAME" get nodes -o wide

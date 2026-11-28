# Chapter 8: Networking — Services, DNS, Ingress, Gateway API & Extensions

## Why Services and routing layers exist

Pods get temporary IP addresses that change every time a Deployment replaces or scales them. Hardcoding Pod IPs breaks immediately. Kubernetes solves this in layers:

1. **CNI plugin (Calico)**: gives every Pod a cluster-routable IP and enforces `NetworkPolicy`.
2. **`Service` & `Endpoints`**: provides one stable virtual IP (`ClusterIP`) and load-balances across Ready Pods matching `spec.selector`.
3. **CoreDNS**: resolves `<service>.<namespace>.svc.cluster.local` to the Service's `ClusterIP`.
4. **Ingress & Gateway API**: expose HTTP/HTTPS paths and hostnames cleanly at Layer 7.
5. **CRDs & Node Extensions (CRI/CNI/CSI)**: extend the API server and node runtime.

## How a request finds a Pod

```mermaid
flowchart LR
    C[Client Pod] -->|1. DNS lookup<br/>api.ns.svc.cluster.local| DNS[CoreDNS<br/>kube-system]
    C -->|2. HTTP request to ClusterIP| SVC[Service<br/>selector: app=api]
    SVC -->|3. forwards via Endpoints| P1[Ready Pod 1]
    SVC -->|load-balanced| P2[Ready Pod 2]
```

And at Layer 7 with the modern **Gateway API** (`gateway.networking.k8s.io/v1`):

```mermaid
flowchart LR
    GC[GatewayClass<br/>cluster-scoped controller] <-- references --- GW[Gateway<br/>HTTP listener :80]
    HR[HTTPRoute<br/>path /v1] -->|parentRefs| GW
    HR -->|backendRefs| SVC[Service: telemetry-svc :80]
```

### Key mental model checks

- **0 Endpoints = broken selector or unready Pods**: a Service creates an `Endpoints` object automatically, listing only Pods that match `spec.selector` **and** pass readiness probes. Always check `kubectl get endpoints <svc> -n <ns>`.
- **`port` vs `targetPort`**: `port` is what callers connect to on the Service; `targetPort` is the container port on the Pod.
- **CoreDNS in `kube-system`**: if cross-namespace FQDN lookups fail across the cluster, check `kubectl -n kube-system get deploy coredns` and `kubectl -n kube-system get endpoints kube-dns`.
- **Gateway API vs Ingress**: Ingress puts host/path rules in one object (`spec.ingressClassName`); Gateway API splits infrastructure (`GatewayClass` + `Gateway`) from application routing (`HTTPRoute`).
- **CRDs & CRI**: a `CustomResourceDefinition` registers a new API kind (`kubectl apply` + `kubectl get <plural>`); node runtime wiring lives in `/var/lib/kubelet/config.yaml` (`containerRuntimeEndpoint`) and `/etc/cni/net.d/`.

## Commands that matter

```bash
# Inspect Service wiring and DNS
kubectl -n lab-08-dns get svc,endpoints
kubectl -n lab-08-dns run probe --rm -it --image=curlimages/curl:8.7.1 --restart=Never -- \
  curl -fsS http://api-backend-svc.lab-08-dns.svc.cluster.local

# Inspect Gateway API resources and CRDs
kubectl get gatewayclass
kubectl -n lab-08-gw get gateway,httproute
kubectl get crd
```

## You're ready when you can...

- [ ] Trace traffic from CoreDNS -> Service -> Endpoints -> Pod and identify why a Service has `<none>` endpoints.
- [ ] Write an `Ingress` (`networking.k8s.io/v1`) and a Gateway API stack (`GatewayClass`, `Gateway`, `HTTPRoute`).
- [ ] Verify service-to-service connectivity across namespaces using a temporary curl probe Pod.
- [ ] Author a `CustomResourceDefinition` and inspect CRI/CNI configuration on cluster nodes.

## Next in Chapter 8

1. **Check understanding**: `cka quiz 8`
2. **Practice labs**: `08-service-coredns`, `08-ingress-routing`, `08-gateway-api`, `08-crd-cni-inspect`
3. **Chapter checkpoint exam**: `cka start 08-checkpoint-networking`

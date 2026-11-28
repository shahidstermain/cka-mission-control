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

### Service types and selectorless Services

- **ClusterIP** (default): a virtual IP reachable only inside the cluster.
- **NodePort**: ClusterIP plus the same port (30000-32767) opened on every node's IP. Pin it with
  `spec.ports[].nodePort`, or the API server picks a free one.
- **LoadBalancer**: NodePort plus an external load balancer provisioned by a cloud controller (it stays `<pending>`
  on bare clusters like Kind).
- **ExternalName**: a DNS CNAME to an outside hostname, with no proxying.
- **No selector**: the EndpointSlice controller leaves the Service alone and you write its backends yourself, as an
  `Endpoints` object with the same name (mirrored into an EndpointSlice) or an `EndpointSlice` labelled
  `kubernetes.io/service-name: <service>`. This gives an external database a stable in-cluster DNS name.
- **Egress policies include DNS**: once a NetworkPolicy with `policyTypes: [Egress]` selects a Pod, every
  destination must be allowed explicitly, including UDP/TCP 53 to CoreDNS in `kube-system`. Policies see the Pod IP
  and port *after* Service translation, so allow the backend Pods, not the ClusterIP.

## Under the hood: network namespaces, CNI & DNS

```mermaid
flowchart LR
    subgraph Node
      P1[Pod netns<br/>eth0 10.244.1.5] ---|veth pair| HOST[host netns<br/>routes + iptables/nftables]
      P2[Pod netns<br/>eth0 10.244.1.6] ---|veth pair| HOST
    end
    HOST -->|CNI routing / tunnel| OTHER[Pods on other nodes]
```

- **Each Pod is a Linux network namespace**: its own interfaces, routes and iptables, shared by all containers in the
  Pod (which is why they reach each other on `localhost`). A *pause* container holds the namespace open.
- **CNI** is the contract between the container runtime and the network plugin. When a Pod sandbox starts, the
  runtime runs the plugin binary from `/opt/cni/bin/` with the config in `/etc/cni/net.d/`. The plugin creates a
  veth pair (one end in the Pod, one on the host), assigns an IP from the node's Pod CIDR (IPAM) and programs routes
  so every Pod can reach every other Pod without NAT. Calico also enforces NetworkPolicy.
- **kube-proxy** runs on every node (a DaemonSet) and turns Services into packet rules (iptables, nftables or IPVS):
  traffic to a ClusterIP or NodePort is translated to a ready backend's Pod IP. If kube-proxy is down on a node, that
  node's Service rules stop updating.
- **CoreDNS** answers `<svc>.<ns>.svc.cluster.local` (and `<pod-ip-dashed>.<ns>.pod.cluster.local`). Its config is the
  `coredns` ConfigMap (the *Corefile*). The kubelet writes each Pod's `/etc/resolv.conf` with the cluster DNS Service
  IP, search domains (`<ns>.svc.cluster.local svc.cluster.local cluster.local`) and `ndots:5`, which is why a short
  name like `api` resolves inside the Pod's own namespace.

```bash
kubectl -n kube-system get ds kube-proxy; kubectl -n kube-system get cm coredns -o yaml
kubectl run dns --rm -it --image=busybox:1.36 --restart=Never -- cat /etc/resolv.conf
podman exec cka-worker sh -c 'ls /etc/cni/net.d /opt/cni/bin; ip route'
```

### Extending the API: CRDs & operators

A CRD only teaches the API server a new type; nothing happens to the objects until a **controller** acts on them. An
**operator** is a CRD plus a controller (usually a Deployment) that watches the custom objects, makes the world
match (creates ConfigMaps, StatefulSets, cloud resources) and writes progress into `status`. Enable
`subresources.status` on the CRD version so `spec` (the user's intent) and `status` (the controller's report) are
written separately, and grant the controller RBAC on the custom group: `beacons` for reading and `beacons/status` for
reporting.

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
- [ ] Expose an app on a fixed NodePort, back a selectorless Service by hand, and fence Pods with an egress policy that still allows DNS.
- [ ] Explain how a Pod's network namespace, the CNI plugin, kube-proxy and CoreDNS fit together.
- [ ] Install a CRD and the RBAC an operator needs, and confirm it reconciles a custom object.

## Next in Chapter 8

1. **Spaced review**: `cka review 8` (3 questions from Chapters 1-7)
2. **Practice labs, in order, each followed by its micro-check** (`cka microcheck`): `08-service-coredns`, `08-ingress-routing`, `08-gateway-api`, `08-crd-cni-inspect`, `08-nodeport-external-egress`, `08-operator-reconcile`
3. **Chapter quiz (80%)**: `cka quiz 8`
4. **Chapter checkpoint exam (66%, no hints)**: `cka start 08-checkpoint-networking` (or skip ahead with `cka testout 8`)

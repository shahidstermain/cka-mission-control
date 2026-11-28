# Chapter 6: Security — Identity, Least Privilege & Network Isolation

## Why Kubernetes security is layered

By default, a Kubernetes cluster allows Pods in any namespace to talk to Pods in any other namespace, and an overly broad cluster credential could delete your entire production environment with one bad command. Security in Kubernetes enforces **least privilege** across four layers:

1. **Authentication & Kubeconfigs**: proving *who* you are (X.509 client certificates via CSRs, tokens, ServiceAccounts, and kubeconfig contexts).
2. **Authorization (RBAC)**: defining *what* an authenticated identity can do and *where*.
3. **Workload Hardening (`securityContext`)**: keeping containers from running as root or escalating Linux capabilities.
4. **Network Isolation (`NetworkPolicy`)**: firewalling Pod-to-Pod traffic at the CNI layer.

## The RBAC & NetworkPolicy models

```mermaid
flowchart LR
    subgraph RBAC["RBAC (Namespace or Cluster)"]
      SUB[Subject<br/>User / Group / ServiceAccount] --- BIND[RoleBinding<br/>or ClusterRoleBinding]
      BIND -->|grants| ROLE[Role or ClusterRole<br/>verbs + resources]
    end
    subgraph NetPol["NetworkPolicy (Default-Open -> Allowlist)"]
      SRC[Caller Pod<br/>labels: role=api] -->|TCP 80 allowed| DST[Selected Pod<br/>labels: app=db-vault]
      ROGUE[Caller Pod<br/>labels: role=rogue] -.->|blocked by CNI| DST
    end
```

### Mental model essentials

- **RBAC is deny-by-default and strictly additive**:
  - `Role` + `RoleBinding` apply inside **one namespace**.
  - `ClusterRole` + `ClusterRoleBinding` apply **cluster-wide** (for nodes, PVs, or all namespaces).
  - Always verify with `kubectl auth can-i <verb> <resource> --as=<identity> [-n <ns>]`.
- **CertificateSigningRequests (CSRs)**: generate a private key + OpenSSL CSR (`/CN=<user>/O=<group>`), base64-encode it without newlines, submit a `CertificateSigningRequest`, approve it with `kubectl certificate approve`, and extract the signed `.crt`.
- **Kubeconfig files**: store `clusters`, `users`, and `contexts` (each linking cluster + user + default namespace) plus `current-context`.
- **`securityContext`**: Pod-level (`runAsUser`, `runAsNonRoot`) sets defaults for the Pod; container-level (`allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]`) hardens individual containers.
- **NetworkPolicies**: when **no** NetworkPolicy selects a Pod, all traffic is open. The moment a NetworkPolicy with `policyTypes: [Ingress]` selects a Pod, all ingress traffic *not* matched by an explicit `ingress` rule is blocked by Calico/your CNI. Watch `podSelector` vs `namespaceSelector` carefully (separate list items = OR; single item with both = AND).

## Commands that matter

```bash
# RBAC imperative creation & verification
kubectl -n lab-06-rbac create serviceaccount auditor-sa
kubectl -n lab-06-rbac create role telemetry-reader --verb=get,list,watch --resource=pods,deployments
kubectl -n lab-06-rbac create rolebinding bind-auditor --role=telemetry-reader --serviceaccount=lab-06-rbac:auditor-sa
kubectl auth can-i list pods --as=system:serviceaccount:lab-06-rbac:auditor-sa -n lab-06-rbac

# Build a custom kubeconfig
kubectl config --kubeconfig=custom.kubeconfig set-cluster prod --server=https://127.0.0.1:6443 --insecure-skip-tls-verify=true
kubectl config --kubeconfig=custom.kubeconfig set-credentials bot --token=demo-token
kubectl config --kubeconfig=custom.kubeconfig set-context bot@prod --cluster=prod --user=bot --namespace=lab-06-kubecfg
kubectl config --kubeconfig=custom.kubeconfig use-context bot@prod
```

## You're ready when you can...

- [ ] Build least-privilege `Role`/`RoleBinding` and `ClusterRole`/`ClusterRoleBinding` setups and prove them with `kubectl auth can-i`.
- [ ] Generate a client key/CSR, submit and approve a `CertificateSigningRequest`, and decode the resulting certificate.
- [ ] Configure non-root `securityContext` settings (`runAsNonRoot`, `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]`).
- [ ] Author a custom kubeconfig file and switch contexts cleanly.
- [ ] Write a `NetworkPolicy` that permits specific labeled callers and blocks everything else.

## Next in Chapter 6

1. **Check understanding**: `cka quiz 6`
2. **Practice labs**: `06-rbac-lockdown`, `06-tls-csr`, `06-security-context`, `06-kubeconfig-contexts`, `06-network-policy`
3. **Chapter checkpoint exam**: `cka start 06-checkpoint-security`

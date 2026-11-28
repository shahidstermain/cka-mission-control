# Chapter 6: Security — Identity, Least Privilege & Network Isolation

## Why Kubernetes security is layered

By default, a Kubernetes cluster allows Pods in any namespace to talk to Pods in any other namespace, and an overly broad cluster credential could delete your entire production environment with one bad command. Security in Kubernetes enforces **least privilege** across four layers, and this chapter walks them in the order every API request meets them:

1. **Authentication & kubeconfigs**: proving *who* you are (kubeconfig contexts, X.509 client certificates via CSRs, ServiceAccount tokens).
2. **Authorization (RBAC)**: deciding *what* an authenticated identity can do and *where*.
3. **Workload hardening (`securityContext`)**: keeping containers from running as root or escalating Linux capabilities.
4. **Network isolation (`NetworkPolicy`)**: firewalling Pod-to-Pod traffic at the CNI layer.

## The RBAC & NetworkPolicy models

```mermaid
flowchart LR
    REQ[kubectl request] --> AUTHN{Who are you?<br/>cert CN/O, token, SA}
    AUTHN --> AUTHZ{May you?<br/>RBAC rules}
    AUTHZ --> ADM[Admission<br/>e.g. securityContext checks]
    subgraph RBAC["RBAC (namespace or cluster)"]
      SUB[Subject<br/>User / Group / ServiceAccount] --- BIND[RoleBinding<br/>or ClusterRoleBinding]
      BIND -->|grants| ROLE[Role or ClusterRole<br/>verbs + resources]
    end
    AUTHZ -.-> RBAC
```

```mermaid
flowchart LR
    SRC[Caller Pod<br/>role=api] -->|TCP 80 allowed| DST[Selected Pod<br/>app=db-vault]
    ROGUE[Caller Pod<br/>role=rogue] -.->|blocked by CNI| DST
```

### Mental model essentials

- **Kubeconfig files** store `clusters`, `users` and `contexts` (each context links one cluster, one user and an optional default namespace) plus `current-context`. kubectl reads `$KUBECONFIG` (a list of files it merges) or `~/.kube/config`.
- **Client certificates and CSRs**: the API server reads a certificate's Common Name as the user and each Organization as a group. Generate a key and CSR (`/CN=<user>/O=<group>`), submit it as a `CertificateSigningRequest` with signer `kubernetes.io/kube-apiserver-client`, approve it with `kubectl certificate approve`, then decode `.status.certificate`. A new identity can authenticate but can do nothing until RBAC grants it something; the CSR lab ends with a one-line Role/RoleBinding preview that the RBAC lab explains properly.
- **RBAC is deny-by-default and strictly additive** (there are no deny rules):
  - `Role` + `RoleBinding` apply inside **one namespace**.
  - `ClusterRole` + `ClusterRoleBinding` apply **cluster-wide** (nodes, PVs, or every namespace). A `RoleBinding` may also point at a `ClusterRole` to reuse it inside one namespace.
  - Always verify with `kubectl auth can-i <verb> <resource> --as=<identity> [-n <ns>]`.
- **`securityContext`**: Pod-level fields (`runAsUser`, `runAsNonRoot`) set defaults for every container; container-level fields override them and add hardening (`allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]`).
- **NetworkPolicies**: when **no** NetworkPolicy selects a Pod, all traffic is open. The moment a policy with `policyTypes: [Ingress]` selects a Pod, all ingress *not* matched by an explicit rule is dropped by Calico (or your CNI). Watch `podSelector` vs `namespaceSelector` carefully: separate list items = OR, one item with both = AND.

## Commands that matter

```bash
# Build and switch a kubeconfig
kubectl config --kubeconfig=custom.kubeconfig set-cluster prod --server=https://127.0.0.1:6443 --insecure-skip-tls-verify=true
kubectl config --kubeconfig=custom.kubeconfig set-credentials bot --token=demo-token
kubectl config --kubeconfig=custom.kubeconfig set-context bot@prod --cluster=prod --user=bot --namespace=lab-06-kubecfg
kubectl config --kubeconfig=custom.kubeconfig use-context bot@prod

# Client certificate via the CSR API
openssl req -new -newkey rsa:2048 -nodes -keyout jane.key -subj "/CN=jane/O=dev" -out jane.csr
kubectl certificate approve jane-csr
kubectl get csr jane-csr -o jsonpath='{.status.certificate}' | base64 -d > jane.crt

# RBAC imperative creation & verification
kubectl -n lab-06-rbac create serviceaccount auditor-sa
kubectl -n lab-06-rbac create role telemetry-reader --verb=get,list,watch --resource=pods,deployments
kubectl -n lab-06-rbac create rolebinding bind-auditor --role=telemetry-reader --serviceaccount=lab-06-rbac:auditor-sa
kubectl auth can-i list pods --as=system:serviceaccount:lab-06-rbac:auditor-sa -n lab-06-rbac
```

## You're ready when you can...

- [ ] Author a custom kubeconfig file and switch contexts cleanly.
- [ ] Generate a client key/CSR, submit and approve a `CertificateSigningRequest`, and decode the resulting certificate.
- [ ] Build least-privilege `Role`/`RoleBinding` and `ClusterRole`/`ClusterRoleBinding` setups and prove them with `kubectl auth can-i`.
- [ ] Configure non-root `securityContext` settings (`runAsNonRoot`, `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]`).
- [ ] Write a `NetworkPolicy` that permits specific labeled callers and blocks everything else.

## Next in Chapter 6

1. **Spaced review**: `cka review 6` (3 questions from Chapters 1-5)
2. **Practice labs, in order, each followed by its micro-check**: `06-kubeconfig-contexts`, `06-tls-csr`, `06-rbac-lockdown`, `06-security-context`, `06-network-policy`
3. **Chapter quiz (80%)**: `cka quiz 6`
4. **Chapter checkpoint exam (66%, no hints)**: `cka start 06-checkpoint-security`

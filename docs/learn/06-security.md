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
- **ServiceAccounts** are identities for Pods. A Pod runs as `spec.serviceAccountName` (set at creation) and the
  kubelet mounts a short-lived, auto-rotated token at `/var/run/secrets/kubernetes.io/serviceaccount/`. For a token
  outside a Pod use `kubectl create token <sa> --duration=10m` (TokenRequest API) rather than a long-lived Secret.
  RBAC names it `system:serviceaccount:<namespace>:<name>`.
- **Private registries**: a `kubernetes.io/dockerconfigjson` Secret (`kubectl create secret docker-registry`) is
  used only when a Pod lists it in `spec.imagePullSecrets`, or when its ServiceAccount does (the ServiceAccount
  admission plugin copies the list into new Pods).

## TLS & PKI in a kubeadm cluster

Every connection inside the control plane is mutual TLS. kubeadm creates the certificate authorities and the
certificates signed by them under `/etc/kubernetes/pki/` on the control-plane node:

```mermaid
flowchart LR
    CA[Cluster CA<br/>pki/ca.crt] --> APIS[apiserver.crt<br/>serving cert]
    CA --> KCL[apiserver-kubelet-client.crt]
    CA --> ADMIN[admin.conf, controller-manager.conf,<br/>scheduler.conf, kubelet.conf]
    ECA[etcd CA<br/>pki/etcd/ca.crt] --> ES[etcd server/peer certs]
    ECA --> AEC[apiserver-etcd-client.crt]
```

- **Three CAs**: the cluster CA (`ca.crt`) signs the API server's serving cert and every client cert that talks to
  the API server; the etcd CA (`etcd/ca.crt`) signs everything that talks to etcd; the front-proxy CA signs the
  certificate used for API aggregation.
- **Each component is a client of the API server** with its own credentials, embedded in the kubeconfig files in
  `/etc/kubernetes/` (`admin.conf`, `controller-manager.conf`, `scheduler.conf`, `kubelet.conf`). A wrong path in a
  static Pod manifest means that component cannot authenticate and crash-loops.
- **The API server is a client too**: of etcd (`apiserver-etcd-client`) and of every kubelet
  (`apiserver-kubelet-client`, used by `kubectl logs` and `exec`). The kubelet checks callers against its own
  `clientCAFile`.
- **Subject Alternative Names**: the serving certificate must list every DNS name and IP clients use
  (`kubernetes.default.svc`, the node name, the Service IP `10.96.0.1`, the node IP). A missing SAN produces
  `x509: certificate is valid for ..., not ...`.
- **Expiry**: kubeadm leaf certificates last one year (the CAs ten). `kubeadm certs check-expiration` lists them all;
  `kubeadm certs renew all` renews them (then restart the control-plane static Pods). `kubeadm upgrade` renews them
  as a side effect.

```bash
openssl x509 -in /etc/kubernetes/pki/apiserver.crt -noout -subject -issuer -enddate -ext subjectAltName
openssl x509 -in /etc/kubernetes/pki/apiserver.crt -noout -text | grep -A1 'Subject Alternative Name'
kubeadm certs check-expiration
```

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

# Reuse a ClusterRole in one namespace; short-lived ServiceAccount token
kubectl -n team-a create rolebinding read-only --clusterrole=view --serviceaccount=team-a:dashboard
kubectl -n team-a create token dashboard --duration=10m

# Private registry credentials
kubectl -n team-a create secret docker-registry regcred --docker-server=registry.example:5000 \
  --docker-username=ci --docker-password='<password>'
kubectl -n team-a patch serviceaccount default -p '{"imagePullSecrets":[{"name":"regcred"}]}'
```

## You're ready when you can...

- [ ] Author a custom kubeconfig file and switch contexts cleanly.
- [ ] Generate a client key/CSR, submit and approve a `CertificateSigningRequest`, and decode the resulting certificate.
- [ ] Build least-privilege `Role`/`RoleBinding` and `ClusterRole`/`ClusterRoleBinding` setups and prove them with `kubectl auth can-i`.
- [ ] Configure non-root `securityContext` settings (`runAsNonRoot`, `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]`).
- [ ] Bind a ClusterRole inside one namespace, run a Pod as a ServiceAccount and mint a short-lived token for it.
- [ ] Wire a registry pull Secret into a Pod and a ServiceAccount, and read a certificate's SANs and expiry with `openssl`.
- [ ] Write a `NetworkPolicy` that permits specific labeled callers and blocks everything else.

## Next in Chapter 6

1. **Spaced review**: `cka review 6` (3 questions from Chapters 1-5)
2. **Practice labs, in order, each followed by its micro-check** (`cka microcheck`): `06-kubeconfig-contexts`, `06-tls-csr`, `06-rbac-lockdown`, `06-clusterroles-serviceaccounts`, `06-registry-secrets-cert-audit`, `06-security-context`, `06-network-policy`
3. **Chapter quiz (80%)**: `cka quiz 6`
4. **Chapter checkpoint exam (66%, no hints)**: `cka start 06-checkpoint-security` (or skip ahead with `cka testout 6`)

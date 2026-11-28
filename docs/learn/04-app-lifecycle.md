# Chapter 4: Application Lifecycle Management — Updates, Config & Packaging

## Why lifecycle objects exist

Deploying an app once is easy; updating it without dropping user traffic, separating configuration from container images, running startup setup cleanly, and packaging multi-file releases across environments (`dev` vs `prod`) are what day-two operations require.

## The Deployment -> ReplicaSet -> Pod chain

You rarely create a ReplicaSet directly. Instead, a **Deployment** manages ReplicaSets so upgrades and rollbacks remain safe and traceable:

```mermaid
flowchart TB
    D[Deployment: orbit-web] -->|Revision 1| RS1[ReplicaSet rev 1<br/>nginx:1.25-alpine]
    D -->|Revision 2| RS2[ReplicaSet rev 2<br/>nginx:1.27-alpine]
    RS1 -.->|scaled down to 0| P1[Old Pods]
    RS2 -->|scaled up to 3| P2[New Ready Pods]
```

During a **RollingUpdate**, Kubernetes brings up Pods in the new ReplicaSet and waits for them to pass readiness before terminating Pods in the old ReplicaSet. If the new image fails to start, the old ReplicaSet is still there, so `kubectl rollout undo` switches traffic right back.

## Config, entrypoints, multi-container patterns & packaging

- **`ConfigMap` & `Secret`**: keep environment configuration (`REGION=us-east`) and sensitive values (`API_KEY`) outside container images. Inject them via `env`, `envFrom`, or mounted volume files.
- **`command` vs `args`**: overriding `command` replaces the image's `ENTRYPOINT`; overriding `args` replaces `CMD`.
- **Init Containers vs Native Sidecars (Kubernetes 1.29+)**:
  - **Standard `initContainers`** run sequentially and *must exit 0* before main app containers start.
  - **Native Sidecars** are entries in `spec.initContainers` with **`restartPolicy: Always`**. They start in order before the app container, stay running for the lifetime of the Pod, and do not block main containers once Ready.
- **Helm & Kustomize**:
  - **Helm** packages templated manifests into a versioned **chart** installed as a **release** (`helm install`, `helm upgrade --set ...`).
  - **Kustomize** layers environment patches over plain YAML bases (`kubectl apply -k overlays/prod`) without templating syntax.

## Commands that matter

```bash
# Rolling update & emergency rollback
kubectl -n lab-04-rollout set image deployment/orbit-web nginx=nginx:1.27-alpine
kubectl -n lab-04-rollout rollout status deployment/orbit-web
kubectl -n lab-04-rollout rollout history deployment/orbit-web
kubectl -n lab-04-rollout rollout undo deployment/orbit-web

# ConfigMaps, Secrets, Helm & Kustomize
kubectl -n lab-04-cfg create configmap app-config --from-literal=REGION=us-east
kubectl -n lab-04-cfg create secret generic db-creds --from-literal=API_KEY=nebula-42
helm upgrade telemetry-rel ./nebula-chart -n lab-04-pkg --set replicaCount=2
kubectl apply -k ./kustomize/overlays/prod -n lab-04-pkg
```

## You're ready when you can...

- [ ] Trace how a Deployment transitions Pods between ReplicaSets during an upgrade and a `rollout undo`.
- [ ] Inject ConfigMaps and Secrets into a Pod via `envFrom` and override container `command`.
- [ ] Explain when to use a standard InitContainer vs a native sidecar (`restartPolicy: Always`).
- [ ] Install/upgrade a Helm chart and apply a Kustomize overlay (`kubectl apply -k`).

## Next in Chapter 4

1. **Spaced review**: `cka review 4` (3 questions from Chapters 1-3)
2. **Practice labs, in order, each followed by its micro-check** (`cka microcheck`): `04-rolling-rollback`, `04-config-secrets`, `04-native-sidecar-init`, `04-helm-kustomize`
3. **Chapter quiz (80%)**: `cka quiz 4`
4. **Chapter checkpoint exam (66%, no hints)**: `cka start 04-checkpoint-lifecycle` (or skip ahead with `cka testout 4`)

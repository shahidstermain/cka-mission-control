# Curriculum map

Generated from `missions/*.yaml` (41 missions, 150 objectives, 9,930 XP). Topic order follows the KodeKloud CKA course (see [CREDITS](../CREDITS.md)); all mission content is original.

**Par** = target minutes (beat it for +20% XP). **Exam** missions lock hints/solutions and enforce a hard clock.

![Roadmap of the 11 chapters, from Core Concepts to the two mock exams](images/curriculum-roadmap.svg)

## CKA exam domains and weights

![Exam weight per domain next to the number of missions that train it](images/exam-weights.svg)

| Domain | Exam weight |
|---|:--:|
| Troubleshooting | 30% |
| Cluster Architecture, Installation & Configuration | 25% |
| Services & Networking | 20% |
| Workloads & Scheduling | 15% |
| Storage | 10% |

## Missions

### Chapter 1: Core Concepts

| ID | Mission | Domain | Level | Par | XP | Objectives |
|---|---|---|---|:--:|:--:|:--:|
| `01-imperative-launchpad` | Imperative Launchpad | Workloads & Scheduling | beginner | 5m | 120 | 4 |
| `01-namespace-labels` | Namespace Isolation & Label Surgery | Workloads & Scheduling | beginner | 6m | 140 | 6 |
| `01-control-plane-recon` | Control Plane Anatomy Recon | Cluster Architecture, Installation & Configuration | beginner | 6m | 140 | 3 |
| `01-jsonpath-reports` | JSONPath & Custom-Columns Reporting | Cluster Architecture, Installation & Configuration | intermediate | 7m | 160 | 2 |

### Chapter 2: Scheduling

| ID | Mission | Domain | Level | Par | XP | Objectives |
|---|---|---|---|:--:|:--:|:--:|
| `02-manual-node-selector` | Manual Scheduling (nodeName) & Node Selectors | Workloads & Scheduling | beginner | 7m | 160 | 5 |
| `02-taints-affinity` | Taints, Tolerations & Node Affinity | Workloads & Scheduling | intermediate | 8m | 200 | 4 |
| `02-resources-daemonset` | Resource Limits & All-Node DaemonSets | Workloads & Scheduling | intermediate | 8m | 180 | 3 |
| `02-static-pods` | Static Pods on Control Plane | Workloads & Scheduling | intermediate | 7m | 200 | 2 |
| `02-quotas-limits-priority` | ResourceQuotas, LimitRanges & PriorityClasses | Workloads & Scheduling | intermediate | 9m | 210 | 4 |
| `02-custom-scheduler` | Multiple Schedulers (Custom KubeScheduler) | Cluster Architecture, Installation & Configuration | advanced | 10m | 240 | 2 |

### Chapter 3: Logging & Monitoring

| ID | Mission | Domain | Level | Par | XP | Objectives |
|---|---|---|---|:--:|:--:|:--:|
| `03-metrics-hog-hunt` | CPU Hog Hunt with Metrics Server | Troubleshooting | beginner | 6m | 160 | 3 |
| `03-log-forensics` | Multi-Container Log Forensics | Troubleshooting | beginner | 5m | 150 | 1 |
| `03-hpa-autoscaling` | HorizontalPodAutoscaler (autoscaling/v2) | Workloads & Scheduling | intermediate | 7m | 190 | 3 |

### Chapter 4: Application Lifecycle Management

| ID | Mission | Domain | Level | Par | XP | Objectives |
|---|---|---|---|:--:|:--:|:--:|
| `04-rolling-rollback` | Zero-Downtime Rolling Update & Emergency Rollback | Workloads & Scheduling | intermediate | 6m | 170 | 1 |
| `04-config-secrets` | ConfigMaps, Secrets & Entrypoint Overrides | Workloads & Scheduling | intermediate | 7m | 180 | 4 |
| `04-native-sidecar-init` | Init Containers & Native Sidecars (restartPolicy: Always) | Workloads & Scheduling | intermediate | 9m | 220 | 2 |
| `04-helm-kustomize` | Helm Releases & Kustomize Overlays | Cluster Architecture, Installation & Configuration | intermediate | 9m | 220 | 3 |

### Chapter 5: Cluster Maintenance

| ID | Mission | Domain | Level | Par | XP | Objectives |
|---|---|---|---|:--:|:--:|:--:|
| `05-node-drain-maintenance` | Graceful Node Maintenance (Drain & Cordon) | Cluster Architecture, Installation & Configuration | intermediate | 6m | 180 | 2 |
| `05-etcd-backup` | ETCD Live Snapshot Backup | Cluster Architecture, Installation & Configuration | advanced | 8m | 250 | 2 |
| `05-etcd-restore` | ETCD Disaster Recovery Restore (etcdutl) | Cluster Architecture, Installation & Configuration | advanced | 10m | 280 | 2 |
| `05-kubeadm-ops` | Kubeadm Certs, Join Tokens & Upgrade Plan | Cluster Architecture, Installation & Configuration | advanced | 9m | 240 | 3 |

### Chapter 6: Security

| ID | Mission | Domain | Level | Par | XP | Objectives |
|---|---|---|---|:--:|:--:|:--:|
| `06-kubeconfig-contexts` | Kubeconfig Files & Multi-Context Switching | Cluster Architecture, Installation & Configuration | intermediate | 7m | 190 | 1 |
| `06-tls-csr` | TLS Client Key, CSR Submission & Approval | Cluster Architecture, Installation & Configuration | advanced | 10m | 250 | 3 |
| `06-rbac-lockdown` | RBAC Least-Privilege Lockdown | Cluster Architecture, Installation & Configuration | intermediate | 7m | 200 | 4 |
| `06-security-context` | Pod & Container SecurityContexts | Cluster Architecture, Installation & Configuration | intermediate | 6m | 180 | 4 |
| `06-network-policy` | Zero-Trust NetworkPolicies (Calico Enforced) | Services & Networking | advanced | 9m | 250 | 3 |

### Chapter 7: Storage

| ID | Mission | Domain | Level | Par | XP | Objectives |
|---|---|---|---|:--:|:--:|:--:|
| `07-static-pv-pvc` | Static PersistentVolumes & PVC Binding | Storage | intermediate | 7m | 180 | 3 |
| `07-dynamic-storageclass` | Dynamic Provisioning & CSI StorageClasses | Storage | intermediate | 7m | 190 | 3 |

### Chapter 8: Networking

| ID | Mission | Domain | Level | Par | XP | Objectives |
|---|---|---|---|:--:|:--:|:--:|
| `08-service-coredns` | CoreDNS Outage & Service Endpoint Debugging | Services & Networking | intermediate | 8m | 210 | 3 |
| `08-ingress-routing` | Ingress Path & Host Routing | Services & Networking | intermediate | 8m | 200 | 4 |
| `08-gateway-api` | Gateway API (GatewayClass, Gateway & HTTPRoute) | Services & Networking | advanced | 9m | 240 | 4 |
| `08-crd-cni-inspect` | CRDs, Custom Resources & CRI/CNI Extension Recon | Cluster Architecture, Installation & Configuration | intermediate | 8m | 200 | 3 |

### Chapter 9: Troubleshooting

| ID | Mission | Domain | Level | Par | XP | Objectives |
|---|---|---|---|:--:|:--:|:--:|
| `09-broken-app-trio` | Broken App Trio (CrashLoop, ImagePull, Selector) | Troubleshooting | intermediate | 9m | 240 | 3 |
| `09-control-plane-outage` | Control Plane Outage (Broken Static Pod) | Troubleshooting | advanced | 10m | 300 | 2 |
| `09-worker-quarantine` | Worker Node Quarantine & Scheduling Failure | Troubleshooting | intermediate | 8m | 220 | 3 |
| `09-network-blackhole` | Cross-Namespace Network Blackhole | Troubleshooting | advanced | 9m | 250 | 2 |
| `09-worker-kubelet-recovery` | Worker Node Kubelet Recovery | Troubleshooting | advanced | 8m | 260 | 2 |

### Chapter 10: Lightning Labs

| ID | Mission | Domain | Level | Par | XP | Objectives |
|---|---|---|---|:--:|:--:|:--:|
| `10-lightning-lab-1` | Lightning Lab 1 (5 Speed Tasks) 🔒 Exam | Mixed | exam | 15m | 350 | 5 |
| `10-lightning-lab-2` | Lightning Lab 2 (Troubleshooting & Storage) 🔒 Exam | Mixed | exam | 15m | 380 | 4 |

### Chapter 11: CKA Final Mock Exam

| ID | Mission | Domain | Level | Par | XP | Objectives |
|---|---|---|---|:--:|:--:|:--:|
| `11-cka-mock-exam` | NebulaOps CKA Mock Exam A (120 min, 66% pass) 🔒 Exam | Mixed | exam | 120m | 800 | 16 |
| `11-cka-mock-exam-b` | NebulaOps CKA Mock Exam B (120 min, 66% pass) 🔒 Exam | Mixed | exam | 120m | 850 | 17 |

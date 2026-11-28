"""Two-question micro-checks keyed by mission id (original content).

After a mission completes, its micro-check must be passed (both answers correct, unlimited retries)
before the next mission in the chapter opens. Checkpoint exams have no micro-check.
`see` names the heading in the mission's chapter primer to re-read after a wrong answer.
"""

from __future__ import annotations

from .models import Q, QuizQuestion

# Primer headings, per chapter, used as `see` targets.
C1_ARCH, C1_OBJ, C1_CMD = "The cluster architecture & control loop", "The core object model", "Commands that matter"
C2_LOOP, C2_OBJ, C2_CMD = "The scheduler decision loop", "Key placement & governance objects", "Commands & snippets that matter"
C3_LOOP, C3_LOGS, C3_CMD = "The monitoring & autoscaling loop", "Multi-container logs & crash forensics", "Commands that matter"
C4_CHAIN, C4_CFG = "The Deployment -> ReplicaSet -> Pod chain", "Config, entrypoints, multi-container patterns & packaging"
C5_FLOW, C5_MODERN, C5_CMD = "Node evacuation vs ETCD backup/restore", "Important details in modern Kubernetes (1.31+)", "Commands that matter"
C6_MODEL, C6_ESS, C6_CMD = "The RBAC & NetworkPolicy models", "Mental model essentials", "Commands that matter"
C7_BIND, C7_LOOP, C7_YAML = "Static vs dynamic binding", "How the control loop binds them", "Example YAML that matters"
C8_REQ, C8_WHY, C8_CHECK = "How a request finds a Pod", "Why Services and routing layers exist", "Key mental model checks"
C9_FLOW, C9_HABITS, C9_CMD = "The triage decision flow", "The three habits that solve 90% of outages", "Commands that matter"
C10_MODE, C10_LOOP, C10_SPEED = "What changes in Exam Mode", "The Exam Mode execution loop", "Four speed habits that save minutes"
C11_SIM, C11_TIME, C11_DISC = "What the full mock exams simulate", "Time-budgeting & triage strategy", "Real exam discipline"
C5_CUTOVER = "Cutting a live cluster over to a restored snapshot"
C5_SKEW = "Version skew & upgrade order"
C6_PKI = "TLS & PKI in a kubeadm cluster"
C8_SVC, C8_NET = "Service types and selectorless Services", "Under the hood: network namespaces, CNI & DNS"
C8_OPS = "Extending the API: CRDs & operators"
C9_SYMPTOM = "Which component is down? Read the symptom"

MICROCHECKS: dict[str, list[QuizQuestion]] = {
    # ------------------------------------------------------------------ Chapter 1
    "01-imperative-launchpad": [
        Q(
            "Which command creates Deployment `api` with three replicas of `nginx:1.27-alpine` in one line?",
            [
                "kubectl run api --image=nginx:1.27-alpine --replicas=3",
                "kubectl create deployment api --image=nginx:1.27-alpine --replicas=3",
                "kubectl apply deployment api --replicas=3",
                "kubectl scale pod api --replicas=3",
            ],
            "b",
            "`kubectl create deployment` accepts `--replicas`; `kubectl run` only creates a single Pod.",
            C1_CMD,
        ),
        Q(
            "You delete one Pod that belongs to Deployment `telemetry-api`. What happens next?",
            [
                "The Deployment drops to 2 replicas permanently",
                "The ReplicaSet notices 2 of 3 and creates a replacement Pod",
                "The Service recreates the Pod",
                "Nothing until you run `kubectl rollout restart`",
            ],
            "b",
            "The ReplicaSet controller keeps reconciling actual Pods back to the desired count.",
            C1_OBJ,
        ),
    ],
    "01-namespace-labels": [
        Q(
            "Pod `legacy-db` already has `env=dev`. Which command changes it to `env=prod`?",
            [
                "kubectl label pod legacy-db env=prod",
                "kubectl label pod legacy-db env=prod --overwrite",
                "kubectl annotate pod legacy-db env=prod",
                "kubectl set env pod/legacy-db env=prod",
            ],
            "b",
            "Changing an existing label key needs `--overwrite`; without it kubectl refuses.",
            C1_CMD,
        ),
        Q(
            "What happens to the Deployments and Pods inside a namespace when you delete that namespace?",
            [
                "They move to `default`",
                "They are deleted along with it",
                "They keep running without a namespace",
                "Deletion is refused while Pods exist",
            ],
            "b",
            "A namespace owns every namespaced object in it; deleting it deletes them all.",
            C1_OBJ,
        ),
    ],
    "01-control-plane-recon": [
        Q(
            "Why is the API server Pod called `kube-apiserver-cka-control-plane`?",
            [
                "kubeadm adds a random suffix",
                "It is a static Pod: the kubelet appends its node name to the mirror Pod",
                "It is a DaemonSet Pod named after the node",
                "The scheduler renames Pods after binding",
            ],
            "b",
            "Mirror Pods for static manifests are named `<manifest pod name>-<node name>`.",
            C1_ARCH,
        ),
        Q(
            "Where on a node do you find which CNI plugin configuration the container runtime loads?",
            ["/etc/kubernetes/manifests", "/etc/cni/net.d", "/var/lib/etcd", "/etc/kubernetes/pki"],
            "b",
            "The runtime reads the first config file (alphabetically) in /etc/cni/net.d.",
            C1_ARCH,
        ),
    ],
    "01-jsonpath-reports": [
        Q(
            "Which expression prints every node's name from `kubectl get nodes -o jsonpath=...`?",
            ["'{.metadata.name}'", "'{.items[*].metadata.name}'", "'{.nodes.name}'", "'{$.name}'"],
            "b",
            "List output wraps objects in `.items`; `[*]` iterates over all of them.",
            C1_CMD,
        ),
        Q(
            "How do you list Pods ordered by name with kubectl alone?",
            [
                "kubectl get pods | sort",
                "kubectl get pods --sort-by=.metadata.name",
                "kubectl get pods -o sorted",
                "kubectl get pods --order name",
            ],
            "b",
            "`--sort-by` takes a JSONPath to a field of each object.",
            C1_CMD,
        ),
    ],
    # ------------------------------------------------------------------ Chapter 2
    "02-manual-node-selector": [
        Q(
            "Pod `manual-probe` runs on `cka-worker` and you need it on `cka-worker2` via `nodeName`. What do you do?",
            [
                "kubectl edit the Pod and change nodeName",
                "Delete the Pod and recreate it with the new nodeName",
                "Cordon cka-worker and wait",
                "Patch the scheduler",
            ],
            "b",
            "`spec.nodeName` cannot change after binding; recreate the Pod (e.g. `kubectl replace --force`).",
            C2_LOOP,
        ),
        Q(
            "A Pod has `nodeSelector: {disk: nvme}` and no node carries that label. What is its state?",
            ["Running on any node", "Pending with a FailedScheduling event", "CrashLoopBackOff", "Evicted"],
            "b",
            "nodeSelector is a hard filter; with no match the scheduler leaves the Pod Pending.",
            C2_OBJ,
        ),
    ],
    "02-taints-affinity": [
        Q(
            "A Pod tolerates `workload=gpu:NoSchedule` but has no affinity. Where can it run?",
            [
                "Only on the tainted node",
                "On the tainted node or any other untainted node",
                "Nowhere until affinity is added",
                "Only on the control plane",
            ],
            "b",
            "A toleration permits a tainted node; it does not attract. Pair it with affinity to pin the Pod.",
            C2_OBJ,
        ),
        Q(
            "Which command removes the taint `workload=gpu:NoSchedule` from `cka-worker2`?",
            [
                "kubectl taint nodes cka-worker2 workload=gpu:NoSchedule-",
                "kubectl untaint cka-worker2 workload",
                "kubectl label node cka-worker2 workload-",
                "kubectl delete taint workload",
            ],
            "a",
            "A trailing `-` on the taint spec removes it.",
            C2_CMD,
        ),
    ],
    "02-resources-daemonset": [
        Q(
            "In this 3-node cluster, a DaemonSet tolerates the control-plane taint. How many Pods does it run?",
            ["1", "2", "3", "It depends on replicas"],
            "c",
            "One Pod per eligible node: 2 workers plus the control plane.",
            C2_OBJ,
        ),
        Q(
            "Which values does the scheduler compare against a node's free capacity?",
            ["Container limits", "Container requests", "Live usage from Metrics Server", "The node's allocatable memory only"],
            "b",
            "Scheduling sums requests; limits only cap runtime usage.",
            C2_LOOP,
        ),
    ],
    "02-static-pods": [
        Q(
            "`kubectl delete pod static-watchdog-cka-control-plane` returns success. What happens?",
            [
                "The static Pod is gone for good",
                "The kubelet recreates the mirror Pod because the manifest is still on disk",
                "The scheduler moves it to a worker",
                "The manifest file is deleted too",
            ],
            "b",
            "Remove the file from the manifests folder to delete a static Pod.",
            C2_OBJ,
        ),
        Q(
            "Which kubelet setting tells you where a node's static Pod manifests live?",
            ["podManifestDir in kubeadm.yaml", "staticPodPath in /var/lib/kubelet/config.yaml", "--manifests on kube-apiserver", "KUBE_STATIC env var"],
            "b",
            "Check `staticPodPath` in the kubelet config when the folder is not the usual one.",
            C2_CMD,
        ),
    ],
    "02-quotas-limits-priority": [
        Q(
            "A namespace has a ResourceQuota on `requests.cpu` and no LimitRange. A Pod omits CPU requests. What happens?",
            ["It runs with zero requests", "Admission rejects it", "It is scheduled last", "It gets the quota's remaining CPU"],
            "b",
            "With a compute quota, every Pod must declare requests; a LimitRange can supply defaults.",
            C2_OBJ,
        ),
        Q(
            "A Pod with a high-value PriorityClass is Pending because nodes are full. What can the scheduler do?",
            [
                "Nothing; priority only orders the queue",
                "Preempt lower-priority Pods to make room",
                "Add a new node",
                "Ignore resource requests",
            ],
            "b",
            "Preemption evicts lower-priority Pods so the higher-priority Pod fits.",
            C2_OBJ,
        ),
    ],
    "02-custom-scheduler": [
        Q(
            "How does a Pod choose the second scheduler `nebula-scheduler`?",
            [
                "Annotation scheduler=nebula",
                "spec.schedulerName: nebula-scheduler",
                "Running it in kube-system",
                "A nodeSelector on the scheduler's node",
            ],
            "b",
            "Each scheduler only binds Pods whose `spec.schedulerName` matches its own name.",
            C2_LOOP,
        ),
        Q(
            "Why does a second scheduler copied from the default config usually set `leaderElection.leaderElect: false` (or its own lease)?",
            [
                "Leader election is required to bind Pods",
                "Otherwise it competes with the default scheduler for the same lease and may never become active",
                "It speeds up scheduling",
                "To disable the API server",
            ],
            "b",
            "Two schedulers sharing one lease means only one is ever active.",
            C2_LOOP,
        ),
    ],
    # ------------------------------------------------------------------ Chapter 3
    "03-metrics-hog-hunt": [
        Q(
            "Which command lists Pods in a namespace sorted by CPU use, highest first?",
            [
                "kubectl top pods -n ns --sort-by=cpu",
                "kubectl get pods -n ns --sort-by=cpu",
                "kubectl describe pods -n ns | sort",
                "kubectl logs -n ns --cpu",
            ],
            "a",
            "`kubectl top pods --sort-by=cpu` (or `memory`) ranks live usage from Metrics Server.",
            C3_CMD,
        ),
        Q(
            "You delete the CPU-hogging Pod from Deployment `gamma-worker`. Why does the hog come back?",
            [
                "Metrics Server restarts it",
                "The ReplicaSet replaces it; scale the Deployment to 0 to stop it",
                "The HPA re-creates it",
                "Pods can't be deleted while busy",
            ],
            "b",
            "Fix the owner, not the Pod: scale or delete the Deployment.",
            C3_LOOP,
        ),
    ],
    "03-log-forensics": [
        Q(
            "A Pod has containers `app` and `shipper`. `kubectl logs pod/x` errors out. Why?",
            [
                "Logs are disabled for multi-container Pods",
                "You must pick a container with `-c` (or use `--all-containers`)",
                "The Pod is Pending",
                "You need `--previous`",
            ],
            "b",
            "With more than one container (and no default annotation), kubectl needs `-c <name>`.",
            C3_LOGS,
        ),
        Q(
            "A container restarted and its current logs look clean. Where is the crash output?",
            ["Gone for good", "In `kubectl logs <pod> -c <name> --previous`", "In etcd", "In `kubectl describe node`"],
            "b",
            "The kubelet keeps the last terminated instance's log for `--previous`.",
            C3_LOGS,
        ),
    ],
    "03-hpa-autoscaling": [
        Q(
            "An HPA shows `<unknown>/50%` for CPU. What is the most likely cause?",
            [
                "The Deployment has too many replicas",
                "The target containers set no CPU request (or metrics are not available yet)",
                "The HPA needs a Service",
                "maxReplicas is too low",
            ],
            "b",
            "Utilization is a percentage of the request; without it there is nothing to compute.",
            C3_LOOP,
        ),
        Q(
            "Which command creates an HPA for Deployment `pulse-api` between 2 and 6 replicas at 50% CPU?",
            [
                "kubectl autoscale deployment pulse-api --cpu-percent=50 --min=2 --max=6",
                "kubectl scale deployment pulse-api --min=2 --max=6",
                "kubectl create hpa pulse-api --cpu=50",
                "kubectl set autoscale pulse-api 2-6",
            ],
            "a",
            "`kubectl autoscale` creates an autoscaling/v2 HPA in one line.",
            C3_CMD,
        ),
    ],
    # ------------------------------------------------------------------ Chapter 4
    "04-rolling-rollback": [
        Q(
            "Which command lists a Deployment's recorded revisions?",
            ["kubectl rollout history deployment/orbit-web", "kubectl get rs --revisions", "kubectl describe revisions", "kubectl rollout status --all"],
            "a",
            "`rollout history` shows revision numbers; add `--revision=N` for one template.",
            C4_CHAIN,
        ),
        Q(
            "A Deployment is at revision 3. You run `kubectl rollout undo`. What revision number does it show next?",
            ["2", "3", "4", "1"],
            "c",
            "Undo re-applies the previous template as a new revision (4); revision 2's entry moves to 4.",
            C4_CHAIN,
        ),
    ],
    "04-config-secrets": [
        Q(
            "How are values in a regular Kubernetes Secret stored in its manifest?",
            ["Encrypted with the cluster CA", "Base64-encoded, which is not encryption", "Hashed with SHA-256", "Plain text only"],
            "b",
            "Base64 is an encoding; protect Secrets with RBAC and encryption at rest.",
            C4_CFG,
        ),
        Q(
            "A container uses `envFrom` with a ConfigMap and then a Secret that both define `MODE`. Which value wins?",
            ["The ConfigMap's", "The Secret's (the later source)", "Neither; the Pod fails", "The first alphabetically"],
            "b",
            "With duplicate keys across `envFrom` sources, the last listed source wins; explicit `env` beats both.",
            C4_CFG,
        ),
    ],
    "04-native-sidecar-init": [
        Q(
            "What makes an init container a native sidecar?",
            [
                "Placing it last in spec.containers",
                "`restartPolicy: Always` on the init container",
                "The annotation sidecar=true",
                "Sharing the Pod's network namespace",
            ],
            "b",
            "It starts before the app containers and keeps running alongside them.",
            C4_CFG,
        ),
        Q(
            "An init container writes index.html that the nginx container must serve. How do they share it?",
            [
                "Init containers share the main container's filesystem automatically",
                "Mount the same emptyDir volume in both containers",
                "Copy it through a ConfigMap at runtime",
                "Use hostNetwork",
            ],
            "b",
            "Containers in a Pod only share files through a common volume such as emptyDir.",
            C4_CFG,
        ),
    ],
    "04-helm-kustomize": [
        Q(
            "After `helm upgrade` of release `telemetry-rel` (installed at revision 1), what does `helm history` show?",
            ["Only revision 1", "Revisions 1 and 2, with 2 deployed", "Revision 2 only", "A new release name"],
            "b",
            "Every install, upgrade or rollback adds a revision; `helm rollback` targets one.",
            C4_CFG,
        ),
        Q(
            "In Kustomize, how does an overlay change a base without editing it?",
            [
                "It copies the base files",
                "Its kustomization.yaml lists the base under `resources` and applies patches on top",
                "It uses Helm templates",
                "It edits the live objects",
            ],
            "b",
            "Overlays reference the base and layer patches, name prefixes, labels and so on.",
            C4_CFG,
        ),
    ],
    # ------------------------------------------------------------------ Chapter 5
    "05-node-drain-maintenance": [
        Q(
            "After `kubectl drain cka-worker --ignore-daemonsets`, what does `kubectl get node cka-worker` show?",
            ["NotReady", "Ready,SchedulingDisabled", "Deleted", "Ready"],
            "b",
            "Drain cordons first, so the node stays Ready but unschedulable.",
            C5_FLOW,
        ),
        Q(
            "Which object stops a drain from evicting too many replicas of an app at once?",
            ["ResourceQuota", "PodDisruptionBudget", "PriorityClass", "LimitRange"],
            "b",
            "Evictions honor PodDisruptionBudgets; drain waits or fails rather than break the budget.",
            C5_FLOW,
        ),
    ],
    "05-etcd-backup": [
        Q(
            "Where do you find the certificate paths `etcdctl snapshot save` needs on a kubeadm control plane?",
            [
                "In the etcd static Pod manifest /etc/kubernetes/manifests/etcd.yaml",
                "In ~/.kube/config",
                "In the kube-proxy ConfigMap",
                "They are not needed",
            ],
            "a",
            "The manifest's `--trusted-ca-file`, `--cert-file` and `--key-file` flags give the CA, cert and key.",
            C5_CMD,
        ),
        Q(
            "How do you check a snapshot file is valid without restoring it?",
            ["kubectl get snapshot", "etcdutl snapshot status <file>", "ls -l <file>", "kubeadm etcd verify"],
            "b",
            "`snapshot status` prints hash, revision, key count and size.",
            C5_MODERN,
        ),
    ],
    "05-etcd-restore": [
        Q(
            "Why restore into a new directory such as /var/lib/etcd-restored instead of over /var/lib/etcd?",
            [
                "etcdutl cannot write to /var/lib",
                "It keeps the current data intact until you switch etcd over, so you can roll back",
                "It is faster",
                "The kubelet requires a new directory",
            ],
            "b",
            "Restore side-by-side, then point the etcd manifest's data hostPath at the new directory.",
            C5_FLOW,
        ),
        Q(
            "After `etcdutl snapshot restore`, what makes the cluster actually use the restored data?",
            [
                "Nothing; it is automatic",
                "Pointing etcd (its manifest's data volume) at the restored directory so the kubelet restarts it",
                "Running `kubectl apply` on the snapshot",
                "Restarting kube-proxy",
            ],
            "b",
            "The restore only writes files; etcd must be restarted on them.",
            C5_FLOW,
        ),
    ],
    "05-kubeadm-ops": [
        Q(
            "After `kubeadm certs renew apiserver`, when does the API server use the new certificate?",
            [
                "Immediately",
                "After the kube-apiserver static Pod restarts",
                "After a node reboot only",
                "After `kubectl apply`",
            ],
            "b",
            "Certificates are read at startup; restart the static Pod (for example by moving its manifest out and back).",
            C5_CMD,
        ),
        Q(
            "Which command shows the versions a kubeadm cluster can upgrade to, without changing anything?",
            ["kubeadm upgrade apply --dry", "kubeadm upgrade plan", "kubectl version --upgrade", "apt list kubeadm"],
            "b",
            "`kubeadm upgrade plan` checks the cluster and lists available target versions.",
            C5_SKEW,
        ),
    ],
    # ------------------------------------------------------------------ Chapter 6
    "06-rbac-lockdown": [
        Q(
            "Which verbs give read-only access to Pods in a Role?",
            ["create, update", "get, list, watch", "read, view", "describe, logs"],
            "b",
            "RBAC verbs map to API calls; `get`, `list` and `watch` are the read set.",
            C6_MODEL,
        ),
        Q(
            "In a RoleBinding, how do you name ServiceAccount `auditor-sa` from namespace `lab-06-rbac` as the subject?",
            [
                "kind: User, name: auditor-sa",
                "kind: ServiceAccount, name: auditor-sa, namespace: lab-06-rbac",
                "kind: Group, name: auditor-sa",
                "kind: Pod, name: auditor-sa",
            ],
            "b",
            "`kubectl create rolebinding ... --serviceaccount=lab-06-rbac:auditor-sa` writes exactly that.",
            C6_MODEL,
        ),
    ],
    "06-tls-csr": [
        Q(
            "In a client certificate, which fields does the API server read as the user name and groups?",
            ["CN = user, O = groups", "OU = user, C = groups", "SAN = user, CN = groups", "Serial = user"],
            "a",
            "The Common Name becomes the user and each Organization becomes a group.",
            C6_ESS,
        ),
        Q(
            "Which `signerName` makes a CSR produce a certificate for authenticating to the API server?",
            [
                "kubernetes.io/kube-apiserver-client",
                "kubernetes.io/kubelet-serving",
                "kubernetes.io/legacy-unknown",
                "example.com/ca",
            ],
            "a",
            "Client certificates for users use the `kube-apiserver-client` signer.",
            C6_CMD,
        ),
    ],
    "06-security-context": [
        Q(
            "The Pod sets `runAsUser: 1000` and one container sets `runAsUser: 2000`. Which UID does that container use?",
            ["1000", "2000", "0", "It fails validation"],
            "b",
            "Container-level securityContext fields override the Pod-level ones.",
            C6_ESS,
        ),
        Q(
            "What does `capabilities: {drop: [\"ALL\"]}` do?",
            [
                "Blocks all network traffic",
                "Removes every Linux capability from the container's processes",
                "Makes the filesystem read-only",
                "Runs the container as root",
            ],
            "b",
            "Start from no capabilities and add back only what the app needs.",
            C6_ESS,
        ),
    ],
    "06-kubeconfig-contexts": [
        Q(
            "Which command switches the current context of a specific kubeconfig file?",
            [
                "kubectl config use-context sre@nebula-prod --kubeconfig nebula-ops.kubeconfig",
                "kubectl use sre@nebula-prod",
                "kubectl config set-cluster sre@nebula-prod",
                "export CONTEXT=sre@nebula-prod",
            ],
            "a",
            "`use-context` rewrites `current-context` in the file `--kubeconfig` points at.",
            C6_CMD,
        ),
        Q(
            "Which kubeconfig does kubectl read when you pass no `--kubeconfig` flag?",
            [
                "/etc/kubernetes/admin.conf always",
                "The files in $KUBECONFIG, or ~/.kube/config if it is unset",
                "The first file in the current directory",
                "None; the flag is required",
            ],
            "b",
            "$KUBECONFIG can list several files that kubectl merges.",
            C6_ESS,
        ),
    ],
    "06-network-policy": [
        Q(
            "What actually enforces a NetworkPolicy?",
            ["kube-proxy", "The CNI plugin (Calico here)", "The API server", "CoreDNS"],
            "b",
            "Without a policy-capable CNI, NetworkPolicy objects are accepted but do nothing.",
            C6_MODEL,
        ),
        Q(
            "In a NetworkPolicy, what does `spec.podSelector` choose?",
            [
                "The clients allowed to connect",
                "The Pods the policy applies to (protects)",
                "The namespaces to block",
                "The Services to expose",
            ],
            "b",
            "Allowed peers go under `ingress[].from` (or `egress[].to`).",
            C6_MODEL,
        ),
    ],
    # ------------------------------------------------------------------ Chapter 7
    "07-static-pv-pvc": [
        Q(
            "A static PV and a PVC match on size and access mode but the PVC stays Pending. What do you check first?",
            [
                "The Pod's image",
                "That both use the same storageClassName (an empty class on one side counts)",
                "The node's taints",
                "The kubelet version",
            ],
            "b",
            "A class mismatch, including a default class added to the PVC, prevents binding.",
            C7_BIND,
        ),
        Q(
            "What does a PersistentVolume's `hostPath` volume mean in a multi-node cluster?",
            [
                "Data replicates across nodes",
                "Data lives on whichever node the Pod lands on, so it is node-local",
                "Data is stored in etcd",
                "Data lives on the control plane only",
            ],
            "b",
            "hostPath is fine for labs; real clusters use network or CSI storage.",
            C7_YAML,
        ),
    ],
    "07-dynamic-storageclass": [
        Q(
            "With dynamic provisioning, who creates the PersistentVolume?",
            ["The learner, beforehand", "The StorageClass's provisioner, when a PVC needs one", "The kubelet", "The scheduler"],
            "b",
            "The provisioner named in the StorageClass creates a PV to satisfy each claim.",
            C7_BIND,
        ),
        Q(
            "You delete a PVC that used a class with `reclaimPolicy: Retain`. What happens to the PV?",
            ["It is deleted", "It becomes Released and keeps its data", "It binds to the next PVC", "It returns to Available"],
            "b",
            "Retain protects the data; an admin decides when to reuse or delete it.",
            C7_LOOP,
        ),
    ],
    # ------------------------------------------------------------------ Chapter 8
    "08-service-coredns": [
        Q(
            "Which objects provide cluster DNS in a kubeadm cluster?",
            [
                "A `coredns` Deployment behind the `kube-dns` Service in kube-system",
                "A DaemonSet called kube-proxy",
                "The kubelet on each node",
                "etcd",
            ],
            "a",
            "Pods' resolv.conf points at the `kube-dns` Service IP; CoreDNS Pods answer.",
            C8_NET,
        ),
        Q(
            "A Service has endpoints but connections are refused. What is a common cause?",
            [
                "The selector matches no Pods",
                "`targetPort` does not match the port the container listens on",
                "CoreDNS is down",
                "The namespace is wrong",
            ],
            "b",
            "Endpoints prove the selector works; refusals point at the port mapping.",
            C8_REQ,
        ),
    ],
    "08-ingress-routing": [
        Q(
            "With `pathType: Prefix` and path `/video`, which request matches?",
            ["/videos", "/video/clip1", "/vid", "/audio/video"],
            "b",
            "Prefix matching works on whole path segments: `/video` and `/video/...`, not `/videos`.",
            C8_WHY,
        ),
        Q(
            "What does `spec.ingressClassName: nginx` decide?",
            ["The backend Service", "Which Ingress controller handles this Ingress", "The TLS certificate", "The namespace"],
            "b",
            "Each controller only acts on Ingresses of its class.",
            C8_WHY,
        ),
    ],
    "08-gateway-api": [
        Q(
            "In the Gateway API, who typically owns a `Gateway` vs an `HTTPRoute`?",
            [
                "Both belong to app developers",
                "Platform/cluster operators own Gateways; app teams attach HTTPRoutes",
                "The CNI owns both",
                "Only cluster-admin can create HTTPRoutes",
            ],
            "b",
            "The API splits infrastructure (Gateway) from routing rules (Routes) by role.",
            C8_WHY,
        ),
        Q(
            "Which HTTPRoute field attaches it to a Gateway?",
            ["spec.gatewayClassName", "spec.parentRefs", "spec.backendRefs", "spec.listeners"],
            "b",
            "`parentRefs` names the Gateway (and optionally a listener section).",
            C8_CHECK,
        ),
    ],
    "08-crd-cni-inspect": [
        Q(
            "A CRD defines kind `Satellite`, plural `satellites`, group `telemetry.nebula.io`. What must its name be?",
            ["Satellite", "satellites.telemetry.nebula.io", "telemetry.nebula.io/satellite", "satellite-crd"],
            "b",
            "CRD names are `<plural>.<group>`.",
            C8_CHECK,
        ),
        Q(
            "Where does the kubelet learn which container runtime socket to talk to?",
            [
                "containerRuntimeEndpoint in its config (or the --container-runtime-endpoint flag)",
                "The CNI config",
                "The kube-proxy ConfigMap",
                "The API server manifest",
            ],
            "a",
            "The kubelet speaks CRI over that socket, e.g. unix:///run/containerd/containerd.sock.",
            C8_CHECK,
        ),
    ],
    # ------------------------------------------------------------------ Chapter 9
    "09-broken-app-trio": [
        Q(
            "A Pod shows `ErrImagePull` then `ImagePullBackOff`. Where is the exact cause?",
            ["kubectl logs", "kubectl describe pod (Events)", "kubectl top pod", "The Service endpoints"],
            "b",
            "The container never started, so there are no logs; the Events show the pull error.",
            C9_CMD,
        ),
        Q(
            "A Service has zero endpoints while its Pods are Running and Ready. What is wrong?",
            [
                "The Pods need a restart",
                "The Service selector does not match the Pods' labels",
                "kube-proxy is down",
                "The namespace has a quota",
            ],
            "b",
            "Compare `kubectl get svc -o wide` selector with `kubectl get pods --show-labels`.",
            C9_FLOW,
        ),
    ],
    "09-control-plane-outage": [
        Q(
            "New Pods stay Pending with no scheduling events at all. Which component do you suspect first?",
            ["kube-proxy", "kube-scheduler", "CoreDNS", "Metrics Server"],
            "b",
            "No FailedScheduling events at all usually means nothing is scheduling.",
            C9_FLOW,
        ),
        Q(
            "Where do you fix a typo in the kube-scheduler's command-line flags?",
            [
                "kubectl edit pod kube-scheduler-... -n kube-system",
                "/etc/kubernetes/manifests/kube-scheduler.yaml on the control-plane node",
                "The kube-scheduler ConfigMap",
                "/var/lib/kubelet/config.yaml",
            ],
            "b",
            "Edits to the mirror Pod are not persistent; the kubelet runs what the manifest says.",
            C9_HABITS,
        ),
    ],
    "09-worker-quarantine": [
        Q(
            "Deployment Pods are Pending; `describe` says `node(s) had untolerated taint {maintenance: }` and `node(s) were unschedulable`. What fixes both?",
            [
                "Restart the kubelets",
                "Remove the maintenance taint and uncordon the node",
                "Delete the Deployment",
                "Add more replicas",
            ],
            "b",
            "Read every reason in the FailedScheduling message; each blocked node has its own cause.",
            C9_FLOW,
        ),
        Q(
            "Which field does `kubectl cordon` set on a Node?",
            ["spec.taints only", "spec.unschedulable: true", "status.ready: false", "metadata.labels.cordoned"],
            "b",
            "Cordon sets `spec.unschedulable` (shown as SchedulingDisabled); uncordon clears it.",
            C9_CMD,
        ),
    ],
    "09-network-blackhole": [
        Q(
            "Frontend Pods in another namespace time out reaching `payment-svc`, which has a NetworkPolicy. What must its ingress rule include?",
            [
                "Only a podSelector for the frontend",
                "A namespaceSelector for the frontend namespace (combined with the podSelector)",
                "An ipBlock of 0.0.0.0/0",
                "Nothing; Services bypass policies",
            ],
            "b",
            "A bare podSelector in `from` only matches Pods in the policy's own namespace.",
            C9_FLOW,
        ),
        Q(
            "In one `from` entry, `namespaceSelector` and `podSelector` are in the same list item. How are they combined?",
            ["OR", "AND", "Only the first is used", "It is invalid"],
            "b",
            "Same item = AND; separate list items = OR. One dash makes a big difference.",
            C9_FLOW,
        ),
    ],
    "09-worker-kubelet-recovery": [
        Q(
            "A worker is NotReady. Which pair of commands on that node shows why?",
            [
                "kubectl get pods; kubectl logs",
                "systemctl status kubelet; journalctl -u kubelet",
                "crictl images; crictl rmi",
                "kubeadm init; kubeadm join",
            ],
            "b",
            "The node agent reports readiness; its service status and journal tell you what broke.",
            C9_HABITS,
        ),
        Q(
            "You fixed the kubelet's config file. What else is required?",
            [
                "Nothing; it reloads automatically",
                "`systemctl restart kubelet` (and `daemon-reload` if a unit file changed)",
                "Reboot the control plane",
                "Delete the Node object",
            ],
            "b",
            "The kubelet reads its config at startup.",
            C9_HABITS,
        ),
    ],
    # ------------------------------------------------------------------ Chapter 10
    "10-lightning-lab-1": [
        Q(
            "A task asks for a ServiceAccount that can get Pods in one namespace. What is the fastest correct set?",
            [
                "A ClusterRole and ClusterRoleBinding",
                "`kubectl create sa`, `kubectl create role --verb=get --resource=pods`, `kubectl create rolebinding --serviceaccount=ns:sa`",
                "Edit the default ServiceAccount",
                "A NetworkPolicy",
            ],
            "b",
            "Three imperative commands, then confirm with `kubectl auth can-i --as=system:serviceaccount:ns:sa`.",
            C10_SPEED,
        ),
        Q(
            "In Exam Mode, why check each task's result before moving on?",
            [
                "Hints are free after a check",
                "There is no Mentor or hint to catch a typo later, and work after time expires does not count",
                "The timer pauses while checking",
                "It doubles XP",
            ],
            "b",
            "A ten-second `get` now saves a lost task later.",
            C10_LOOP,
        ),
    ],
    "10-lightning-lab-2": [
        Q(
            "A PVC in a speed task stays Pending. What do you compare first?",
            [
                "Its labels",
                "storageClassName, access mode and size against the PV or StorageClass",
                "The Pod's restartPolicy",
                "The node's CPU",
            ],
            "b",
            "Binding depends on class, access mode and capacity.",
            C10_LOOP,
        ),
        Q(
            "What is the quickest way to pin a Pod to `cka-worker` in a timed task?",
            [
                "Add a nodeSelector on kubernetes.io/hostname: cka-worker (or set nodeName)",
                "Taint every other node",
                "Create a custom scheduler",
                "Cordon the control plane",
            ],
            "a",
            "The built-in hostname label works without labelling anything.",
            C10_SPEED,
        ),
    ],
    # ------------------------------------------------------------------ Chapter 11
    "11-cka-mock-exam": [
        Q(
            "What does 'passed without hints' mean for `cka readiness`?",
            [
                "You passed with the Mentor only",
                "You reached the pass mark with no hint, Mentor or solution used on that mock",
                "You used one free hint",
                "You passed after the timer",
            ],
            "b",
            "The 'Exam ready' verdict needs an unassisted mock pass.",
            C11_SIM,
        ),
        Q(
            "Halfway through a mock you have 40% banked. What is the best plan?",
            [
                "Restart the mock",
                "Keep taking quick wins, flag long tasks and return to them at the end",
                "Spend the rest on the hardest task",
                "Stop and review notes",
            ],
            "b",
            "Points come from breadth first; revisit the flagged tasks with the time left.",
            C11_TIME,
        ),
    ],
    "11-cka-mock-exam-b": [
        Q(
            "A mock task names a namespace that does not exist yet. What should you do?",
            [
                "Use default instead",
                "Create it, then put every object of the task in it",
                "Skip the task",
                "Ask the proctor",
            ],
            "b",
            "Graders look in the namespace the task names; wrong namespace scores zero.",
            C11_DISC,
        ),
        Q(
            "After a failed mock, which signal tells you what to study next?",
            [
                "Total XP",
                "The failed objectives and the weakest domain in `cka readiness`",
                "Your streak",
                "The order of tasks",
            ],
            "b",
            "Map each failed task to its domain, redo that chapter's labs, then retake.",
            C11_TIME,
        ),
    ],
    # ------------------------------------------------------------------ Missions added in phase 2
    "05-etcd-live-cutover": [
        Q(
            "After `etcdutl snapshot restore ... --data-dir /var/lib/etcd-from-backup`, what makes etcd actually serve the restored data?",
            [
                "Nothing; etcd notices the new directory automatically",
                "Pointing the etcd-data hostPath in the etcd static Pod manifest at the new directory",
                "Running `etcdctl member add`",
                "Restarting the kube-apiserver Pod",
            ],
            "b",
            "Restore only writes files. The cutover is the manifest edit; the kubelet then restarts etcd on the new data.",
            C5_CUTOVER,
        ),
        Q(
            "Why pass `--bump-revision` with `--mark-compacted` when restoring a live cluster?",
            [
                "It makes the snapshot smaller",
                "It encrypts the restored data",
                "It moves etcd's revision forward so watchers re-list instead of missing changes",
                "It is required to restore over the live data directory",
            ],
            "c",
            "Without a bump, revisions go backwards and informers holding newer resourceVersions can miss updates.",
            C5_CUTOVER,
        ),
    ],
    "06-clusterroles-serviceaccounts": [
        Q(
            "You bind the built-in ClusterRole `view` with a RoleBinding in namespace `team-a`. Where does the access apply?",
            ["In every namespace", "Only in `team-a`", "Only to cluster-scoped resources", "Nowhere: RoleBindings cannot reference ClusterRoles"],
            "b",
            "The binding decides the scope: a RoleBinding limits a ClusterRole's rules to its own namespace.",
            C6_MODEL,
        ),
        Q(
            "Which command mints a short-lived token for ServiceAccount `bot` in namespace `ops`?",
            [
                "kubectl -n ops create token bot --duration=10m",
                "kubectl -n ops get secret bot-token -o yaml",
                "kubectl -n ops create secret token bot",
                "kubectl -n ops describe sa bot",
            ],
            "a",
            "`kubectl create token` uses the TokenRequest API; no long-lived token Secret is created.",
            C6_CMD,
        ),
    ],
    "06-registry-secrets-cert-audit": [
        Q(
            "How can every new Pod in a namespace pull from a private registry without editing each Pod spec?",
            [
                "Label the namespace with the registry name",
                "Add the pull Secret to the `imagePullSecrets` of the namespace's `default` ServiceAccount",
                "Mount the Secret into the kubelet",
                "Set `imagePullPolicy: Always`",
            ],
            "b",
            "ServiceAccount admission copies the ServiceAccount's imagePullSecrets into Pods that use it.",
            C6_ESS,
        ),
        Q(
            "A client gets `x509: certificate is valid for kubernetes, kubernetes.default, not api.nebula.lan`. What is wrong?",
            [
                "The client's token expired",
                "The API server's serving certificate has no SAN for the name the client used",
                "RBAC denies the request",
                "The CA bundle is in the wrong format",
            ],
            "b",
            "Serving certificates must list every DNS name and IP clients connect to in their Subject Alternative Names.",
            C6_PKI,
        ),
    ],
    "08-nodeport-external-egress": [
        Q(
            "A Service has no `spec.selector`. How does it get backends?",
            [
                "The EndpointSlice controller picks Pods with matching names",
                "You create an Endpoints object (same name) or an EndpointSlice labelled with the Service name",
                "It forwards to every Pod in the namespace",
                "It cannot have backends",
            ],
            "b",
            "Selectorless Services are how you give an external system a stable in-cluster DNS name.",
            C8_SVC,
        ),
        Q(
            "An egress NetworkPolicy allows only TCP 80 to `app=shop`. Why do the selected Pods fail to reach `http://shop`?",
            [
                "NodePort Services ignore NetworkPolicy",
                "DNS lookups (port 53) are now blocked too, so the name never resolves",
                "Egress policies need an ingress rule as well",
                "Port 80 must be written as a named port",
            ],
            "b",
            "Once egress is restricted, DNS is just another destination: allow UDP/TCP 53 to kube-system.",
            C8_SVC,
        ),
    ],
    "08-operator-reconcile": [
        Q(
            "A controller's `PATCH .../beacons/aurora/status` returns 404 although `kubectl get beacon aurora` works. Most likely cause?",
            [
                "The controller lacks RBAC",
                "The CRD does not enable the `status` subresource",
                "The Beacon is in another namespace",
                "The CRD is cluster-scoped",
            ],
            "b",
            "`/status` only exists when `subresources.status` is set on the CRD version.",
            C8_OPS,
        ),
        Q(
            "Which RBAC rule lets an operator update only the status of `beacons.ops.nebula.io` objects?",
            [
                "apiGroups [\"\"], resources [\"beacons\"], verbs [\"patch\"]",
                "apiGroups [\"ops.nebula.io\"], resources [\"beacons/status\"], verbs [\"patch\"]",
                "apiGroups [\"ops.nebula.io\"], resources [\"status\"], verbs [\"update\"]",
                "apiGroups [\"apiextensions.k8s.io\"], resources [\"customresourcedefinitions\"], verbs [\"patch\"]",
            ],
            "b",
            "Custom resources use their own API group, and subresources are written as `<plural>/<subresource>`.",
            C8_OPS,
        ),
    ],
    "09-storage-log-forensics": [
        Q(
            "A PVC stays Pending and `describe` says `storageclass \"standrad\" not found`. How do you fix it?",
            [
                "kubectl edit the PVC's storageClassName",
                "Delete and re-create the PVC with the correct storageClassName",
                "Create a PV named standrad",
                "Restart the provisioner",
            ],
            "b",
            "`spec.storageClassName` is immutable on a PVC, so you re-create the claim (the Pod picks it up by name).",
            C9_FLOW,
        ),
        Q(
            "A container is in CrashLoopBackOff and `kubectl logs` only shows `starting`. Where is the real error?",
            [
                "kubectl get events --all-namespaces",
                "kubectl logs <pod> --previous",
                "kubectl describe node",
                "kubectl top pod",
            ],
            "b",
            "`--previous` prints the output of the last crashed instance of the container.",
            C9_CMD,
        ),
    ],
    "09-apiserver-kcm-recovery": [
        Q(
            "`kubectl` gets `connection refused` from the API server. Which tool still shows the failing control-plane containers?",
            ["kubectl get pods -n kube-system", "crictl ps -a on the control-plane node", "kubectl describe node", "helm status"],
            "b",
            "Static Pods are run by the kubelet; `crictl ps -a`, `crictl logs` and `/var/log/pods` work without the API.",
            C9_HABITS,
        ),
        Q(
            "Deployments are accepted but never get ReplicaSets or Pods. Which component is most likely down?",
            ["kube-scheduler", "kube-controller-manager", "kube-proxy", "CoreDNS"],
            "b",
            "The Deployment and ReplicaSet controllers live in kube-controller-manager; the scheduler only places Pods that exist.",
            C9_SYMPTOM,
        ),
    ],
    "09-kubelet-config-kube-proxy": [
        Q(
            "A worker's kubelet keeps restarting. Where do you find the reason?",
            ["kubectl logs kubelet", "journalctl -u kubelet on that node", "kubectl get events -n kube-system", "/var/log/pods on the control plane"],
            "b",
            "The kubelet is a systemd service, not a Pod; its own logs are in the journal.",
            C9_SYMPTOM,
        ),
        Q(
            "A DaemonSet rollout is stuck with one Pod in ImagePullBackOff. What is the quickest safe fix?",
            [
                "Delete the DaemonSet",
                "`kubectl rollout undo ds/<name>` (or set the image back to a valid tag)",
                "Cordon the node",
                "Increase maxUnavailable to 100%",
            ],
            "b",
            "Rolling back the Pod template replaces the broken Pod with the last working revision.",
            C9_HABITS,
        ),
    ],
}

"""Non-graded multiple-choice concept quizzes per curriculum chapter."""

from __future__ import annotations

from pydantic import BaseModel, Field


class QuizQuestion(BaseModel):
    """A single multiple-choice question with a 0-based answer index and one-line explanation."""

    prompt: str
    options: list[str] = Field(min_length=3, max_length=5)
    answer_index: int = Field(ge=0)
    explanation: str


class ChapterQuiz(BaseModel):
    """Collection of 3 to 5 concept questions for a curriculum chapter."""

    chapter: int
    title: str
    questions: list[QuizQuestion] = Field(min_length=3, max_length=5)


class QuestionFeedback(BaseModel):
    """Per-question check result returned by `grade_quiz`."""

    index: int
    prompt: str
    selected_index: int | None
    correct_index: int
    correct: bool
    explanation: str


class QuizResult(BaseModel):
    """Non-graded quiz summary (never alters XP or SQLite progress)."""

    chapter: int
    title: str
    correct_count: int
    total_count: int
    feedback: list[QuestionFeedback]


QUIZZES: dict[int, ChapterQuiz] = {
    1: ChapterQuiz(
        chapter=1,
        title="Core Concepts",
        questions=[
            QuizQuestion(
                prompt="Which control plane component validates API requests and persists cluster state to etcd?",
                options=[
                    "kube-scheduler",
                    "kube-apiserver",
                    "kube-controller-manager",
                    "kubelet",
                ],
                answer_index=1,
                explanation="All clients and internal controllers talk solely to `kube-apiserver`, which validates requests and writes to etcd.",
            ),
            QuizQuestion(
                prompt="What does `kubectl run web --image=nginx:1.27-alpine --dry-run=client -o yaml` do?",
                options=[
                    "Creates the Pod in the default namespace and prints its status",
                    "Sends the manifest to the API server for validation without saving it",
                    "Generates and prints the Pod YAML locally without touching the cluster",
                    "Runs the Pod temporarily and deletes it immediately after exit",
                ],
                answer_index=2,
                explanation="`--dry-run=client -o yaml` (`$do`) renders valid starter YAML locally in milliseconds with zero cluster writes.",
            ),
            QuizQuestion(
                prompt="Why does a Deployment recover when a Pod crashes and disappears, whereas a bare Pod does not?",
                options=[
                    "Deployments run pods inside kube-system with higher restart priority",
                    "The ReplicaSet controller continuously reconciles running Pods back to `spec.replicas`",
                    "kubelet keeps an offline snapshot of Deployment Pods on every worker",
                    "Services automatically recreate Pods when endpoints drop to zero",
                ],
                answer_index=1,
                explanation="Deployments manage ReplicaSets whose control loop watches actual vs desired Pod count and replaces missing Pods.",
            ),
            QuizQuestion(
                prompt="Which `kubectl` output flag extracts a single field or sorted list directly for scripting/exam files?",
                options=[
                    "-o describe",
                    "-o jsonpath='{...}'",
                    "-o events",
                    "--explain",
                ],
                answer_index=1,
                explanation="`-o jsonpath` (and `-o custom-columns`) formats exact API fields cleanly without manual editing.",
            ),
        ],
    ),
    2: ChapterQuiz(
        chapter=2,
        title="Scheduling",
        questions=[
            QuizQuestion(
                prompt="If a Pod manifest sets `spec.nodeName: cka-worker2`, what role does `kube-scheduler` play?",
                options=[
                    "It still checks taints and affinity before approving placement",
                    "It skips scheduling the Pod because `nodeName` already binds it directly to that node",
                    "It redirects the Pod to the least-loaded worker node instead",
                    "It rejects the Pod unless `schedulerName` is also cleared",
                ],
                answer_index=1,
                explanation="Setting `spec.nodeName` bypasses `kube-scheduler` completely; the target node's kubelet picks up the Pod directly.",
            ),
            QuizQuestion(
                prompt="You add taint `workload=gpu:NoSchedule` to `cka-worker2`. What happens to existing non-tolerating Pods already running there?",
                options=[
                    "They are immediately evicted",
                    "They continue running; only new non-tolerating Pods are blocked from scheduling there",
                    "They are converted to Static Pods",
                    "They stay running for 60 seconds and then terminate",
                ],
                answer_index=1,
                explanation="`NoSchedule` blocks new placement only; eviction of running Pods requires the `NoExecute` taint effect.",
            ),
            QuizQuestion(
                prompt="Why do control-plane nodes normally stay free of application Pods, and how does a cluster-wide DaemonSet run on them anyway?",
                options=[
                    "Control-plane nodes have `NoSchedule` taints; the DaemonSet adds a matching toleration",
                    "Control-plane nodes disable kubelet; DaemonSets bypass kubelet",
                    "DaemonSets use `nodeName` on every node automatically",
                    "Only Pods in the `default` namespace can schedule on control-plane nodes",
                ],
                answer_index=0,
                explanation="A matching toleration for `node-role.kubernetes.io/control-plane:NoSchedule` allows DaemonSet Pods onto the control plane.",
            ),
            QuizQuestion(
                prompt="In a namespace guarded by a `ResourceQuota` for CPU and memory, what injects default requests/limits when a Pod omits them?",
                options=[
                    "PriorityClass",
                    "LimitRange",
                    "HorizontalPodAutoscaler",
                    "NetworkPolicy",
                ],
                answer_index=1,
                explanation="`LimitRange` sets per-container default `requests` and `limits` at admission time so Pods satisfy `ResourceQuota`.",
            ),
        ],
    ),
    3: ChapterQuiz(
        chapter=3,
        title="Logging & Monitoring",
        questions=[
            QuizQuestion(
                prompt="Why can `kubectl top pods` return an error right after a Pod starts even when Metrics Server is healthy?",
                options=[
                    "Metrics Server only tracks Deployments, never bare Pods",
                    "Metrics Server polls kubelets periodically (~15s), so brand-new Pods need one scrape window",
                    "Metrics Server requires a LoadBalancer Service to expose metrics",
                    "You must pass `--all-containers` to `kubectl top`",
                ],
                answer_index=1,
                explanation="Metrics Server scrapes cAdvisor metrics from kubelets on a short interval rather than instantaneously on creation.",
            ),
            QuizQuestion(
                prompt="Pod `shipper` runs containers `app` and `sidecar`. How do you inspect logs from the crashed previous instance of `app`?",
                options=[
                    "kubectl logs shipper --all-containers",
                    "kubectl logs shipper -c app --previous",
                    "kubectl describe pod shipper --logs",
                    "kubectl top pod shipper -c app",
                ],
                answer_index=1,
                explanation="`-c <container>` selects the container in a multi-container Pod, and `--previous` (`-p`) fetches the prior terminated instance.",
            ),
            QuizQuestion(
                prompt="Which container field is mandatory for a CPU-utilization `HorizontalPodAutoscaler` to compute scale targets?",
                options=[
                    "resources.limits.ephemeral-storage",
                    "resources.requests.cpu",
                    "livenessProbe.periodSeconds",
                    "restartPolicy: Always",
                ],
                answer_index=1,
                explanation="HPA percentage targets compare live CPU usage against each container's `resources.requests.cpu`.",
            ),
            QuizQuestion(
                prompt="When a Pod enters `CrashLoopBackOff`, what does that status actually mean?",
                options=[
                    "The container image could not be pulled from the registry",
                    "No node had enough memory to schedule the Pod",
                    "The container started, exited repeatedly, and kubelet is applying exponential backoff between restarts",
                    "A NetworkPolicy is blocking kubelet health probes",
                ],
                answer_index=2,
                explanation="`CrashLoopBackOff` means the container keeps exiting non-zero (or completing when RestartPolicy=Always) and kubelet delays restarts.",
            ),
        ],
    ),
    4: ChapterQuiz(
        chapter=4,
        title="Application Lifecycle Management",
        questions=[
            QuizQuestion(
                prompt="In the Deployment object hierarchy, which resource directly creates and owns the individual Pods for a specific version?",
                options=[
                    "Service",
                    "ReplicaSet",
                    "ConfigMap",
                    "Endpoints",
                ],
                answer_index=1,
                explanation="Deployment -> ReplicaSet -> Pod: each Deployment rollout creates a new ReplicaSet that owns that revision's Pods.",
            ),
            QuizQuestion(
                prompt="You rolled out a broken image tag to Deployment `web`. Which command immediately restores the previous working ReplicaSet?",
                options=[
                    "kubectl rollout restart deploy/web",
                    "kubectl rollout undo deploy/web",
                    "kubectl scale deploy/web --replicas=0",
                    "kubectl replace deploy/web --force",
                ],
                answer_index=1,
                explanation="`kubectl rollout undo` shifts replicas back to the previous ReplicaSet revision and records a new revision number.",
            ),
            QuizQuestion(
                prompt="How do you declare a Kubernetes 1.29+ native sidecar container in a Pod spec?",
                options=[
                    "Place it in `spec.containers` with `sidecar: true`",
                    "Place it in `spec.initContainers` with `restartPolicy: Always`",
                    "Place it in `spec.ephemeralContainers` with `restartPolicy: Always`",
                    "Annotate the Pod with `kubernetes.io/sidecar`",
                ],
                answer_index=1,
                explanation="Native sidecars live in `spec.initContainers` with `restartPolicy: Always` so they start first and stay alive with the app.",
            ),
            QuizQuestion(
                prompt="What does `kubectl apply -k overlays/prod` do?",
                options=[
                    "Installs a Helm release named `prod`",
                    "Runs Kustomize to render base + `prod` overlay patches and applies the resulting manifests",
                    "Deletes all resources missing from `overlays/prod`",
                    "Validates YAML syntax locally without contacting the cluster",
                ],
                answer_index=1,
                explanation="`-k` invokes built-in Kustomize to compose `kustomization.yaml` bases and overlays before applying to the API server.",
            ),
        ],
    ),
    5: ChapterQuiz(
        chapter=5,
        title="Cluster Maintenance",
        questions=[
            QuizQuestion(
                prompt="How does `kubectl drain cka-worker` differ from `kubectl cordon cka-worker`?",
                options=[
                    "`cordon` deletes the node object; `drain` shuts down the VM",
                    "`cordon` blocks new Pods only; `drain` marks unschedulable AND safely evicts existing Pods",
                    "`drain` upgrades kubelet automatically after eviction",
                    "There is no difference; `cordon` is an alias for `drain`",
                ],
                answer_index=1,
                explanation="Use `cordon` to freeze new scheduling, and `drain` to evacuate running Pods before maintenance.",
            ),
            QuizQuestion(
                prompt="Why does `kubectl drain` typically require `--ignore-daemonsets`?",
                options=[
                    "DaemonSets run on the control plane only",
                    "DaemonSet Pods are pinned to each node by the DaemonSet controller and cannot be moved elsewhere",
                    "DaemonSet Pods ignore namespaces during eviction",
                    "`--ignore-daemonsets` automatically deletes the DaemonSet",
                ],
                answer_index=1,
                explanation="Because a DaemonSet controller immediately recreates evicted Pods on that node, `drain` asks for `--ignore-daemonsets`.",
            ),
            QuizQuestion(
                prompt="On Kubernetes 1.31+ with a distroless etcd image, which command performs an offline etcd snapshot restore?",
                options=[
                    "kubectl etcd restore --file=snap.db",
                    "etcdutl snapshot restore snap.db --data-dir=/var/lib/etcd-restored",
                    "kubeadm etcd snapshot load snap.db",
                    "crictl exec etcd sh -c 'etcdctl restore'",
                ],
                answer_index=1,
                explanation="`etcdutl` handles offline snapshot verification and restore on the node because distroless etcd containers have no shell.",
            ),
            QuizQuestion(
                prompt="Which command on `cka-control-plane` checks when control-plane TLS certificates will expire?",
                options=[
                    "kubectl get csr --expiration",
                    "kubeadm certs check-expiration",
                    "openssl x509 --all",
                    "systemctl status kube-apiserver --certs",
                ],
                answer_index=1,
                explanation="`kubeadm certs check-expiration` prints every control-plane PKI certificate's remaining lifetime and CA.",
            ),
        ],
    ),
    6: ChapterQuiz(
        chapter=6,
        title="Security",
        questions=[
            QuizQuestion(
                prompt="Which combination grants a ServiceAccount permission to read Secrets only inside namespace `payments`?",
                options=[
                    "ClusterRole + ClusterRoleBinding",
                    "Role + RoleBinding in `payments`",
                    "ServiceAccount + NetworkPolicy",
                    "SecurityContext + LimitRange",
                ],
                answer_index=1,
                explanation="`Role` defines namespaced rules and `RoleBinding` binds them to a subject strictly within that single namespace.",
            ),
            QuizQuestion(
                prompt="How do you verify from your terminal whether ServiceAccount `bot` in namespace `ops` can list Pods?",
                options=[
                    "kubectl get rolebinding -n ops --verify",
                    "kubectl auth can-i list pods --as=system:serviceaccount:ops:bot -n ops",
                    "kubectl describe sa bot -n ops",
                    "kubectl config test-auth bot",
                ],
                answer_index=1,
                explanation="`kubectl auth can-i ... --as=system:serviceaccount:<ns>:<sa>` asks the API server's authorization engine directly.",
            ),
            QuizQuestion(
                prompt="Once a NetworkPolicy with `policyTypes: [Ingress]` selects a Pod, what happens to Pod traffic not matched by its `ingress` rules?",
                options=[
                    "Unmatched traffic is allowed unless an explicit `deny` rule exists",
                    "All unmatched ingress traffic to that selected Pod is blocked by the CNI",
                    "Traffic is redirected to CoreDNS",
                    "Only traffic from `kube-system` is blocked",
                ],
                answer_index=1,
                explanation="NetworkPolicies are additive allowlists: once any Ingress policy selects a Pod, everything not allowed is denied.",
            ),
            QuizQuestion(
                prompt="Which `securityContext` field prevents a process inside a container from gaining more privileges than its parent process?",
                options=[
                    "runAsGroup: 0",
                    "allowPrivilegeEscalation: false",
                    "privileged: true",
                    "hostNetwork: false",
                ],
                answer_index=1,
                explanation="`allowPrivilegeEscalation: false` sets `no_new_privs` on the container process (typically paired with `capabilities.drop: [\"ALL\"]`).",
            ),
        ],
    ),
    7: ChapterQuiz(
        chapter=7,
        title="Storage",
        questions=[
            QuizQuestion(
                prompt="For a static `PersistentVolumeClaim` to bind to a `PersistentVolume`, which fields must be compatible?",
                options=[
                    "Pod name and container image",
                    "`storageClassName`, `accessModes`, and PV capacity >= PVC request",
                    "`volumeMode` and namespace name",
                    "Node hostname and labels only",
                ],
                answer_index=1,
                explanation="A PVC binds only when `storageClassName` matches, `accessModes` are supported, and the PV offers at least the requested size.",
            ),
            QuizQuestion(
                prompt="Why does a PVC using a StorageClass with `volumeBindingMode: WaitForFirstConsumer` stay `Pending` right after creation?",
                options=[
                    "The StorageClass provisioner crashed",
                    "Binding intentionally waits until a Pod mounts the PVC so the volume is created on the Pod's scheduled node",
                    "WaitForFirstConsumer requires manual approval by an admin",
                    "Only `ReadWriteMany` PVCs bind before a Pod starts",
                ],
                answer_index=1,
                explanation="Delaying binding until a consumer Pod is scheduled prevents creating local storage on a node where the Pod cannot run.",
            ),
            QuizQuestion(
                prompt="A `Retain` PersistentVolume's PVC was deleted. What status does the PV show, and can another PVC immediately reuse it?",
                options=[
                    "`Available` — any matching PVC binds immediately",
                    "`Released` — data is preserved, and new PVCs cannot bind until `spec.claimRef` is cleared or the PV is recreated",
                    "`Deleted` — Kubernetes automatically wipes the disk",
                    "`Bound` — the PV stays attached to the old Pod",
                ],
                answer_index=1,
                explanation="`Released` protects retained data from accidental re-binding to a different claim until an administrator intervenes.",
            ),
            QuizQuestion(
                prompt="How do you specify a PersistentVolumeClaim inside a Pod manifest?",
                options=[
                    "Set `spec.claimName` at the Pod top level",
                    "Declare a `persistentVolumeClaim` entry under `spec.volumes` and attach it via `container.volumeMounts`",
                    "Pass the PVC name as an environment variable",
                    "Attach the PV name directly inside `container.ports`",
                ],
                answer_index=1,
                explanation="Pods reference the PVC (never the PV directly) via `spec.volumes[*].persistentVolumeClaim.claimName` plus `volumeMounts`.",
            ),
        ],
    ),
    8: ChapterQuiz(
        chapter=8,
        title="Networking",
        questions=[
            QuizQuestion(
                prompt="Service `api-svc` exists on port 80, but `kubectl get endpoints api-svc` shows `<none>`. What should you check first?",
                options=[
                    "Whether `api-svc` has an IngressClass",
                    "Whether Ready Pods exist whose labels match `api-svc`'s `spec.selector`",
                    "Whether etcd has a snapshot saved",
                    "Whether the node has a `NoExecute` taint",
                ],
                answer_index=1,
                explanation="Services populate Endpoints dynamically from Ready Pods matching every key-value pair in `spec.selector`.",
            ),
            QuizQuestion(
                prompt="From a Pod in namespace `web`, what is the full cluster DNS name for Service `db` in namespace `data`?",
                options=[
                    "db.web.pod.cluster.local",
                    "db.data.svc.cluster.local",
                    "data.db.cluster.internal",
                    "svc.db.data.local",
                ],
                answer_index=1,
                explanation="CoreDNS resolves Services at `<service>.<namespace>.svc.cluster.local` across namespaces.",
            ),
            QuizQuestion(
                prompt="In Kubernetes Gateway API, how do `GatewayClass`, `Gateway`, and `HTTPRoute` connect?",
                options=[
                    "`HTTPRoute` attaches to `Gateway` (`parentRefs`), and `Gateway` references `GatewayClass` (`gatewayClassName`)",
                    "`GatewayClass` lists backend Pods directly",
                    "`Gateway` replaces `Service` and removes the need for `ClusterIP`",
                    "`HTTPRoute` defines a CNI plugin for Pod IP allocation",
                ],
                answer_index=0,
                explanation="GatewayClass defines the controller, Gateway instantiates listeners, and HTTPRoute attaches to Gateway to route to Services.",
            ),
            QuizQuestion(
                prompt="What changes immediately after you apply a valid `CustomResourceDefinition` (CRD)?",
                options=[
                    "A new Deployment controller starts automatically in `kube-system`",
                    "The API server registers the new REST resource kind so `kubectl get/apply` works on custom objects",
                    "All nodes reboot to load the new CNI binary",
                    "CoreDNS restarts to expose the CRD name",
                ],
                answer_index=1,
                explanation="A CRD extends the Kubernetes API surface dynamically; adding reconciliation logic requires a custom controller.",
            ),
        ],
    ),
    9: ChapterQuiz(
        chapter=9,
        title="Troubleshooting",
        questions=[
            QuizQuestion(
                prompt="A newly created Pod stays `Pending` indefinitely. Which step narrows the cause down fastest?",
                options=[
                    "Restart Docker/containerd on every worker immediately",
                    "Run `kubectl describe pod <name>` and read `Events` (plus check `kube-scheduler` in `kube-system`)",
                    "Delete and recreate the namespace",
                    "Run `kubectl logs <name>` (even before a container runs)",
                ],
                answer_index=1,
                explanation="`Pending` means scheduling hasn't succeeded: `describe pod` Events show taints/resources/cordon, or `kube-system` shows a dead scheduler.",
            ),
            QuizQuestion(
                prompt="You fixed an invalid flag in `/etc/kubernetes/manifests/kube-scheduler.yaml` on `cka-control-plane`. What restarts the Pod?",
                options=[
                    "You must run `kubectl apply -f /etc/kubernetes/manifests/kube-scheduler.yaml`",
                    "The control-plane `kubelet` watches `/etc/kubernetes/manifests` and recreates the static Pod automatically",
                    "`kube-controller-manager` watches `/etc/kubernetes/manifests`",
                    "You must run `kubeadm init phase control-plane`",
                ],
                answer_index=1,
                explanation="Static Pods are owned directly by `kubelet`, which reconciles `/etc/kubernetes/manifests/*.yaml` automatically within seconds.",
            ),
            QuizQuestion(
                prompt="A worker node shows `NotReady` in `kubectl get nodes`. What is the standard first triage sequence on that node?",
                options=[
                    "Check `systemctl status kubelet` and `journalctl -u kubelet -n 50 --no-pager`",
                    "Delete the Node object with `kubectl delete node`",
                    "Restart CoreDNS in `kube-system`",
                    "Run `etcdutl snapshot status` on the worker node",
                ],
                answer_index=0,
                explanation="When a node goes `NotReady`, inspect the node agent (`kubelet`) status and journal logs right on that worker.",
            ),
            QuizQuestion(
                prompt="When debugging a broken application behind a Service, which top-to-bottom check isolates Pod vs Service vs NetworkPolicy?",
                options=[
                    "Check Service endpoints -> Pod Ready/logs -> test curl from a probe Pod (verifying NetworkPolicy/CoreDNS)",
                    "Only inspect `kubeadm certs check-expiration`",
                    "Recreate the StorageClass first",
                    "Scale CoreDNS to 0 and back to 1",
                ],
                answer_index=0,
                explanation="Follow the traffic path: Endpoints show matching Ready Pods; Pod describe/logs explain app crashes; probe curl isolates DNS/NetPol.",
            ),
        ],
    ),
    10: ChapterQuiz(
        chapter=10,
        title="Lightning Labs Strategy",
        questions=[
            QuizQuestion(
                prompt="In Exam Mode (`exam_mode: true`), what happens if you finish every task after the `par_minutes` clock runs out?",
                options=[
                    "You still pass, only losing the +20% speed bonus",
                    "The attempt fails (`overtime: true`), because work after time expires does not count",
                    "The clock pauses automatically while `cka check` runs",
                    "Only Tier-3 hints are locked after overtime",
                ],
                answer_index=1,
                explanation="Just like the real CKA exam window, submitting past the exam clock counts as failed; reset and aim inside par.",
            ),
            QuizQuestion(
                prompt="Which shell setup from `eval \"$(cka env)\"` eliminates slow YAML boilerplate during speed drills?",
                options=[
                    "`k` (`kubectl`) combined with `$do` (`--dry-run=client -o yaml`)",
                    "`cka pause` before every command",
                    "`kubectl proxy --port=8080`",
                    "`helm template --all`",
                ],
                answer_index=0,
                explanation="`k run ... $do > pod.yaml` or imperative `k create/expose/scale` finishes simple tasks in seconds.",
            ),
            QuizQuestion(
                prompt="Why does `cka start` keep your active kubectl namespace on `default` instead of switching it automatically?",
                options=[
                    "Kind does not support non-default namespaces",
                    "To train exam muscle memory: forgetting `-n <namespace>` is one of the costliest CKA mistakes",
                    "Namespaces cannot be set inside kubeconfig contexts",
                    "Only ClusterRoles work when the context namespace is `default`",
                ],
                answer_index=1,
                explanation="Every exam question can target a different namespace (or cluster); passing `-n` explicitly prevents silent misplacement.",
            ),
        ],
    ),
    11: ChapterQuiz(
        chapter=11,
        title="CKA Mock Exam Strategy",
        questions=[
            QuizQuestion(
                prompt="In a 120-minute mock exam with 16+ weighted objectives and a 66% pass bar, what is the smartest response if one task stalls past ~7 minutes?",
                options=[
                    "Spend 30 minutes debugging it until it passes before moving on",
                    "Note the task number, move on to capture straightforward points first, and revisit at the end",
                    "Immediately unlock hints with `--force` on the first hurdle",
                    "Reset the entire mock exam and start over",
                ],
                answer_index=1,
                explanation="A single stuck task is rarely worth more than 2–3 tasks you haven't read yet; triage and protect your total score.",
            ),
            QuizQuestion(
                prompt="With hints and the Mentor locked during a mock exam, how should you verify your own work before moving to the next task?",
                options=[
                    "Assume `kubectl apply` printed `created`, so the task must work",
                    "Verify live state directly (`get`, `describe`, `auth can-i`, `rollout status`, or a curl test pod) against every name in the prompt",
                    "Wait 10 minutes without checking",
                    "Inspect `~/.cka-mission-control/progress.db`",
                ],
                answer_index=1,
                explanation="The grader checks live cluster outcomes; confirming Running/Ready/Bound/allowed yourself catches typos immediately.",
            ),
            QuizQuestion(
                prompt="What is required in `cka readiness` to earn the `'Exam ready'` verdict?",
                options=[
                    "Finish Chapter 1 through Chapter 5 only",
                    "Reach 85%+ exam-weighted readiness AND pass a Chapter 11 mock exam without hints",
                    "Use Tier-3 hints on all labs to confirm every solution",
                    "Score 100% on Chapter 10 Lightning Labs only",
                ],
                answer_index=1,
                explanation="Weighted mastery across all 5 CKA domains plus an unassisted mock exam pass proves true exam readiness.",
            ),
        ],
    ),
}


def get_quiz(chapter: int) -> ChapterQuiz | None:
    """Return the concept quiz for `chapter`, or `None` if no quiz exists for that chapter."""
    return QUIZZES.get(chapter)


def normalize_choice(raw: str, num_options: int) -> int | None:
    """Convert user input (`A`/`a`/`1` .. `D`/`d`/`4`) to a 0-based option index, or `None` if invalid."""
    cleaned = raw.strip().lower()
    if not cleaned:
        return None
    if cleaned.isdigit():
        idx = int(cleaned) - 1
        return idx if 0 <= idx < num_options else None
    if len(cleaned) == 1 and "a" <= cleaned <= "z":
        idx = ord(cleaned) - ord("a")
        return idx if 0 <= idx < num_options else None
    return None


def grade_quiz(quiz: ChapterQuiz, raw_choices: list[str]) -> QuizResult:
    """Compare learner choices against a chapter quiz without touching XP or the progress database."""
    feedback: list[QuestionFeedback] = []
    correct_count = 0
    for idx, q in enumerate(quiz.questions):
        raw = raw_choices[idx] if idx < len(raw_choices) else ""
        selected = normalize_choice(raw, len(q.options))
        is_correct = selected == q.answer_index
        if is_correct:
            correct_count += 1
        feedback.append(
            QuestionFeedback(
                index=idx + 1,
                prompt=q.prompt,
                selected_index=selected,
                correct_index=q.answer_index,
                correct=is_correct,
                explanation=q.explanation,
            )
        )
    return QuizResult(
        chapter=quiz.chapter,
        title=quiz.title,
        correct_count=correct_count,
        total_count=len(quiz.questions),
        feedback=feedback,
    )

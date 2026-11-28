from __future__ import annotations

CHEATSHEET_SECTIONS = [
    {
        "id": "exam-shell",
        "title": "1. Exam Shell, Node SSH & Resource Pause",
        "items": [
            {
                "label": "Essential Aliases & Dry-Run Variables",
                "cmd": "eval \"$(cka env)\"\n# Sets: alias k=kubectl, export do='--dry-run=client -o yaml', export now='--force --grace-period=0', nssh <node>",
            },
            {
                "label": "SSH into a Cluster Node & Context Switching",
                "cmd": "cka ssh cka-control-plane   # or: nssh cka-worker\nkubectl config use-context kind-cka",
            },
            {
                "label": "Pause & Save RAM/CPU When Taking a Break",
                "cmd": "cka pause    # Freezes mission timer + stops Kind nodes & Podman VM (0 GB RAM)\ncka resume   # Restarts VM + cluster & resumes your mission timer\ncka exit     # Graceful pause + clean exit",
            },
        ],
    },
    {
        "id": "imperative",
        "title": "2. Imperative Generators (Save 70% Typing)",
        "items": [
            {
                "label": "Generate Pod / Deployment / Service YAML",
                "cmd": "k -n <ns> run web --image=nginx:1.27-alpine --port=80 $do > pod.yaml\nk -n <ns> create deploy web --image=nginx:1.27-alpine --replicas=3\nk -n <ns> expose deploy web --name=web-svc --port=80 --target-port=80",
            },
            {
                "label": "Create ConfigMap, Secret, Quota & HPA",
                "cmd": "k -n <ns> create cm app-cfg --from-literal=ENV=prod\nk -n <ns> create quota compute-q --hard=pods=4,requests.cpu=1,limits.memory=1Gi\nk -n <ns> autoscale deploy web --cpu-percent=50 --min=2 --max=6",
            },
            {
                "label": "Helm & Kustomize Commands",
                "cmd": "helm install <rel> <chart> -n <ns> --set replicas=2\nhelm upgrade <rel> <chart> -n <ns> --set image.tag=1.27\nk apply -k /path/to/kustomize/overlay",
            },
        ],
    },
    {
        "id": "scheduling",
        "title": "3. Scheduling, Taints & Node Maintenance",
        "items": [
            {
                "label": "Taint & Untaint a Node",
                "cmd": "k taint nodes cka-worker2 workload=gpu:NoSchedule\nk taint nodes cka-worker2 workload=gpu:NoSchedule-",
            },
            {
                "label": "Cordon, Drain & Uncordon",
                "cmd": "k drain cka-worker --ignore-daemonsets --delete-emptydir-data\nk uncordon cka-worker",
            },
        ],
    },
    {
        "id": "rbac-tls",
        "title": "4. RBAC, CSRs & Kubeadm",
        "items": [
            {
                "label": "Create Role, RoleBinding & Verify with auth can-i",
                "cmd": "k -n <ns> create role pod-reader --verb=get,list,watch --resource=pods\nk -n <ns> create rolebinding read-pods --role=pod-reader --serviceaccount=<ns>:<sa>\nk auth can-i get pods --as=system:serviceaccount:<ns>:<sa> -n <ns>",
            },
            {
                "label": "Generate Client Key/CSR & Approve",
                "cmd": "openssl genrsa -out jane.key 2048 && openssl req -new -key jane.key -out jane.csr -subj '/CN=jane/O=devs'\nk certificate approve jane-csr",
            },
            {
                "label": "Kubeadm Certs, Join Token & Upgrade Plan",
                "cmd": "kubeadm certs check-expiration\nkubeadm token create --print-join-command\nkubeadm upgrade plan",
            },
        ],
    },
    {
        "id": "etcd",
        "title": "5. ETCD Backup (`etcdctl`) & Restore (`etcdutl`)",
        "items": [
            {
                "label": "Snapshot Backup (on cka-control-plane — no sh inside distroless etcd!)",
                "cmd": "cka ssh cka-control-plane\nETCDCTL_API=3 etcdctl snapshot save /var/backups/etcd/snap.db \\\n  --endpoints=https://127.0.0.1:2379 \\\n  --cacert=/etc/kubernetes/pki/etcd/ca.crt \\\n  --cert=/etc/kubernetes/pki/etcd/server.crt \\\n  --key=/etc/kubernetes/pki/etcd/server.key",
            },
            {
                "label": "Snapshot Verify & Restore (etcd 3.6+/3.7 uses etcdutl)",
                "cmd": "etcdutl snapshot status /var/backups/etcd/snap.db --write-out=table\netcdutl snapshot restore /var/backups/etcd/snap.db --data-dir=/var/lib/etcd-restored",
            },
        ],
    },
    {
        "id": "jsonpath",
        "title": "6. JSONPath, Custom-Columns & Node Troubleshooting",
        "items": [
            {
                "label": "JSONPath & Custom-Columns Output to File",
                "cmd": "k get nodes -o jsonpath='{.items[*].metadata.name}' > ~/.cka-mission-control/workspace/nodes.txt\nk get pods -A -o custom-columns=POD:.metadata.name,NODE:.spec.nodeName --no-headers",
            },
            {
                "label": "Fix Broken Kubelet on Worker Node",
                "cmd": "cka ssh cka-worker\nsystemctl status kubelet\njournalctl -u kubelet -n 50 --no-pager\nvi /var/lib/kubelet/config.yaml && systemctl daemon-reload && systemctl restart kubelet",
            },
        ],
    },
]

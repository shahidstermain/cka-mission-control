# Troubleshooting

## The one-command installer

Re-run it. Every step that already succeeded is skipped:

```bash
curl -fsSL https://raw.githubusercontent.com/shahidstermain/cka-mission-control/main/scripts/install-mac.sh | bash
```

Or double-click **Start K8s Mission Control** on the Desktop. If the window closed before you could read an error, open `~/.cka-mission-control/ui.log` and scroll the Terminal scrollback. The installer stops on the first real failure and tells you to run it again.

`cka` lands on your PATH via `~/.local/bin`. Open a new Terminal tab if the current one was already open when you installed.

## Quick diagnosis

```bash
cka cluster status          # power state + node table
podman machine list         # is the VM running? is it rootful?
podman ps                   # are cka-control-plane / cka-worker / cka-worker2 up?
kubectl --context kind-cka get nodes
```

## "Cluster 'kind-cka' is not reachable"

| Cause | Fix |
|---|---|
| You paused the session | `cka resume` |
| The Podman VM stopped (reboot, sleep) | `cka cluster up` (idempotent: restarts the VM and nodes) |
| API server still starting after resume | wait 30-60 s; `cka cluster status` |
| Cluster was destroyed | `cka cluster up` (takes the full first-run time again) |

## `cka cluster up` fails

- **`'podman' is not installed`**: `brew install podman kind kubectl helm`.
- **Podman machine exists but isn't rootful.** Multi-node Kind needs rootful. Either `podman machine set --rootful` (machine stopped) or remove it with `podman machine rm` and let bootstrap recreate it.
- **Out of memory / nodes `NotReady`.** The machine needs about 6 GB. `podman machine stop && podman machine set --memory 6144 --cpus 4 && podman machine start`.
- **Image pull failures** (`ImagePullBackOff` for Calico or Metrics Server): check your network/VPN/proxy and re-run `cka cluster up`; it resumes where it left off.
- **A previous half-created cluster.** `cka cluster down` then `cka cluster up`.

## A mission start hangs or is slow

`cka start` first restores the baseline, which deletes the previous mission's namespaces **and waits** for them to terminate (pods can take up to 30 s to stop). The first start after a long session can take a couple of minutes. If a namespace is stuck in `Terminating` for more than a few minutes:

```bash
kubectl --context kind-cka get ns | rg Terminating
kubectl --context kind-cka get all -n <ns>        # find what's holding it
```

then `cka reset` again. If something is persistently wrong, `cka cluster down && cka cluster up` is the nuclear option (your XP is kept).

## `kubectl top` / HPA shows `<unknown>`

Metrics Server needs 1-2 minutes after cluster start (and after a resume) to produce data. Wait, then retry. The HPA mission accounts for this via `selftest_timeout`.

## NetworkPolicy has no effect

Calico must be running: `kubectl -n kube-system get pods | rg calico`. If you recreated the cluster with a different CNI, re-run `cka cluster up` on a fresh cluster (`cka cluster down` first).

## `etcdctl: command not found` on the control plane

The etcd image is distroless, so the bootstrap copies the binaries to `/usr/local/bin` on `cka-control-plane`, and every baseline restore re-installs them. Run `cka reset` to repair. Inside the lab use the paths from the mission (`/etc/kubernetes/pki/etcd/...`).

## Dashboard problems

| Symptom | Fix |
|---|---|
| Blank page / `web/dist` missing | `cd web && npm install && npm run build` (the build output is git-ignored) |
| Port 3847 in use | `cka ui --port 3900` |
| Buttons error with "Session is paused" | press **Resume** (or `cka resume`); checks and the Mentor are disabled while paused |
| Timer looks wrong after a break | the timer freezes on pause; if you closed the laptop without pausing, the wall-clock time counts |
| Shows "Loading campaign…" forever | the API isn't running: start `cka ui` in the activated venv |

## Timer and pause

- Elapsed time is stored in SQLite (`~/.cka-mission-control/progress.db`). Override the location with `CKA_DB_PATH`.
- Closing the terminal without `cka pause` leaves the timer running and the cluster consuming RAM. Use `cka ui --pause-on-exit` if you tend to forget.
- To wipe progress: delete the `progress.db` file (cluster untouched).

## Linux / WSL2

The bootstrap script uses `podman machine`, which is a macOS/Windows concept. On native Linux, Podman runs containers directly: the machine commands are no-ops/failures. A Linux-native bootstrap is **not yet implemented** and contributions are welcome (see [CONTRIBUTING](../CONTRIBUTING.md)). Things to adapt: skip `podman machine` init/start, run Podman rootful (`sudo`) or enable rootless Kind (`systemd` delegation), and keep `KIND_EXPERIMENTAL_PROVIDER=podman`.

## Still stuck?

Open an issue with: OS and version, `podman --version`, `kind --version`, `cka cluster status` output, and the failing command's full output.

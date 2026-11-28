#!/usr/bin/env bash
# One-shot macOS installer and launcher for K8s Mission Control.
# Safe to run again: a second run only wakes the lab and opens the dashboard.
#
#   curl -fsSL https://raw.githubusercontent.com/shahidstermain/cka-mission-control/main/scripts/install-mac.sh | bash
#
# The only prompt you should see is the macOS password dialog, and only on the
# first run (Homebrew and/or the Podman virtual machine).
set -euo pipefail

REPO_URL="https://github.com/shahidstermain/cka-mission-control.git"
STATE_DIR="${HOME}/.cka-mission-control"
PORT=3847
UPDATE=0

usage() {
  cat <<'EOF'
K8s Mission Control — Mac installer

  curl -fsSL https://raw.githubusercontent.com/shahidstermain/cka-mission-control/main/scripts/install-mac.sh | bash

What it does
  1. Installs Homebrew if the Mac does not have it.
  2. Installs Podman, Kind, kubectl, Helm, Python 3.12 and Node.
  3. Clones the lab to ~/cka-mission-control (or uses this checkout).
  4. Creates the 3-node cluster on first run, or wakes it on later runs.
  5. Opens http://127.0.0.1:3847
  6. Puts a "Start K8s Mission Control" icon on your Desktop.

Flags
  --update   git pull, reinstall the CLI, rebuild the dashboard, then start
  --help     show this text

Running it again is the everyday "start studying" button. It does not delete
the cluster, your progress, or an existing Podman machine.
EOF
}

log() { printf '\n\033[1m→ %s\033[0m\n' "$*"; }
say() { printf '  %s\n' "$*"; }
die() { printf '\n\033[31m%s\033[0m\n' "$*" >&2; exit 1; }

on_error() {
  trap - ERR
  local code=$?
  printf '\n\033[31mSetup stopped (exit %s).\033[0m\n' "$code" >&2
  printf 'It is safe to run the same command again; finished steps are skipped.\n' >&2
  if [[ -t 0 ]]; then
    read -r -p "Press Enter to close..." _
  fi
  exit "$code"
}
trap on_error ERR

for arg in "$@"; do
  case "$arg" in
    -h|--help) usage; exit 0 ;;
    --update) UPDATE=1 ;;
    *) die "Unknown option: $arg (try --help)" ;;
  esac
done

[[ "$(uname -s)" == "Darwin" ]] || die "This installer is for macOS. On Linux, follow docs/getting-started.md."

# Never upgrade packages the user already has. A study session should not replace OpenSSL.
export HOMEBREW_NO_AUTO_UPDATE=1
export HOMEBREW_NO_INSTALL_UPGRADE=1
export HOMEBREW_NO_ENV_HINTS=1

mem_gb=$(( $(sysctl -n hw.memsize) / 1024 / 1024 / 1024 ))
free_gb=$(df -g "$HOME" | awk 'NR==2 { print $4 }')
free_gb=${free_gb:-0}
if (( mem_gb < 8 )); then
  say "This Mac has ${mem_gb} GB RAM. The lab VM asks for 6 GB, so keep other heavy apps closed."
fi
if (( free_gb < 15 )); then
  say "Only ${free_gb} GB free on disk. The first run needs about 15 GB for images and the VM."
fi

# --- Homebrew -----------------------------------------------------------------
if [[ -x /opt/homebrew/bin/brew ]]; then
  eval "$(/opt/homebrew/bin/brew shellenv)"
elif [[ -x /usr/local/bin/brew ]]; then
  eval "$(/usr/local/bin/brew shellenv)"
elif command -v brew >/dev/null 2>&1; then
  eval "$(brew shellenv)"
else
  log "Installing Homebrew (macOS will ask for your password)"
  NONINTERACTIVE=1 /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
  if [[ -x /opt/homebrew/bin/brew ]]; then
    eval "$(/opt/homebrew/bin/brew shellenv)"
  else
    eval "$(/usr/local/bin/brew shellenv)"
  fi
fi

install_formula() {
  local formula="$1"
  local bin_name="$2"
  if command -v "$bin_name" >/dev/null 2>&1; then
    return 0
  fi
  log "Installing ${formula}"
  HOMEBREW_NO_AUTO_UPDATE=1 brew install "$formula"
}

# git is needed before we can clone. Xcode CLT (pulled in by Homebrew) usually provides it.
if ! command -v git >/dev/null 2>&1; then
  install_formula git git
fi

# --- Repo ---------------------------------------------------------------------
# When this file is piped into bash, clone first and continue from the checkout
# so later runs and the Desktop icon share one copy.
if [[ "${CKA_INSTALL_INNER:-}" != 1 ]]; then
  if [[ -n "${BASH_SOURCE[0]:-}" && -f "${BASH_SOURCE[0]}" && -f "$(dirname "${BASH_SOURCE[0]}")/../pyproject.toml" ]]; then
    REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
  else
    REPO="${CKA_HOME:-${HOME}/cka-mission-control}"
    if [[ ! -f "${REPO}/pyproject.toml" ]]; then
      log "Downloading K8s Mission Control"
      git clone --depth 1 "$REPO_URL" "$REPO"
    fi
    export CKA_INSTALL_INNER=1
    exec bash "${REPO}/scripts/install-mac.sh" "$@"
  fi
else
  REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
fi

cd "$REPO"
mkdir -p "$STATE_DIR"
printf '%s\n' "$REPO" > "${STATE_DIR}/repo-path"

if (( UPDATE == 1 )) && [[ -d "${REPO}/.git" ]]; then
  log "Updating the lab from GitHub"
  git pull --ff-only
fi

# --- Tools --------------------------------------------------------------------
python_is_new_enough() {
  [[ -n "${1:-}" && -x "$1" ]] || return 1
  "$1" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null
}

find_python() {
  local candidate brew_prefix
  brew_prefix="$(brew --prefix 2>/dev/null | tail -n 1)"
  py_bin=""
  for candidate in \
    "${brew_prefix}/opt/python@3.13/bin/python3.13" \
    "${brew_prefix}/opt/python@3.12/bin/python3.12" \
    "$(command -v python3.13 2>/dev/null || true)" \
    "$(command -v python3.12 2>/dev/null || true)" \
    "$(command -v python3 2>/dev/null || true)"
  do
    if python_is_new_enough "$candidate"; then
      py_bin="$candidate"
      return 0
    fi
  done
  return 1
}

if ! find_python; then
  log "Installing Python 3.12"
  brew install python@3.12
  find_python || die "Python 3.11+ was not found after installing python@3.12."
fi

missing_tools=()
command -v podman >/dev/null 2>&1 || missing_tools+=(podman)
command -v kind >/dev/null 2>&1 || missing_tools+=(kind)
command -v helm >/dev/null 2>&1 || missing_tools+=(helm)
command -v node >/dev/null 2>&1 || missing_tools+=(node)
command -v npm >/dev/null 2>&1 || missing_tools+=(node)
if (( ${#missing_tools[@]} > 0 )); then
  log "Installing ${missing_tools[*]}"
  for formula in "${missing_tools[@]}"; do
    install_formula "$formula" "$formula"
  done
fi
if ! command -v kubectl >/dev/null 2>&1; then
  log "Installing kubectl"
  brew install kubectl || brew install kubernetes-cli
fi

# Prefer Homebrew's Node when an older system Node is first on PATH.
node_major="$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null || echo 0)"
if (( node_major < 18 )); then
  install_formula node node
  export PATH="$(brew --prefix)/bin:${PATH}"
  hash -r
fi

# --- Python app ---------------------------------------------------------------
if (( UPDATE == 1 )) || [[ ! -x "${REPO}/.venv/bin/cka" ]]; then
  log "Installing the cka command"
  "$py_bin" -m venv "${REPO}/.venv"
  "${REPO}/.venv/bin/python" -m pip install --upgrade pip
  "${REPO}/.venv/bin/python" -m pip install -e "${REPO}"
fi
CKA="${REPO}/.venv/bin/cka"

# --- Dashboard bundle (gitignored; required by `cka ui`) ----------------------
if (( UPDATE == 1 )) || [[ ! -f "${REPO}/web/dist/index.html" ]]; then
  log "Building the dashboard"
  (
    cd "${REPO}/web"
    if [[ -f package-lock.json ]]; then
      npm ci
    else
      npm install
    fi
    npm run build
  )
fi

# --- Put `cka` on PATH --------------------------------------------------------
mkdir -p "${HOME}/.local/bin"
cat > "${HOME}/.local/bin/cka" <<EOF
#!/bin/bash
REPO="\$(cat "\${HOME}/.cka-mission-control/repo-path")"
exec "\${REPO}/.venv/bin/cka" "\$@"
EOF
chmod +x "${HOME}/.local/bin/cka"
export PATH="${HOME}/.local/bin:${PATH}"

# Skip this when the shell already puts ~/.local/bin on PATH.
path_line='export PATH="$HOME/.local/bin:$PATH"'
path_marker="# added by K8s Mission Control"
for rc in "${HOME}/.zprofile" "${HOME}/.bash_profile"; do
  if [[ -f "$rc" ]] && grep -q '\.local/bin' "$rc"; then
    continue
  fi
  case "$rc" in
    *.bash_profile) [[ "${SHELL:-}" == *bash* ]] || continue ;;
  esac
  printf '\n%s\n%s\n' "$path_marker" "$path_line" >> "$rc"
done

# --- Desktop icon -------------------------------------------------------------
launcher="${HOME}/Desktop/Start K8s Mission Control.command"
cat > "$launcher" <<'EOF'
#!/bin/bash
set -euo pipefail
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
REPO="$(cat "$HOME/.cka-mission-control/repo-path" 2>/dev/null || true)"
if [[ -z "$REPO" || ! -f "$REPO/scripts/install-mac.sh" ]]; then
  echo "K8s Mission Control is not installed yet."
  echo "Paste this into Terminal:"
  echo "  curl -fsSL https://raw.githubusercontent.com/shahidstermain/cka-mission-control/main/scripts/install-mac.sh | bash"
  read -r -p "Press Enter to close..."
  exit 1
fi
cd "$REPO"
exec ./scripts/install-mac.sh
EOF
chmod +x "$launcher"

# --- Cluster ------------------------------------------------------------------
export KIND_EXPERIMENTAL_PROVIDER=podman

machine_running() {
  podman machine list --format '{{.Running}}' 2>/dev/null | grep -qi true
}

has_machine() {
  podman machine list --format '{{.Name}}' 2>/dev/null | grep -q .
}

cluster_exists() {
  kind get clusters 2>/dev/null | grep -qx cka
}

cluster_reachable() {
  kubectl --context kind-cka get nodes --request-timeout=3s >/dev/null 2>&1
}

timer_is_paused() {
  [[ -f "${STATE_DIR}/progress.db" ]] || return 1
  local paused
  paused="$(/usr/bin/sqlite3 "${STATE_DIR}/progress.db" "SELECT COALESCE(paused_at,'') FROM state WHERE id=1" 2>/dev/null || true)"
  [[ -n "$paused" ]]
}

if ! has_machine; then
  log "Creating the lab cluster"
  say "First run downloads Kubernetes images and takes several minutes."
  say "macOS will ask for your password once, to create the Podman virtual machine."
  "$CKA" cluster up
else
  if ! machine_running; then
    log "Starting Podman"
    podman machine start
  fi
  # `kind` can only see the cluster once the Podman machine is up.
  if ! cluster_exists; then
    log "Creating the lab cluster (first run downloads images and takes several minutes)"
    "$CKA" cluster up
  elif ! cluster_reachable || timer_is_paused; then
    log "Waking the lab cluster and resuming your timer"
    "$CKA" resume
  else
    log "Lab cluster is already running"
  fi
fi

kubectl config use-context kind-cka >/dev/null 2>&1 || true

# --- Dashboard ----------------------------------------------------------------
if ! curl -sf -o /dev/null --max-time 2 "http://127.0.0.1:${PORT}/api/overview"; then
  log "Starting the dashboard"
  # Double-fork into a new session so the dashboard keeps running after this window closes.
  "${REPO}/.venv/bin/python" -c '
import os, sys
cka, port, log_path, pid_path = sys.argv[1:]
if os.fork() > 0:
    os._exit(0)
os.setsid()
if os.fork() > 0:
    os._exit(0)
with open(pid_path, "w", encoding="utf-8") as handle:
    handle.write(str(os.getpid()))
fd = os.open(log_path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
os.dup2(fd, 1)
os.dup2(fd, 2)
os.close(fd)
os.execv(cka, [cka, "ui", "--port", port])
' "$CKA" "$PORT" "${STATE_DIR}/ui.log" "${STATE_DIR}/ui.pid"
  ready=0
  for _ in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do
    if curl -sf -o /dev/null --max-time 1 "http://127.0.0.1:${PORT}/api/overview"; then
      ready=1
      break
    fi
    sleep 0.5
  done
  (( ready == 1 )) || die "Dashboard did not start. See ${STATE_DIR}/ui.log"
else
  log "Dashboard is already running"
fi

if [[ "${CKA_NO_OPEN:-}" != 1 ]]; then
  open "http://127.0.0.1:${PORT}"
fi

printf '\n\033[32mK8s Mission Control is ready → http://127.0.0.1:%s\033[0m\n' "$PORT"
say "Next time, double-click “Start K8s Mission Control” on your Desktop."
say "In the terminal, \`cka\` is on your PATH (open a new tab if this one was already open)."
say "When you stop for the day, click Pause & Exit in the dashboard. That freezes the timer and releases about 6 GB of RAM."
say "You can close this window."
trap - ERR

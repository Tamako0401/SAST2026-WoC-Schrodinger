#!/usr/bin/env bash
set -euo pipefail

usage() {
  echo "Usage: bash tests/check_env.sh [--build] [--overlay-probe]"
  echo "  --build          Configure and compile the starter in a temporary directory."
  echo "  --overlay-probe  Run the real OverlayFS lab under HOME (requires sudo)."
}

build=false
probe=false
for arg in "$@"; do
  case "$arg" in
    --build) build=true ;;
    --overlay-probe) probe=true ;;
    -h|--help) usage; exit 0 ;;
    *) usage >&2; exit 2 ;;
  esac
done

repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
if [[ $(uname -s) != Linux ]]; then
  echo "[FAIL] This environment check requires Linux." >&2
  exit 1
fi
echo "Linux kernel: $(uname -r)"
missing=false
for cmd in bash g++ cmake python3; do
  if command -v "$cmd" >/dev/null; then
    echo "[OK] $cmd: $(command -v "$cmd")"
  else
    echo "[FAIL] Required tool missing: $cmd" >&2
    missing=true
  fi
done
if "$missing"; then exit 1; fi
if command -v bwrap >/dev/null; then
  echo "[OK] Optional bwrap: $(command -v bwrap)"
else
  echo "[INFO] Optional bwrap is absent."
fi
if grep -qw overlay /proc/filesystems; then
  echo "[INFO] Kernel currently lists overlay in /proc/filesystems."
else
  echo "[INFO] Kernel did not report overlay in /proc/filesystems; a module may load on demand."
fi

if "$build"; then
  build_dir=$(mktemp -d)
  trap 'rm -rf -- "$build_dir"' EXIT
  cmake -S "$repo" -B "$build_dir"
  cmake --build "$build_dir" --parallel
  echo "[PASS] CMake configure and build."
else
  echo "[SKIP] Build (enable with --build)."
fi

if "$probe"; then
  for cmd in sudo mount umount; do
    if ! command -v "$cmd" >/dev/null; then
      echo "[FAIL] Real mount probe requires $cmd." >&2
      exit 1
    fi
  done
  bash "$repo/labs/overlayfs/check_lab.sh"
else
  echo "[SKIP] Real OverlayFS mount (enable with --overlay-probe inside the VM)."
fi
echo "[PASS] Requested checks on this machine."

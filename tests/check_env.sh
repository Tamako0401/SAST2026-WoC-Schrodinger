#!/usr/bin/env bash
set -euo pipefail

echo "=== Project Schrödinger · Linux VM Environment Check ==="

check_cmd() {
  local name="$1"
  local required="${2:-required}"
  if command -v "$name" >/dev/null 2>&1; then
    printf "  [OK]   %-12s -> %s\n" "$name" "$(command -v "$name")"
  else
    if [[ "$required" == "required" ]]; then
      printf "  [FAIL] %-12s -> not found\n" "$name"
      return 1
    else
      printf "  [WARN] %-12s -> not found (optional)\n" "$name"
    fi
  fi
}

FAIL=0
check_cmd g++ required || FAIL=1
check_cmd cmake required || FAIL=1
check_cmd python3 required || FAIL=1
check_cmd bash required || FAIL=1
check_cmd mount required || FAIL=1
check_cmd bwrap optional || true

echo ""
echo "=== Kernel OverlayFS Support ==="
if grep -q overlay /proc/filesystems 2>/dev/null || modprobe -n overlay >/dev/null 2>&1; then
  echo "  [OK]   overlay filesystem is available in kernel"
else
  echo "  [WARN] overlay not detected in /proc/filesystems (try: sudo modprobe overlay)"
fi

echo ""
echo "=== Compiler Versions ==="
g++ --version | head -n 1 || true
cmake --version | head -n 1 || true
python3 --version || true

if [[ "$FAIL" -ne 0 ]]; then
  echo ""
  echo "Environment check FAILED. Please ensure you are inside the official Linux VM."
  exit 1
fi

echo ""
echo "Environment check PASSED."

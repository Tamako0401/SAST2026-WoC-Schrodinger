#!/usr/bin/env bash
set -euo pipefail

echo "[overlayfs-lab] Creating temporary workspace on local Linux filesystem..."
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
lab_home=$(cd -- "$HOME" && pwd -P)
case "$lab_home" in
  *[,:\\]*) echo "OverlayFS lab requires a HOME path without comma, colon or backslash." >&2; exit 1 ;;
esac
lab=$(mktemp -d "$lab_home/overlay-lab.XXXXXX")
cleanup() {
  local status=$?
  trap - EXIT
  if ! python3 "$script_dir/cleanup_lab.py" "$lab"; then
    echo "[overlayfs-lab] Inspect the retained workspace: $lab" >&2
    exit 1
  fi
  if (( status == 0 )); then
    echo "[overlayfs-lab] All checks passed; workspace removed."
  else
    echo "[overlayfs-lab] Check failed (exit $status); workspace removed." >&2
  fi
  exit "$status"
}
trap cleanup EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM
echo "[overlayfs-lab] Workspace: $lab"

mkdir -p "$lab"/{lower,upper,work,merged,upper-b,work-b,merged-b}
cp -- "$script_dir"/sample_lower/{edit.txt,delete.txt} "$lab/lower/"

echo "[Step 1] Mounting initial OverlayFS view..."
sudo mount -t overlay overlay \
  -o "lowerdir=$lab/lower,upperdir=$lab/upper,workdir=$lab/work" \
  "$lab/merged"

[[ "$(cat "$lab/merged/edit.txt")" == "old" ]]
[[ "$(cat "$lab/merged/delete.txt")" == "keep me" ]]
upper_entries=$(ls -A -- "$lab/upper")
[[ -z "$upper_entries" ]]
echo "  PASS: merged reads lower files and upper starts empty."

echo "[Step 2] Performing edit (copy-up), create, and delete (whiteout)..."
printf 'new\n' > "$lab/merged/edit.txt"
printf 'artifact\n' > "$lab/merged/created.txt"
rm "$lab/merged/delete.txt"

[[ "$(cat "$lab/lower/edit.txt")" == "old" ]]
[[ "$(cat "$lab/merged/edit.txt")" == "new" ]]
[[ "$(cat "$lab/upper/edit.txt")" == "new" ]]
[[ "$(cat "$lab/upper/created.txt")" == "artifact" ]]
[[ -e "$lab/lower/delete.txt" ]]
[[ ! -e "$lab/merged/delete.txt" ]]
echo "  PASS: copy-up, creation, and whiteout verified."

echo "[Step 3] Unmounting and starting second independent branch..."
sudo umount "$lab/merged"
sudo mount -t overlay overlay \
  -o "lowerdir=$lab/lower,upperdir=$lab/upper-b,workdir=$lab/work-b" \
  "$lab/merged-b"

[[ "$(cat "$lab/merged-b/edit.txt")" == "old" ]]
[[ "$(cat "$lab/merged-b/delete.txt")" == "keep me" ]]
[[ ! -e "$lab/merged-b/created.txt" ]]
sudo umount "$lab/merged-b"
echo "  PASS: second branch starts clean from the same immutable lower."

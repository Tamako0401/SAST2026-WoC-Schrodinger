#!/usr/bin/env bash
set -euo pipefail

echo "[overlayfs-lab] Creating temporary workspace on local Linux filesystem..."
lab=$(mktemp -d "${HOME}/overlay-lab.XXXXXX")
cleanup() {
  set +e
  mountpoint -q "$lab/merged" && sudo umount "$lab/merged"
  mountpoint -q "$lab/merged-b" && sudo umount "$lab/merged-b"
  rm -rf "$lab"
}
trap cleanup EXIT

mkdir -p "$lab"/{lower,upper,work,merged,upper-b,work-b,merged-b}
printf 'old\n' > "$lab/lower/edit.txt"
printf 'keep me\n' > "$lab/lower/delete.txt"

echo "[Step 1] Mounting initial OverlayFS view..."
sudo mount -t overlay overlay \
  -o "lowerdir=$lab/lower,upperdir=$lab/upper,workdir=$lab/work" \
  "$lab/merged"

[[ "$(cat "$lab/merged/edit.txt")" == "old" ]]
[[ "$(cat "$lab/merged/delete.txt")" == "keep me" ]]
[[ -z "$(ls -A "$lab/upper")" ]]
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
echo "[overlayfs-lab] All checks passed!"

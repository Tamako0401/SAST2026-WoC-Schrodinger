#!/usr/bin/env bash
set -eu
bash build.sh
mkdir empty
# Same length and first byte as the original, with embedded NUL and non-UTF-8.
printf '\000\377\002' > assets/sample.bin
touch -d @1600000000 assets/sample.bin
# Rewrite the same bytes; a copy-up or mtime change alone is not a content diff.
text=$(cat assets/icon.txt)
printf '%s\n' "$text" > assets/icon.txt

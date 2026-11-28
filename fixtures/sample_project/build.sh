#!/usr/bin/env bash
set -euo pipefail

mkdir -p build
printf 'compiled-artifact-v1\n' > build/output
printf '{\n  "port": 9000,\n  "mode": "release"\n}\n' > config.json
rm -f README.md
echo "built artifact: build/output"

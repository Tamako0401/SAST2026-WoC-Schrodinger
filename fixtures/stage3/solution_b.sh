#!/usr/bin/env bash
set -euo pipefail
rm -f README.md
printf '{\n  "port": 8081,\n  "mode": "dev"\n}\n' > config.json
echo "solution B applied"

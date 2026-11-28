#!/usr/bin/env bash
set -euo pipefail
printf '// patched by solution A\n' >> src/main.cpp
printf '{\n  "port": 9000,\n  "mode": "dev"\n}\n' > config.json
echo "solution A applied"

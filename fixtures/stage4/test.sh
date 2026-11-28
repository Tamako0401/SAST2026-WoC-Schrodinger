#!/usr/bin/env bash
set -euo pipefail

# Checks semantic consistency after file-level merge:
# if config.json declares port 9000 but healthcheck.sh still expects 8080, fail!
if [[ -f healthcheck.sh ]]; then
  cfg_port=$(grep -oE '"port":\s*[0-9]+' config.json | grep -oE '[0-9]+' | head -n1)
  hc_port=$(grep -oE 'PORT=[0-9]+' healthcheck.sh | grep -oE '[0-9]+' | head -n1)
  if [[ "$cfg_port" != "$hc_port" ]]; then
    echo "SEMANTIC CONFLICT: config.json port=$cfg_port != healthcheck.sh port=$hc_port" >&2
    exit 1
  fi
fi
echo "test.sh passed"

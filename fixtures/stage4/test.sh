#!/usr/bin/env bash
set -euo pipefail

# Both the service configuration and the probe are required fixture inputs.
for input in config.json healthcheck.sh; do
  if [[ ! -f "$input" ]]; then
    echo "MISSING INPUT: $input" >&2
    exit 1
  fi
done
port=$(python3 -c 'import json; print(json.load(open("config.json"))["port"])')
if ! bash healthcheck.sh "$port"; then
  echo "SEMANTIC CONFLICT: health check disagrees with config.json ($port)" >&2
  exit 1
fi
echo "test.sh passed"

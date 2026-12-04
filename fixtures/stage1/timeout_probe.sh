#!/usr/bin/env bash
set -eu
# The unique argv[0] lets the Linux host find this child across PID namespaces.
bash -c 'printf "probe-ready\n"; exec -a "$1" sleep 20' probe "$1" &
wait

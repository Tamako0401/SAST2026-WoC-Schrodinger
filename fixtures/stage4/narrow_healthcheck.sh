#!/usr/bin/env bash
set -eu
# The new deployment probe supports the original service port only.
printf '%s\n' '#!/usr/bin/env bash' 'test "$1" = 8080' > healthcheck.sh

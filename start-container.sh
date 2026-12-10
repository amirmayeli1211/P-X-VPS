#!/usr/bin/env bash
set -Eeuo pipefail

[[ -f /etc/p-x/state.json ]] || {
  echo "P-X VPS is not installed. Run install.sh first." >&2
  exit 1
}
command -v supervisord >/dev/null 2>&1 || {
  echo "Supervisor is missing. Re-run install.sh in the container." >&2
  exit 1
}

exec /usr/bin/supervisord -n -c /etc/supervisor/supervisord.conf

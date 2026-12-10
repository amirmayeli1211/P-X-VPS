#!/usr/bin/env bash
set -Eeuo pipefail
PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

if [[ "$(id -u)" -ne 0 ]]; then
  command -v sudo >/dev/null 2>&1 || { echo "Run with sudo or as root." >&2; exit 1; }
  exec sudo -E bash "$0" "$@"
fi

[[ -f /etc/p-x/state.json && -d /opt/p-x/venv ]] || {
  echo "P-X VPS is not installed yet; run install.sh first." >&2
  exit 1
}

install -m 0644 "$PROJECT_DIR/app.py" "$PROJECT_DIR/config_builder.py" "$PROJECT_DIR/requirements.txt" /opt/p-x/app/
/opt/p-x/venv/bin/pip install --disable-pip-version-check --no-cache-dir -r /opt/p-x/app/requirements.txt
if [[ -d /run/systemd/system ]] && command -v systemctl >/dev/null 2>&1 && [[ "$(ps -p 1 -o comm= | tr -d ' ')" == "systemd" ]]; then
  systemctl restart p-x-panel
  systemctl is-active --quiet p-x-panel || {
    journalctl -u p-x-panel -n 40 --no-pager >&2 || true
    exit 1
  }
else
  command -v supervisorctl >/dev/null 2>&1 || { echo "Supervisor is missing." >&2; exit 1; }
  install -m 0755 "$PROJECT_DIR/supervisor/p-x-panel-launcher.sh" /opt/p-x/run-panel.sh
  install -m 0644 "$PROJECT_DIR/supervisor/p-x.conf" /etc/supervisor/conf.d/p-x.conf
  chown root:p-x /etc/p-x /etc/p-x/panel.env
  chmod 0750 /etc/p-x
  chmod 0640 /etc/p-x/panel.env
  supervisorctl reread
  supervisorctl update
  supervisorctl restart p-x-panel
  supervisorctl status p-x-panel | grep -q RUNNING || {
    tail -n 50 /var/log/p-x/panel.err.log >&2 || true
    exit 1
  }
fi
echo "P-X panel updated. The generated server identity and Xray configuration were not changed."

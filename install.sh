#!/usr/bin/env bash
set -Eeuo pipefail

PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PANEL_DIR="/opt/p-x/app"
XRAY_CONFIG="/usr/local/etc/xray/config.json"
MODE="ip"
PUBLIC_HOST=""
VLESS_PORT="${VLESS_PORT:-}"
VLESS_HOST="${VLESS_HOST:-}"
REALITY_SERVER_NAME="${REALITY_SERVER_NAME:-www.microsoft.com}"
REALITY_PRIVATE_KEY=""
REALITY_PUBLIC_KEY=""
REALITY_SHORT_ID=""
CLIENT_UUID=""
PANEL_PASSWORD=""

fail() { printf '\n[خطا] %s\n' "$*" >&2; exit 1; }
info() { printf '\n[ P-X ] %s\n' "$*"; }

if [[ "$(id -u)" -ne 0 ]]; then
  command -v sudo >/dev/null 2>&1 || fail "برای نصب دسترسی root لازم است. دستور را با sudo اجرا کنید."
  exec sudo -E bash "$0" "$@"
fi

SSH_PORT="${SSH_PORT:-22}"
if [[ -n "${SSH_CONNECTION:-}" ]]; then
  read -r _ _ _ detected_ssh_port <<<"$SSH_CONNECTION"
  if [[ "${detected_ssh_port:-}" =~ ^[0-9]+$ ]]; then SSH_PORT="$detected_ssh_port"; fi
fi
if [[ -z "$VLESS_PORT" ]]; then
  [[ -t 0 ]] || fail "برای نصب غیرتعاملی، پورت را با VLESS_PORT مشخص کنید؛ مثلاً: sudo env VLESS_PORT=26630 bash install.sh"
  read -r -p "پورت TCP بازشده/تخصیص‌یافته برای این سرور را وارد کنید [443]: " VLESS_PORT || true
  VLESS_PORT="${VLESS_PORT:-443}"
fi
if [[ ! "$VLESS_PORT" =~ ^[0-9]{1,5}$ ]] || ((10#$VLESS_PORT < 1 || 10#$VLESS_PORT > 65535)); then
  fail "VLESS_PORT باید عددی بین 1 و 65535 باشد."
fi
VLESS_PORT=$((10#$VLESS_PORT))

[[ -f /etc/os-release ]] || fail "این نصب‌کننده به Debian یا Ubuntu نیاز دارد."
# shellcheck disable=SC1091
source /etc/os-release
[[ "${ID:-}" == "ubuntu" || "${ID:-}" == "debian" ]] || fail "سیستم‌عامل پشتیبانی‌شده: Debian یا Ubuntu."
if [[ -d /run/systemd/system ]] && command -v systemctl >/dev/null 2>&1 && [[ "$(ps -p 1 -o comm= | tr -d ' ')" == "systemd" ]]; then
  SERVICE_MANAGER="systemd"
else
  SERVICE_MANAGER="supervisor"
fi

if [[ -e /etc/p-x/state.json ]]; then
  fail "P-X از قبل نصب شده است. برای به‌روزرسانی فایل‌های پنل، update.sh را اجرا کنید."
fi
if command -v xray >/dev/null 2>&1 || [[ -e /etc/systemd/system/xray.service ]]; then
  fail "روی این سرور Xray از قبل نصب شده است. برای جلوگیری از دست‌کاری سرویس قبلی، نصب متوقف شد."
fi

info "نصب وابستگی‌های لازم روی Debian/Ubuntu..."
export DEBIAN_FRONTEND=noninteractive
apt-get update
BASE_PACKAGES=(
  apt-transport-https ca-certificates curl debian-archive-keyring debian-keyring \
  gnupg iproute2 openssl python3 python3-pip python3-venv unzip
)
if [[ "$SERVICE_MANAGER" == "supervisor" ]]; then
  BASE_PACKAGES+=(supervisor)
  info "محیط systemd ندارد؛ سرویس‌ها با Supervisor اجرا می‌شوند."
fi
apt-get install -y --no-install-recommends "${BASE_PACKAGES[@]}"

PUBLIC_IP=""
for url in https://api.ipify.org https://ipv4.icanhazip.com; do
  if PUBLIC_IP="$(curl -4fsS --max-time 8 "$url" 2>/dev/null | tr -d '\r\n')" && [[ -n "$PUBLIC_IP" ]]; then
    break
  fi
  PUBLIC_IP=""
done
[[ -n "$PUBLIC_IP" ]] || fail "تشخیص IP عمومی IPv4 ناموفق بود؛ دسترسی خروجی HTTPS سرور را بررسی کنید."
python3 - "$PUBLIC_IP" <<'PY' || fail "IP عمومی تشخیص‌داده‌شده معتبر یا عمومی نیست: $PUBLIC_IP"
import ipaddress, sys
ip = ipaddress.ip_address(sys.argv[1])
if ip.version != 4 or not ip.is_global:
    raise SystemExit(1)
PY

PUBLIC_HOST="${VLESS_HOST:-$PUBLIC_IP}"
if ! PUBLIC_HOST="$(python3 - "$PUBLIC_HOST" <<'PY'
import ipaddress, re, sys
raw = sys.argv[1].strip().rstrip(".")
if not raw or len(raw) > 253 or "://" in raw or any(ch in raw for ch in "/\\@?#"):
    raise SystemExit(2)
try:
    address = ipaddress.ip_address(raw)
    if address.version != 4 or not address.is_global:
        raise SystemExit(2)
    print(address)
    raise SystemExit(0)
except ValueError:
    pass
try:
    host = raw.encode("idna").decode("ascii").lower()
except UnicodeError:
    raise SystemExit(2)
if ".." in host or not re.fullmatch(r"[a-z0-9.-]+", host):
    raise SystemExit(2)
labels = host.split(".")
if len(labels) < 2 or any(not label or len(label) > 63 or label.startswith("-") or label.endswith("-") for label in labels):
    raise SystemExit(2)
print(host)
PY
)"; then
  fail "VLESS_HOST باید یک hostname یا IPv4 معتبر و عمومی باشد."
fi

if ss -H -ltn "sport = :$VLESS_PORT" 2>/dev/null | grep -q .; then
  fail "پورت TCP $VLESS_PORT در حال استفاده است. سرویسِ استفاده‌کننده را بررسی کنید و دوباره نصب کنید."
fi

if [[ "$SERVICE_MANAGER" == "systemd" ]]; then
  info "نصب Xray از نصب‌کنندهٔ رسمی XTLS/Xray..."
  XRAY_INSTALLER="$(mktemp)"
  trap 'rm -f "$XRAY_INSTALLER" "${KEY_TMP:-}"' EXIT
  curl -fsSL --retry 3 'https://github.com/XTLS/Xray-install/raw/main/install-release.sh' -o "$XRAY_INSTALLER"
  bash "$XRAY_INSTALLER" install --without-geodata
else
  info "نصب باینری رسمی Xray برای محیط کانتینری..."
  case "$(uname -m)" in
    x86_64|amd64) XRAY_ARCH="64" ;;
    aarch64|arm64) XRAY_ARCH="arm64-v8a" ;;
    *) fail "معماری پشتیبانی‌نشده برای نصب کانتینری Xray: $(uname -m)" ;;
  esac
  XRAY_TMP_DIR="$(mktemp -d)"
  trap 'rm -rf "$XRAY_TMP_DIR" "${KEY_TMP:-}"' EXIT
  curl -fsSL --retry 3 "https://github.com/XTLS/Xray-core/releases/latest/download/Xray-linux-${XRAY_ARCH}.zip" -o "$XRAY_TMP_DIR/xray.zip"
  unzip -q "$XRAY_TMP_DIR/xray.zip" -d "$XRAY_TMP_DIR/unpacked"
  install -D -m 0755 "$XRAY_TMP_DIR/unpacked/xray" /usr/local/bin/xray
  install -d -m 0755 /usr/local/etc/xray
  if ! getent group xray >/dev/null 2>&1; then groupadd --system xray; fi
  if ! id -u xray >/dev/null 2>&1; then useradd --system --gid xray --no-create-home --shell /usr/sbin/nologin xray; fi
fi

CLIENT_UUID="$(python3 -c 'import uuid; print(uuid.uuid4())')"
PANEL_PASSWORD="$(openssl rand -hex 24)"
if [[ "$MODE" == "ip" ]]; then
  KEY_TMP="$(mktemp)"
  /usr/local/bin/xray x25519 >"$KEY_TMP" 2>&1
  mapfile -t KEY_PAIR < <(python3 - "$KEY_TMP" <<'PY'
import re, sys
private = public = ""
for line in open(sys.argv[1], encoding="utf-8"):
    if ":" not in line:
        continue
    label, value = line.split(":", 1)
    key = re.sub(r"[^a-z]", "", label.lower())
    value = value.strip()
    if key in {"privatekey", "private"}:
        private = value
    elif key in {"password", "passwordpublickey", "publickey", "public"}:
        public = value
if not private or not public:
    raise SystemExit("Could not parse xray x25519 output")
print(private)
print(public)
PY
  )
  [[ "${#KEY_PAIR[@]}" -eq 2 ]] || fail "گرفتن کلیدهای REALITY از Xray ناموفق بود."
  REALITY_PRIVATE_KEY="${KEY_PAIR[0]}"
  REALITY_PUBLIC_KEY="${KEY_PAIR[1]}"
  [[ "$REALITY_PUBLIC_KEY" =~ ^[A-Za-z0-9_-]{20,100}$ ]] || fail "قالب کلید عمومی REALITY شناخته نشد."
  REALITY_SHORT_ID="$(openssl rand -hex 8)"
fi

info "آماده‌سازی پنل، کانفیگ و سرویس‌ها..."
install -d -m 0750 /etc/p-x
install -d -m 0755 "$PANEL_DIR"
if [[ "$SERVICE_MANAGER" == "supervisor" ]]; then install -d -m 0750 /var/log/p-x; fi
install -m 0644 "$PROJECT_DIR/app.py" "$PROJECT_DIR/config_builder.py" "$PANEL_DIR/"
install -m 0644 "$PROJECT_DIR/requirements.txt" "$PANEL_DIR/"
python3 -m venv /opt/p-x/venv
/opt/p-x/venv/bin/pip install --disable-pip-version-check --no-cache-dir -r "$PANEL_DIR/requirements.txt"

if ! id -u p-x >/dev/null 2>&1; then
  useradd --system --home-dir /opt/p-x --shell /usr/sbin/nologin p-x
fi
if [[ "$SERVICE_MANAGER" == "supervisor" ]]; then
  install -m 0755 "$PROJECT_DIR/supervisor/p-x-panel-launcher.sh" /opt/p-x/run-panel.sh
fi
chown -R root:root /opt/p-x
chmod -R go-w /opt/p-x

export MODE PUBLIC_HOST VLESS_PORT CLIENT_UUID PANEL_PASSWORD REALITY_PRIVATE_KEY REALITY_PUBLIC_KEY REALITY_SHORT_ID REALITY_SERVER_NAME
python3 "$PANEL_DIR/config_builder.py"
chown root:xray "$XRAY_CONFIG"
chmod 0640 "$XRAY_CONFIG"
chown root:p-x /etc/p-x
chmod 0750 /etc/p-x
chown root:p-x /etc/p-x/panel.env
chmod 0640 /etc/p-x/panel.env
chmod 0600 /etc/p-x/client.txt /etc/p-x/credentials.txt /etc/p-x/state.json

/usr/local/bin/xray run -test -config "$XRAY_CONFIG"

if [[ "$SERVICE_MANAGER" == "systemd" ]]; then
  install -m 0644 "$PROJECT_DIR/systemd/p-x-panel.service" /etc/systemd/system/p-x-panel.service
else
  install -d -m 0755 /etc/supervisor/conf.d
  install -m 0644 "$PROJECT_DIR/supervisor/p-x.conf" /etc/supervisor/conf.d/p-x.conf
fi

if command -v ufw >/dev/null 2>&1 && ufw status 2>/dev/null | grep -q '^Status: active'; then
  ufw allow "$VLESS_PORT/tcp" >/dev/null
fi

if [[ "$SERVICE_MANAGER" == "systemd" ]]; then
  systemctl daemon-reload
  systemctl enable xray
  systemctl restart xray
  systemctl enable --now p-x-panel
else
  if ! supervisorctl pid >/dev/null 2>&1; then
    supervisord -c /etc/supervisor/supervisord.conf
    sleep 1
  fi
  supervisorctl reread
  supervisorctl update
  for program in p-x-xray p-x-panel; do
    if ! supervisorctl status "$program" 2>/dev/null | grep -q RUNNING; then supervisorctl start "$program"; fi
  done
fi

for _ in {1..15}; do
  if curl -fsS --max-time 2 http://127.0.0.1:8000/healthz >/dev/null; then break; fi
  sleep 1
done
curl -fsS --max-time 3 http://127.0.0.1:8000/healthz >/dev/null || {
  if [[ "$SERVICE_MANAGER" == "systemd" ]]; then
    journalctl -u p-x-panel -n 30 --no-pager >&2 || true
  else
    tail -n 50 /var/log/p-x/panel.err.log >&2 || true
  fi
  fail "پنل بالا نیامد؛ لاگ سرویس را بررسی کنید."
}
if [[ "$SERVICE_MANAGER" == "systemd" ]]; then
  systemctl is-active --quiet xray || { journalctl -u xray -n 30 --no-pager >&2 || true; fail "سرویس Xray فعال نشد."; }
else
  supervisorctl status p-x-xray | grep -q RUNNING || { tail -n 50 /var/log/p-x/xray.err.log >&2 || true; fail "سرویس Xray فعال نشد."; }
fi

printf '\n============================================================\n'
printf ' نصب P-X VPS تمام شد\n'
printf ' آدرس اتصال VLESS: %s:%s\n' "$PUBLIC_HOST" "$VLESS_PORT"
printf ' پنل فقط از طریق SSH Tunnel در دسترس است؛ پورت %s برای اتصال VLESS/REALITY است.\n' "$VLESS_PORT"
printf ' روی رایانهٔ خود اجرا کنید: ssh -p %s -L 8080:127.0.0.1:8000 USER@SSH_HOST\n' "$SSH_PORT"
printf ' USER@SSH_HOST را با همان مشخصات SSH که برای ورود به این سرور استفاده کردی جایگزین کن.\n'
printf ' سپس در مرورگر باز کنید: http://127.0.0.1:8080\n'
if [[ "$SERVICE_MANAGER" == "supervisor" ]]; then
  printf ' این محیط systemd ندارد؛ Supervisor سرویس‌ها را اکنون اجرا می‌کند.\n'
  printf ' پس از راه‌اندازی مجدد، اجرای خودکار در کانتینر به فرمان شروعی بستگی دارد که پلتفرم از قبل اجرا می‌کند؛ تنظیم آن دست‌نخورده مانده است.\n'
  printf ' /dev/net/tun لازم نیست؛ ورودی TCP/%s باید به همین کانتینر هدایت شود.\n' "$VLESS_PORT"
fi
printf '\nنام کاربری پنل: admin\nرمز پنل: %s\n' "$PANEL_PASSWORD"
printf '\nکانفیگ VLESS (حساس؛ فقط با افراد مورداعتماد به‌اشتراک بگذارید):\n'
cat /etc/p-x/client.txt
printf '\nفایل‌های محلی سرور: /etc/p-x/client.txt و /etc/p-x/credentials.txt\n'
printf '============================================================\n'

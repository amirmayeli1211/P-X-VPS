from __future__ import annotations

import json
import os
import re
import tempfile
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

FLOW = "xtls-rprx-vision"
DEFAULT_REALITY_SERVER_NAME = "www.microsoft.com"


def _validate_uuid(value: str) -> str:
    try:
        return str(uuid.UUID(value))
    except (ValueError, AttributeError) as exc:
        raise ValueError("CLIENT_UUID must be a valid UUID.") from exc


def _validate_port(value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 65535:
        raise ValueError("VLESS_PORT must be an integer from 1 to 65535.")
    return value


def build_client_config(
    *,
    mode: str,
    host: str,
    client_uuid: str,
    port: int = 443,
    reality_public_key: str = "",
    reality_short_id: str = "",
    reality_server_name: str = DEFAULT_REALITY_SERVER_NAME,
) -> dict[str, Any]:
    mode = mode.strip().lower()
    host = host.strip()
    client_uuid = _validate_uuid(client_uuid)
    port = _validate_port(port)
    if not host or any(c in host for c in "/\\@?# "):
        raise ValueError("PUBLIC_HOST must contain only a hostname or IP address.")

    if mode == "domain":
        if port != 443:
            raise ValueError("Domain mode requires VLESS_PORT=443.")
        query = urlencode(
            {
                "encryption": "none",
                "security": "tls",
                "sni": host,
                "type": "ws",
                "host": host,
                "path": "/ws",
            }
        )
        uri = f"vless://{client_uuid}@{host}:{port}?{query}#P-X-VPS"
        return {
            "name": "P-X VPS",
            "mode": mode,
            "mode_label": "TLS · WebSocket",
            "host": host,
            "port": port,
            "network": "websocket",
            "path": "/ws",
            "uuid": client_uuid,
            "uri": uri,
        }

    if mode == "ip":
        reality_server_name = reality_server_name.strip().lower()
        if not re.fullmatch(r"[a-z0-9.-]+", reality_server_name) or ".." in reality_server_name:
            raise ValueError("REALITY_SERVER_NAME must be a valid hostname.")
        if not re.fullmatch(r"[A-Za-z0-9_-]{20,100}", reality_public_key):
            raise ValueError("REALITY_PUBLIC_KEY is missing or malformed.")
        if not re.fullmatch(r"[0-9a-fA-F]{2,16}", reality_short_id) or len(reality_short_id) % 2:
            raise ValueError("REALITY_SHORT_ID must have an even number of hexadecimal characters.")
        query = urlencode(
            {
                "encryption": "none",
                "security": "reality",
                "sni": reality_server_name,
                "fp": "chrome",
                "pbk": reality_public_key,
                "sid": reality_short_id.lower(),
                "type": "tcp",
                "flow": FLOW,
            }
        )
        uri = f"vless://{client_uuid}@{host}:{port}?{query}#P-X-VPS"
        return {
            "name": "P-X VPS",
            "mode": mode,
            "mode_label": "REALITY · TCP",
            "host": host,
            "port": port,
            "network": "raw",
            "path": "",
            "uuid": client_uuid,
            "uri": uri,
            "reality_server_name": reality_server_name,
            "reality_short_id": reality_short_id.lower(),
        }

    raise ValueError("MODE must be 'domain' or 'ip'.")


def build_xray_config(
    *,
    mode: str,
    host: str,
    client_uuid: str,
    port: int = 443,
    reality_private_key: str = "",
    reality_short_id: str = "",
    reality_server_name: str = DEFAULT_REALITY_SERVER_NAME,
) -> dict[str, Any]:
    mode = mode.strip().lower()
    client_uuid = _validate_uuid(client_uuid)
    port = _validate_port(port)
    if mode == "domain":
        if port != 443:
            raise ValueError("Domain mode requires VLESS_PORT=443.")
        inbound: dict[str, Any] = {
            "listen": "127.0.0.1",
            "port": 10000,
            "protocol": "vless",
            "settings": {
                "users": [{"id": client_uuid}],
                "decryption": "none",
            },
            "streamSettings": {
                "method": "websocket",
                "security": "none",
                "wsSettings": {"path": "/ws"},
            },
        }
    elif mode == "ip":
        if not reality_private_key:
            raise ValueError("REALITY_PRIVATE_KEY is required in IP mode.")
        if not re.fullmatch(r"[0-9a-fA-F]{2,16}", reality_short_id) or len(reality_short_id) % 2:
            raise ValueError("REALITY_SHORT_ID must have an even number of hexadecimal characters.")
        reality_server_name = reality_server_name.strip().lower()
        if not re.fullmatch(r"[a-z0-9.-]+", reality_server_name) or ".." in reality_server_name:
            raise ValueError("REALITY_SERVER_NAME must be a valid hostname.")
        inbound = {
            "listen": "0.0.0.0",
            "port": port,
            "protocol": "vless",
            "settings": {
                "users": [{"id": client_uuid, "flow": FLOW}],
                "decryption": "none",
            },
            "streamSettings": {
                "method": "raw",
                "security": "reality",
                "realitySettings": {
                    "show": False,
                    "target": f"{reality_server_name}:443",
                    "serverNames": [reality_server_name],
                    "privateKey": reality_private_key,
                    "shortIds": [reality_short_id.lower()],
                },
            },
        }
    else:
        raise ValueError("MODE must be 'domain' or 'ip'.")

    return {
        "log": {"loglevel": "warning"},
        "inbounds": [inbound],
        "outbounds": [{"protocol": "freedom", "tag": "direct"}],
    }


def _atomic_write(path: Path, contents: str, mode: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent, text=True)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(contents)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temp_name, mode)
        os.replace(temp_name, path)
        os.chmod(path, mode)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def write_install_files() -> None:
    mode = os.environ.get("MODE", "").strip().lower()
    host = os.environ.get("PUBLIC_HOST", "").strip()
    client_uuid = _validate_uuid(os.environ.get("CLIENT_UUID", ""))
    password = os.environ.get("PANEL_PASSWORD", "")
    reality_private_key = os.environ.get("REALITY_PRIVATE_KEY", "")
    reality_public_key = os.environ.get("REALITY_PUBLIC_KEY", "")
    reality_short_id = os.environ.get("REALITY_SHORT_ID", "")
    reality_server_name = os.environ.get("REALITY_SERVER_NAME", DEFAULT_REALITY_SERVER_NAME)
    vless_port = _validate_port(int(os.environ.get("VLESS_PORT", "443")))

    if len(password) < 24:
        raise ValueError("PANEL_PASSWORD must contain at least 24 characters.")
    client = build_client_config(
        mode=mode,
        host=host,
        client_uuid=client_uuid,
        port=vless_port,
        reality_public_key=reality_public_key,
        reality_short_id=reality_short_id,
        reality_server_name=reality_server_name,
    )
    xray_config = build_xray_config(
        mode=mode,
        host=host,
        client_uuid=client_uuid,
        port=vless_port,
        reality_private_key=reality_private_key,
        reality_short_id=reality_short_id,
        reality_server_name=reality_server_name,
    )

    _atomic_write(
        Path("/usr/local/etc/xray/config.json"),
        json.dumps(xray_config, ensure_ascii=False, indent=2) + "\n",
        0o640,
    )
    panel_env = "\n".join(
        [
            "PANEL_USERNAME=admin",
            f"PANEL_PASSWORD={password}",
            f"MODE={mode}",
            f"PUBLIC_HOST={host}",
            f"VLESS_PORT={vless_port}",
            f"CLIENT_UUID={client_uuid}",
            f"REALITY_PUBLIC_KEY={reality_public_key}",
            f"REALITY_SHORT_ID={reality_short_id.lower()}",
            f"REALITY_SERVER_NAME={reality_server_name.lower()}",
            "",
        ]
    )
    _atomic_write(Path("/etc/p-x/panel.env"), panel_env, 0o640)
    _atomic_write(Path("/etc/p-x/client.txt"), client["uri"] + "\n", 0o600)
    _atomic_write(
        Path("/etc/p-x/credentials.txt"),
        f"Username: admin\nPassword: {password}\n\nPanel: {'https://' + host if mode == 'domain' else 'SSH tunnel only'}\n",
        0o600,
    )
    state = {
        "mode": mode,
        "host": host,
        "vless_port": vless_port,
        "client_uuid": client_uuid,
        "reality_private_key": reality_private_key,
        "reality_public_key": reality_public_key,
        "reality_short_id": reality_short_id.lower(),
        "reality_server_name": reality_server_name.lower(),
    }
    _atomic_write(
        Path("/etc/p-x/state.json"),
        json.dumps(state, ensure_ascii=False, indent=2) + "\n",
        0o600,
    )


if __name__ == "__main__":
    write_install_files()

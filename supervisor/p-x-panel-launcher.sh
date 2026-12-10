#!/bin/sh
set -eu
set -a
. /etc/p-x/panel.env
set +a
exec /opt/p-x/venv/bin/uvicorn app:app --host 127.0.0.1 --port 8000 --workers 1

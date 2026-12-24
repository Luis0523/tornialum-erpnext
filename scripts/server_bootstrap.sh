#!/usr/bin/env bash
# Ejecutar desde la carpeta del stack en el servidor (donde está compose.yml y .env).
# Ejemplo: COMPOSE_FILE=compose.yml ./server_bootstrap.sh
set -euo pipefail
COMPOSE_FILE="${COMPOSE_FILE:-compose.yml}"
if [ ! -f "$COMPOSE_FILE" ]; then
  echo "No se encontró $COMPOSE_FILE. Ejecute desde la carpeta del stack o defina COMPOSE_FILE." >&2
  exit 1
fi
docker compose -f "$COMPOSE_FILE" exec -T backend /home/frappe/frappe-bench/env/bin/python /opt/tornialum/scripts/bootstrap_server.py
docker compose -f "$COMPOSE_FILE" restart backend frontend websocket
docker compose -f "$COMPOSE_FILE" exec -T backend cat /home/frappe/frappe-bench/sites/frontend/private/tornialum_credentials.txt

#!/usr/bin/env bash
# Ejecutar desde la carpeta del stack en el servidor (donde está compose.yml y .env).
# Hace respaldo, descarga la imagen nueva, aplica migraciones y levanta el stack.
set -euo pipefail
COMPOSE_FILE="${COMPOSE_FILE:-compose.yml}"
if [ ! -f "$COMPOSE_FILE" ]; then
  echo "No se encontró $COMPOSE_FILE. Ejecute desde la carpeta del stack o defina COMPOSE_FILE." >&2
  exit 1
fi
echo "== Respaldo previo =="
docker compose -f "$COMPOSE_FILE" exec -T backend bench --site frontend backup --with-files
echo "== Descargando imagen =="
docker compose -f "$COMPOSE_FILE" pull
echo "== Aplicando migraciones =="
docker compose -f "$COMPOSE_FILE" run --rm --entrypoint /home/frappe/frappe-bench/env/bin/python backend /opt/tornialum/scripts/migrate_server.py
echo "== Levantando servicios =="
docker compose -f "$COMPOSE_FILE" up -d
docker compose -f "$COMPOSE_FILE" restart backend frontend websocket
echo "Actualización terminada."

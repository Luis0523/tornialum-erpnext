#!/usr/bin/env bash
# Levanta ERPNext/TorniAlum y espera a que responda.
set -u

cd "$(dirname "$0")" || exit 1
COMPOSE=(docker compose -p frappe_docker -f pwd.yml -f compose.local-port.yaml)

echo "Levantando contenedores..."
"${COMPOSE[@]}" up -d

echo "Esperando a que ERPNext responda..."
for _ in $(seq 1 60); do
  if curl -fsS -m 3 http://127.0.0.1:8090/api/method/ping >/dev/null 2>&1; then
    echo "ERPNext listo: http://localhost:8090"
    exit 0
  fi
  sleep 2
done

echo "El frontend aún no responde; reiniciando frontend y websocket..."
"${COMPOSE[@]}" restart frontend websocket

for _ in $(seq 1 30); do
  if curl -fsS -m 3 http://127.0.0.1:8090/api/method/ping >/dev/null 2>&1; then
    echo "ERPNext listo: http://localhost:8090"
    exit 0
  fi
  sleep 2
done

echo "No respondió. Revisa el estado con:"
echo "  cd /home/lufi/frappe_docker && ${COMPOSE[*]} ps"
exit 1

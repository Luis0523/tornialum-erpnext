#!/usr/bin/env bash
# Reconstrucción limpia de TorniAlum sobre ERPNext.
# ADVERTENCIA: borra los volúmenes de datos (solo usar porque se decidió iniciar limpio).
set -euo pipefail
REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO_DIR"
export REPO_DIR

docker compose -p frappe_docker -f pwd.yml -f compose.local-port.yaml down -v
./start-erpnext.sh
# Esperar fin de create-site
for i in $(seq 1 90); do
  st=$(docker inspect -f '{{.State.Status}}' frappe_docker-create-site-1 2>/dev/null || echo missing)
  if [ "$st" != "running" ] && [ "$st" != "created" ]; then break; fi
  sleep 5
done
sleep 3

copy_scripts() {
  for f in setup_base.py setup_tornialum.py setup_permissions.py setup_ui.py setup_access.py finalize_credentials.py sync_page.py; do
    docker cp "$REPO_DIR/patches/$f" "frappe_docker-backend-1:/tmp/$f"
  done
}
run_py() {
  local script="$1"
  docker exec -i frappe_docker-backend-1 bash -lc "cd /home/frappe/frappe-bench/sites && /home/frappe/frappe-bench/env/bin/python - <<'PY'
import frappe
frappe.init(site='frontend', sites_path='/home/frappe/frappe-bench/sites')
frappe.connect()
try:
    exec(open('/tmp/${script}').read(), globals())
    frappe.db.commit()
    frappe.clear_cache()
finally:
    frappe.destroy()
PY"
}
copy_scripts
run_py setup_base.py
run_py setup_tornialum.py
run_py setup_permissions.py
run_py setup_ui.py
run_py setup_access.py
REPO_DIR="$REPO_DIR" run_py finalize_credentials.py > /tmp/opencode/credentials_out.txt 2>&1 || true

# Guardar credenciales generadas en host con permisos restringidos
python3 - <<'PY'
import json, re, os
raw = open('/tmp/opencode/credentials_out.txt').read()
m = re.search(r'TORNIALUM_CREDENTIALS_JSON=(\{.*\})', raw)
if not m:
    print('No se pudieron extraer credenciales; revise /tmp/opencode/credentials_out.txt')
else:
    data = json.loads(m.group(1))
    repo_dir = os.environ.get('REPO_DIR', os.getcwd())
    path = os.path.join(repo_dir, '.opencode', 'credenciales_tornialum.txt')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as f:
        f.write('Credenciales TorniAlum - generadas automáticamente\n\n')
        for k, v in data.items():
            label = 'Cuenta técnica Frappe (no operativa)' if k.startswith('_') else k
            f.write(f'{label}: {v}\n')
    os.chmod(path, 0o600)
    print('Credenciales guardadas en', path)
PY

# Reiniciar backend para recargar site_config (app_include_js), frontend y websocket
docker compose -p frappe_docker -f pwd.yml -f compose.local-port.yaml restart backend frontend websocket
sleep 8
curl -sS -m 15 http://127.0.0.1:8090/api/method/ping || true
echo
echo "REBUILD_DONE"

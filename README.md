# TorniAlum ERP

Capa simplificada **TorniAlum** sobre ERPNext 16, con identidad visual propia
(azul `#0348aa`, blanco, negro y logo TorniAlum), sin IVA y con inventario
actualizado de inmediato.

## Componentes

- `patches/tornialum_api.py`: endpoints backend de la capa TorniAlum.
- `patches/tornialum_page/`: interfaz nueva (`tornialum.js` y `tornialum.css`).
- `patches/tornialum_redirect.js`: redirección de `/desk` a `/desk/tornialum`.
- `logotipo/LogoTornialum.jpg`: logo usado en interfaz y recibos.
- `patches/setup_*.py`, `finalize_credentials.py`: instalación/configuración inicial.
- `patches/bootstrap_server.py`: bootstrap único para servidor limpio.
- `patches/migrate_server.py` + `migrations/`: migraciones versionadas para cambios futuros de BD/configuración.
- `Dockerfile`: imagen derivada de `frappe/erpnext:v16.34.1` con la capa TorniAlum.
- `.github/workflows/build-push.yml`: construye y publica la imagen en GHCR.
- `deploy/compose.server.yml`: stack de producción para Dockge.
- `deploy/.env.example`: variables de entorno del servidor (copiar a `.env`).
- `deploy/README.md`: pasos de despliegue, Cloudflare, actualización y respaldo.
- `plantillas/`: plantilla Excel para levantamiento de catálogo/precios/inventario inicial y su guía de mapeo.
- `scripts/generar_plantilla_inventario.py` y `scripts/validar_plantilla_inventario.py`: generación, validación y extracción JSON de la plantilla.
- `patches/importar_inventario.py`: carga masiva idempotente desde el JSON validado hacia `Item`, `Item Price`, `Item Reorder` y stock inicial.
- `pwd.yml`, `compose.local-port.yaml`, `start-erpnext.sh`: entorno local de desarrollo (bind mounts).
- `.opencode/instrucciones/`: objetivo, especificación, arquitectura e historial.

## Imagen Docker

```bash
docker build -t tornialum-erpnext:local .
```

La imagen se publica automáticamente en GHCR al hacer push a `main`:

```text
ghcr.io/luis0523/tornialum-erpnext:latest
ghcr.io/luis0523/tornialum-erpnext:sha-<commit>
```

## Desarrollo local

El entorno local usa `pwd.yml` + `compose.local-port.yaml` (puerto `8090` y
archivos montados para iterar sin reconstruir imagen):

```bash
./start-erpnext.sh
```

Pantalla principal local: `http://localhost:8090/desk/tornialum`

Reconstrucción limpia local (destructiva, solo si se decide borrar datos):

```bash
bash patches/rebuild_clean.sh
```

## Despliegue en servidor

Ver [`deploy/README.md`](deploy/README.md). Resumen:

1. Push a `main` → GitHub Actions publica la imagen en GHCR.
2. En el servidor, crear stack en Dockge con `deploy/compose.server.yml` y un `.env` propio.
3. Ejecutar una sola vez el bootstrap dentro del backend.
4. Configurar Cloudflare Tunnel / subdominio hacia `http://tornialum-frontend:8080` o `http://127.0.0.1:8099`.
5. Para cambios futuros: commit + push → imagen nueva → actualización controlada + migraciones si aplican.

## Notas importantes

- **Sin IVA**: no se usan plantillas de impuesto en ventas/compras/POS.
- **Datos persistentes**: la base de datos y archivos del sitio viven en volúmenes Docker (`tornialum_db-data`, `tornialum_sites`, `tornialum_logs`, `tornialum_redis-queue-data`), nunca dentro de la imagen.
- **Credenciales**: `.env` y `.opencode/credenciales_tornialum.txt` no se suben al repositorio.
- **Watchtower**: no se incluye por defecto para evitar actualizaciones sin migraciones/respaldo. Ver recomendaciones en `deploy/README.md`.

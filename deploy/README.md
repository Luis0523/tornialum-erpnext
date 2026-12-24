# Despliegue de TorniAlum ERP en el servidor

Esta guía asume:

- Repositorio público en GitHub (`Luis0523/tornialum-erpnext`) con la imagen en GHCR.
- Servidor limpio con Docker + Dockge.
- Dominio administrado en Cloudflare (se usará un subdominio, por ejemplo `tornialum.tudominio.com`).
- Red Docker externa `homelab-net` para el proxy/Cloudflare Tunnel.

## 1. Subir el código y construir la imagen

Desde la máquina local, con el repositorio ya creado en GitHub:

```bash
git push -u origin main
```

Entrar a GitHub → pestaña **Actions** → confirmar que el workflow
**Build and push TorniAlum ERP image** termine en verde.

Luego revisar GitHub → tu perfil → **Packages** → `tornialum-erpnext` → **Package settings**.
Si el paquete aparece privado, cambiar la visibilidad a **Public** para que el
servidor pueda descargar la imagen sin token. Si prefieres dejarlo privado, en el
servidor habrá que hacer `docker login ghcr.io` con un token con permiso
`read:packages`.

## 2. Preparar el servidor

Por SSH o terminal del servidor:

```bash
# La red externa que usará el reverse proxy / Cloudflare Tunnel.
docker network inspect homelab-net >/dev/null 2>&1 || docker network create homelab-net
```

No hay que crear volúmenes manualmente: el compose los crea con nombres fijos
`tornialum_*` para mantener el stack aislado de otros ERPNext/OpenFamily.

## 3. Crear el stack en Dockge

En Dockge, crear un stack llamado por ejemplo `tornialum` y pegar el contenido
de `deploy/compose.server.yml` como `compose.yml` (o nombre que use Dockge).

Crear en la misma carpeta del stack un archivo `.env` basado en
`deploy/.env.example`, con contraseñas propias:

```bash
# En el servidor, dentro de la carpeta del stack:
cp .env.example .env
# Editar .env y reemplazar:
#   MARIADB_ROOT_PASSWORD=...
#   SITE_ADMIN_PASSWORD=...
#
# Puede generar valores con:
#   openssl rand -hex 24
```

Notas del `.env`:

- `TORNIALUM_IMAGE` por defecto es `ghcr.io/luis0523/tornialum-erpnext:latest`.
  Para fijar una versión use `:sha-<commit>`.
- `TORNIALUM_BIND` y `TORNIALUM_PORT` publican el frontend en `127.0.0.1:8099`
  por defecto (no expuesto a Internet directamente).
- El `.env` real nunca se sube a GitHub.

Dar **Deploy** en Dockge. La primera vez puede tardar varios minutos mientras
MariaDB inicia y `create-site` crea el sitio `frontend`.

Verificar contenedores:

```bash
docker compose ps
```

Debe haber servicios `tornialum-*` corriendo; `tornialum-configurator` y
`tornialum-create-site` terminan con estado `Exited (0)` (son tareas de una sola vez).

Verificar que el frontend responde localmente:

```bash
curl -sS http://127.0.0.1:8099/api/method/ping
# Esperado: {"message":"pong"}
```

## 4. Ejecutar el bootstrap de TorniAlum (solo la primera vez)

Desde la carpeta del stack en el servidor (o consola del stack en Dockge):

```bash
docker compose exec -T backend /home/frappe/frappe-bench/env/bin/python /opt/tornialum/scripts/bootstrap_server.py
docker compose restart backend frontend websocket
```

Esto configura en una sola pasada:

- Empresa Tornialum, GTQ, Guatemala, sin IVA, plan contable.
- Almacenes Tienda y Tienda norte, UOMs/presentaciones, listas de precios.
- Catálogo de muestra y stock inicial.
- Roles y permisos.
- Página TorniAlum, formatos de impresión, cupones, redirección e `app_include_js`.
- Contraseñas nuevas y aleatorias para las cuentas.

Ver las credenciales generadas:

```bash
docker compose exec -T backend cat /home/frappe/frappe-bench/sites/frontend/private/tornialum_credentials.txt
```

Guardar esas credenciales en un lugar seguro. El script de bootstrap tiene un
marcador para no volver a ejecutarse por accidente sobre una instalación ya
inicializada. **No ejecutarlo de nuevo en producción** salvo que se sepa lo que se hace.

Verificar acceso local (si se publicó el puerto):

```bash
curl -sS -I http://127.0.0.1:8099/login
```

## 5. Configurar Cloudflare y el subdominio

Opción A: `cloudflared` corre como contenedor en la red `homelab-net`.

- En Cloudflare Zero Trust → Tunnels → Public Hostname:
  - Subdominio: `tornialum.tudominio.com`
  - Service: `http://tornialum-frontend:8080`

Opción B: `cloudflared` corre en el host del servidor.

- Service: `http://127.0.0.1:8099`
- Mantener `TORNIALUM_BIND=127.0.0.1` para que el puerto no quede público.

En ambos casos:

- Habilitar **WebSockets** en la configuración del túnel/proxy (necesario para Frappe).
- Verificar `https://tornialum.tudominio.com/login`.
- Al iniciar sesión, la raíz `/desk` redirige a `/desk/tornialum`.
- El administrador tiene el botón **ERPNext avanzado** hacia `/desk/stock`.

## 6. Actualizaciones futuras (flujo versionado)

### Cambios de código/interfaz

Ejemplo: cambiar textos, JS, CSS, endpoints, logo, plantillas de impresión estáticas.

1. Editar y probar en local.
2. `git add ... && git commit -m "..." && git push`
3. Esperar a que GitHub Actions publique la nueva imagen `:latest` y `:sha-...`.
4. En el servidor, actualizar de forma controlada:

```bash
# Desde la carpeta del stack:
docker compose pull
docker compose up -d
```

Dockge también permite hacer **Pull & Recreate** del stack.

### Cambios que tocan base de datos o configuración Frappe

Ejemplo: nuevo campo personalizado, permisos, DocType, formato de impresión
creado en BD, datos iniciales, etc.

1. Crear un script en `migrations/` con nombre secuencial, por ejemplo:

```text
migrations/001_agregar_campo_x.py
```

2. Hacer commit/push y esperar la nueva imagen.
3. **Antes de actualizar**, respaldar:

```bash
docker compose exec -T backend bench --site frontend backup --with-files
```

4. Descargar la imagen nueva y ejecutar migraciones:

```bash
docker compose pull
docker compose run --rm --entrypoint /home/frappe/frappe-bench/env/bin/python backend /opt/tornialum/scripts/migrate_server.py
docker compose up -d
docker compose restart backend frontend websocket
```

El runner registra cada migración aplicada en la tabla `tornialum_migrations` y
no vuelve a ejecutar los archivos ya aplicados.

## 7. Watchtower: recomendación

Para TorniAlum **no se recomienda activar actualizaciones automáticas sin
control** al principio, porque ERPNext puede requerir migraciones de base de
datos y respaldos previos.

Si más adelante se decide usar Watchtower:

- Usar `WATCHTOWER_LABEL_ENABLE=true`.
- Poner el label `com.centurylinklabs.watchtower.enable=true` **solo** en los
  contenedores de aplicación de TorniAlum, nunca en `db`, `redis` ni en otros
  stacks del servidor.
- Tener claro que Watchtower actualiza la imagen pero **no ejecuta** el runner
  de migraciones de TorniAlum; para cambios de BD usar el flujo controlado del
  punto anterior.
- Mantener respaldos automáticos de `tornialum_db-data` y `tornialum_sites`.

## 8. Respaldos recomendados

Respaldar base y archivos de Frappe:

```bash
docker compose exec -T backend bench --site frontend backup --with-files
```

Los respaldos quedan en el volumen `tornialum_sites`, en
`/home/frappe/frappe-bench/sites/frontend/private/backups/`. Copiarlos
periódicamente fuera del servidor o a otro volumen.

Para una copia completa de infraestructura, respaldar también los volúmenes
`tornialum_db-data` y `tornialum_sites` con el stack detenido o usando una
herramienta de backup de volúmenes Docker.

## Notas de aislamiento

- Contenedores: `tornialum-*`.
- Volúmenes: `tornialum_db-data`, `tornialum_sites`, `tornialum_logs`,
  `tornialum_redis-queue-data`.
- Red interna: `tornialum_net`.
- Solo el frontend se conecta a `homelab-net` para el proxy.
- No se publican puertos de MariaDB ni Redis.

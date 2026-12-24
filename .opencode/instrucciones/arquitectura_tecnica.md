# Arquitectura técnica y operación

## Entorno

- Ubuntu/Linux host: `/home/lufi/frappe_docker`
- Docker Compose project: `frappe_docker`
- Archivos compose:
  - `pwd.yml` (stack ERPNext)
  - `compose.local-port.yaml` (puerto 8090 + parches montados)
- URL local: `http://localhost:8090`
- ERPNext/Frappe: v16
- Base de datos: MariaDB 11.8 (contenedor `frappe_docker-db-1`)
- Redis cache/queue, backend, frontend nginx, websocket, queue-short/long, scheduler

## Estrategia de interfaz

La interfaz nueva se construye como una capa simplificada sobre ERPNext:

- Página(s) personalizadas de Frappe con HTML/CSS/JS propio.
- Llamadas a métodos backend personalizados (`frappe.call`) para operaciones transaccionales.
- Los documentos base siguen siendo de ERPNext: `Sales Invoice`, `Purchase Order`, `Purchase Receipt`, `Purchase Invoice`, `Payment Entry`, `Stock Entry`, `Stock Reconciliation`, `Sales Order`, etc.
- No se eliminan DocTypes del core.
- Los menús estándar de ERPNext se ocultan para roles simplificados usando Roles/Perfiles, `block_modules`, iconos de escritorio y roles de página.
- El administrador conserva un acceso “Avanzado ERPNext”.

## Marca

- Azul base: `#0348aa`
- Blanco y negro
- Logo: `/home/lufi/frappe_docker/logotipo/LogoTornialum.jpg`
- Todos los formatos de impresión deben incluir logo y datos de empresa.

## Archivos persistentes en host

- `patches/point_of_sale.py`: parche previo de POS nativo (se conserva para el acceso avanzado del administrador).
- `patches/point_of_sale.css`: tema visual previo del POS nativo (referencia; la UI nueva usa su propio tema).
- `patches/tornialum_api.py`: API backend completa de la capa TorniAlum (montada en `apps/frappe/frappe/tornialum_api.py`).
- `patches/tornialum_page/`: JS y CSS de la página nueva `tornialum` (montados en `apps/erpnext/erpnext/selling/page/tornialum/`).
- `patches/tornialum_redirect.js`: redirección de `/desk` a `/desk/tornialum` (montado en assets públicos).
- `patches/setup_base.py`, `setup_tornialum.py`, `setup_permissions.py`, `setup_ui.py`, `setup_access.py`, `finalize_credentials.py`, `sync_page.py`, `rebuild_clean.sh`: scripts de reconstrucción/configuración repetible.
- `compose.local-port.yaml`: puerto 8090 y puntos de montaje (logo, API, página, redirect JS).
- `.opencode/instrucciones/`: documentación de este proyecto.
- `.opencode/credenciales_tornialum.txt`: credenciales generadas (permisos 600, no versionar).
- `backups_pre_reset/backups/`: respaldo de seguridad previo al primer reinicio limpio.
- `manual/`: manual por fases de la etapa anterior (pendiente de actualizar).

## Operación Docker

Levantar:

```bash
cd /home/lufi/frappe_docker
./start-erpnext.sh
```

o:

```bash
cd /home/lufi/frappe_docker
docker compose -p frappe_docker -f pwd.yml -f compose.local-port.yaml up -d
```

Detener sin borrar:

```bash
docker compose -p frappe_docker -f pwd.yml -f compose.local-port.yaml down
```

Reinicio limpio (destructivo, solo porque se decidió iniciar limpio):

```bash
docker compose -p frappe_docker -f pwd.yml -f compose.local-port.yaml down -v
```

Antes de ejecutar `down -v`, copiar respaldos fuera del volumen `sites`.

## Modelo de datos y reglas técnicas

### Impuestos
- No usar plantillas de IVA en compras ni ventas.
- Configurar empresa y productos sin impuestos por defecto.
- Eliminar/desactivar plantillas de impuestos de la empresa.

### Presentaciones / UOM
- Unidad base por producto: `Nos` (o `Unidad`).
- UOM alternativas:
  - `Media docena`: factor 6
  - `Docena`: factor 12
  - `Medio ciento`: factor 50
  - `Ciento`: factor 100
- `Item UOM` / `UOM Conversion Detail` en cada producto según presentaciones activas.
- Precios independientes por `Item Price` con `uom` y `price_list` (Minorista/Mayorista).
- En ventas, usar `uom` y `conversion_factor` para descontar stock en unidad base.

### Inventario inmediato
- POS usa Sales Invoice con `update_stock=1` e `is_pos/created using POS` según validación necesaria para que el stock y contabilidad se actualicen al enviar la venta.
- El cierre de caja se mantiene para cuadre, pero no es el disparador del descuento de inventario.
- Compra: stock sube al enviar Purchase Receipt.
- Traslado: Stock Entry Material Transfer enviado.

### Compra rápida transaccional
Un endpoint backend recibe proveedor, almacén, items, costos, tipo de pago y modo de recepción y:
- Crea Purchase Order submit.
- Crea Purchase Receipt (submit inmediato o draft para bodega).
- Si es recepción inmediata: submit PR; crear y submit Purchase Invoice; si contado, crear y submit Payment Entry.
- Si es recepción pendiente: guardar PR draft; al confirmar bodega, submit PR, crear PI y Payment si aplica.
- Actualizar `Item.standard_rate` con el costo nuevo.
- Todo dentro de manejo transaccional con rollback si falla.
- Sin impuestos.

### POS / ventas
- Endpoint de apertura/cierre de caja usando POS Opening/Closing o mecanismo equivalente; el stock no depende del cierre.
- Endpoint de venta:
  - Valida sesión de caja abierta del usuario/sucursal.
  - Crea Sales Invoice con items (presentaciones convertidas), sin impuestos, `update_stock=1`, payments; submit; stock y contabilidad inmediatos.
  - Si pago parcial: saldo queda pendiente.
  - Si contra entrega: sin pago; estado pendiente.
  - Guarda datos de entrega/courier/guía en campos personalizados o referencia.
- Endpoint cobrar saldo: Payment Entry contra Sales Invoice; actualiza estado.
- Endpoint devolución: Sales Invoice Return / Credit Note con restock; reembolso efectivo o cambio.
- Endpoint reserva: Sales Order con reserve_stock=1; constancia imprimible; vencimiento/anticipo según reglas.

### Reportes
- Endpoints backend con consultas SQL/ORM sobre Sales Invoice, Purchase Receipt/Order, Payment Entry, Bin/SLE, Stock Reservation.
- Respuestas optimizadas para carga rápida.
- Rol cajero: solo ventas propias/sucursal.
- Rol bodega: inventario.
- Rol administrador: dashboard completo.

## Reinicio limpio: secuencia segura

1. Crear/actualizar documentación en `.opencode/instrucciones`.
2. Ejecutar backup ERPNext con archivos.
3. Copiar respaldo fuera del volumen `sites` a una carpeta en host.
4. Bajar contenedores y eliminar volúmenes (`down -v`).
5. Levantar stack; esperar create-site.
6. Configurar sitio limpio (empresa, cuentas, almacenes, usuarios, roles, moneda, sin IVA).
7. Instalar capa TorniAlum, página(s), endpoints, estilos, formatos de impresión y datos de prueba.
8. Probar integralmente.

## Seguridad

- 4 cuentas operativas: `admin@tornialum.local`, `bodega@tornialum.local`, `pos@tornialum.local`, `posnorte@local.com`; contraseñas aleatorias generadas en la entrega final.
- La cuenta técnica integrada `Administrator` quedó asegurada con contraseña aleatoria no operativa.
- `admin@tornialum.local` es el administrador y conserva acceso avanzado a ERPNext (`/desk/stock` y menús estándar).
- Operaciones backend verifican rol de usuario antes de ejecutar.
- Las operaciones internas usan `flags.ignore_permissions` en cada documento solo después de validar el rol.
- No exponer datos financieros a cajero/bodega; el servidor filtra ventas del cajero y vistas de bodega.

## Puesta en marcha / reconstrucción limpia

Secuencia automatizada en `patches/rebuild_clean.sh` (solo usar si se decide borrar datos):

1. `docker compose -p frappe_docker -f pwd.yml -f compose.local-port.yaml down -v`
2. `./start-erpnext.sh` y esperar fin de `create-site`.
3. Copiar scripts de `patches/` al backend y ejecutar en orden:
   - `setup_base.py` (empresa/setup wizard)
   - `setup_tornialum.py` (estructura, catálogo, stock inicial, perfiles)
   - `setup_permissions.py` (permisos por rol)
   - `setup_ui.py` (página, formatos, cupones, sync JS/CSS)
   - `setup_access.py` (iconos, redirect JS en `site_config.json`, sidebar)
   - `finalize_credentials.py` (contraseñas nuevas)
4. Reiniciar `backend`, `frontend` y `websocket` para recargar `site_config.json`.
5. Verificar `ping`, credenciales y limpieza de documentos transaccionales.

## Estado final verificado (diciembre 2026)

- 6 productos de muestra, 44 precios Minorista/Mayorista por presentación.
- Stock inicial: 50 unidades por producto en Tienda - T; 25 en Tienda norte - T.
- 0 facturas de venta/compra, 0 pagos, 0 reservas, 0 traslados de prueba.
- 0 plantillas de impuesto de venta/compra (sin IVA).
- Formatos de impresión `Recibo TorniAlum` y `Constancia Reserva TorniAlum` con logo.
- Interfaz `/desk/tornialum` verificada en Chromium para administrador, bodega y cajero; logo cargado y pestañas por rol correctas.

## Pruebas mínimas de aceptación

- Compra contado con recepción directa → stock sube, factura pagada, costo actualizado.
- Compra crédito con recepción bodega → stock sube al confirmar, factura pendiente, pago posterior.
- POS venta mostrador contado → stock baja inmediata, recibo impreso.
- POS pago parcial → saldo pendiente, cobro rápido desde recientes.
- POS envío Forza con guía y contra entrega → stock baja al enviar, pago pendiente, marcar pagado suma a caja/banco.
- Devolución parcial/total → stock sube, reembolso o cambio con diferencia.
- Reserva sin anticipo vence → libera stock; con anticipo no vence automáticamente.
- Traslado Tienda ↔ Tienda norte → stock se mueve al instante.
- Reportes por rol y dashboard admin.
- Menús ERPNext ocultos para cajero/bodega; acceso avanzado para admin.
- IVA ausente en compras, ventas y recibos.

## Versionado y despliegue (nueva etapa)

- Repositorio limpio local en `/home/lufi/frappe_docker` (sin historial de `frappe/frappe_docker`); los archivos upstream originales quedaron en `/home/lufi/frappe_docker_upstream_backup/`.
- Repositorio GitHub previsto: `Luis0523/tornialum-erpnext` (público).
- Imagen GHCR: `ghcr.io/luis0523/tornialum-erpnext:latest` y `ghcr.io/luis0523/tornialum-erpnext:sha-<commit>`, construida por `.github/workflows/build-push.yml`.
- `Dockerfile`: `FROM frappe/erpnext:v16.34.1` + copia de `patches/tornialum_api.py`, `patches/tornialum_page/`, `patches/tornialum_redirect.js`, `logotipo/LogoTornialum.jpg`, parches POS nativos y scripts en `/opt/tornialum/scripts/`; migraciones en `/opt/tornialum/migrations/`.
- `deploy/compose.server.yml`: stack de producción aislado (`tornialum-backend`, etc.), volúmenes fijos `tornialum_db-data`, `tornialum_sites`, `tornialum_logs`, `tornialum_redis-queue-data`, red `tornialum_net`, frontend en `homelab-net` con alias `tornialum-frontend`.
- Secretos solo en `.env` del servidor; `.env.example` documenta variables.
- Primera instalación: `bootstrap_server.py` ejecuta setup_base (si no existe empresa), setup_tornialum, setup_permissions, setup_ui, setup_access y finalize_credentials; escribe credenciales en `/home/frappe/frappe-bench/sites/frontend/private/tornialum_credentials.txt` y marca `.tornialum_bootstrap_done`.
- Cambios futuros: push a main → imagen nueva; cambios de BD/configuración mediante archivos numerados en `migrations/` y `migrate_server.py`.
- Actualización recomendada: controlada (respaldo, pull, migraciones, `up -d`), sin Watchtower automático en la etapa inicial.
- Local: `pwd.yml` + `compose.local-port.yaml` + `start-erpnext.sh` siguen siendo el entorno de desarrollo con bind mounts; `patches/rebuild_clean.sh` sirve para reconstrucción local limpia.

# Historial y decisiones del proyecto

## Etapa previa (antes del reinicio limpio)

Se configuró una instancia ERPNext 16 para TorniAlum usando Docker Compose (`pwd.yml` + `compose.local-port.yaml`) publicando el frontend en el puerto 8090, porque el 8080 estaba ocupado por el proxy del proyecto `coex`.

### Configuración lograda antes del reinicio

- Empresa `Tornialum`, Guatemala, moneda GTQ, IVA 12% incluido inicialmente.
- Almacenes: Tienda, Bodega 1, Bodega 2, Bodega 3, luego Tienda norte.
- Productos de muestra: agarradores, chapas, tornillo, perfil de aluminio.
- Listas Minorista/Mayorista, cupones CUPON10/CUPON15, precios mayoristas.
- Clientes MIN/MAY con códigos automáticos, proveedores demo.
- POS estándar con POS Profile POS Tienda y Pos norte - T; apertura/cierre, recibos, firma.
- Reportes personalizados de ventas, stock y caja.
- Manual PDF/HTML en `/home/lufi/frappe_docker/manual/`.

### Problemas resueltos antes del reinicio

1. **Login fallido**: usuario correcto era `Administrator`, luego se crearon usuarios.
2. **Cost Center permission**: se otorgaron permisos de lectura al rol POS.
3. **POS no mostraba clientes creados desde POS**: faltaba `customer_group`/territorio; se establecieron defaults y se corrigieron clientes.
4. **POS “Items not found”**: el POS tomaba un solo grupo de producto por defecto; se parcheó `get_parent_item_group` para cargar todos los grupos permitidos (`patches/point_of_sale.py`) y se ajustó el perfil.
5. **“POS Opening Entry Exists”**: la apertura pertenecía a otro usuario; se explicó cerrar con el usuario dueño o generar cierre.
6. **Textos en inglés**: se agregaron traducciones de etiquetas faltantes del POS vía doctype `Translation`.
7. **Tema visual POS**: se creó `patches/point_of_sale.css` con azul, sombras y mejor tipografía.
8. **Selección de POS sin cliente**: comportamiento normal de ERPNext.

### Decisiones de negocio tomadas para la nueva etapa

- La simplificación aplica a **todos** los usuarios.
- Se descarta el uso operativo complejo de ERPNext; se construirá una capa simplificada nueva.
- **IVA eliminado por completo** de la operación (compras, ventas, POS, recibos y configuración).
- Compra rápida solo la registra el **administrador**.
- Bodega solo confirma recepción de compras y realiza traslados.
- El administrador puede marcar compra como recibida directamente.
- Compras pueden ser **contado o crédito**.
- Compra automática genera orden de compra, recepción, factura y pago si es contado.
- Costo nuevo de compra actualiza el costo por defecto del producto.
- POS será una pantalla **completamente nueva**, conservando toda la funcionalidad actual.
- POS incluye presentaciones: unidad, media docena, docena, medio ciento y ciento; no todos los productos tienen todas; precios independientes por presentación y lista.
- Presentaciones confirmadas: Unidad, Media docena (6), Docena (12), Medio ciento (50), Ciento (100).
- Inventario se actualiza inmediatamente en compras, ventas y traslados.
- POS mantiene pagos parciales y anticipos; botón rápido para cobrar saldo desde Pedidos recientes.
- Envíos integrados en POS como tipo de entrega Mostrador/Envío.
- Courier por ahora solo **Forza**, con número de guía.
- Contra entrega: stock baja al enviar; pago pendiente hasta marcar pagado; al pagar entra a caja/banco.
- Devoluciones totales o parciales; producto vuelve a inventario; reembolso en efectivo o cambio por otro producto, cobrando/devolviendo diferencia.
- Reservas: anticipo opcional con monto; fecha esperada de retiro y fecha límite.
- Reserva sin anticipo vence automáticamente a la fecha límite y libera stock.
- Reserva con anticipo **no se vence automáticamente**; el administrador decide si devolver, conservar o aplicar.
- Reserva genera Constancia de Reserva imprimible.
- Sucursales por ahora: Tienda y Tienda norte; transferencias permitidas a administrador y bodega.
- Reportes: cajero solo sus ventas; bodega inventario; administrador todo.
- Reportes admin: ventas día/mes/año, por sucursal, ganancia aproximada = ventas − costo, productos estrella, baja rotación, stock bajo/agotado, compras recientes, caja y bancos, contra entregas pendientes.
- Finanzas: contabilidad simplificada en la UI; administrador conserva acceso a contabilidad completa de ERPNext en modo avanzado.
- No habrá usuario contador.
- Lotes/series/vencimientos/fabricación/calidad/proyectos quedan ocultos; estructura de lotes se puede conservar por debajo.
- Inicio limpio: se puede borrar la base/sitio actual y empezar de cero.
- Usuarios finales: administrador (`admin@tornialum.local`), bodega (`bodega@tornialum.local`), POS Tienda (`pos@tornialum.local`), POS Norte (`posnorte@local.com`).
- Contraseñas: se generan nuevas y se entregan al final.
- Marca: azul `#0348aa`, blanco y negro; logo en `logotipo/LogoTornialum.jpg` (1176×1176).
- Catálogo inicial limpio, con productos de prueba de los ejemplos anteriores y opción de agregar más.

## Etapa actual

- **Fecha:** 22 de diciembre de 2026
- Se creó esta carpeta `.opencode/instrucciones/` antes de reiniciar, para conservar memoria del proyecto.
- Siguiente acción: respaldar la instancia actual, ejecutar el reinicio limpio autorizado y construir la nueva estructura y capa TorniAlum.

## Registro de cambios de implementación

> A partir de aquí, agregar una entrada por cada avance importante: fecha, acción, resultado y archivos creados/modificados.

- **2026-12-22**: Se documenta objetivo, alcance, especificación funcional, arquitectura e historial en `.opencode/instrucciones/`.

- **2026-12-22 (implementación completa de la capa TorniAlum)**:
  - Respaldo previo creado en `/home/lufi/frappe_docker/backups_pre_reset/backups/20261222_221509-*` antes de borrar volúmenes.
  - Reinicio limpio realizado con `docker compose ... down -v` y reconstrucción repetible mediante `patches/rebuild_clean.sh`.
  - Scripts de configuración persistentes creados en `patches/`:
    - `setup_base.py`: empresa Tornialum, GTQ, Guatemala, plan contable, sin IVA/demo.
    - `setup_tornialum.py`: cuentas, almacenes Tienda/Tienda norte, UOMs y presentaciones, listas Minorista/Mayorista, clientes/proveedores demo, campos personalizados, catálogo de muestra, stock inicial, reservas de stock, perfiles POS.
    - `setup_permissions.py`: permisos por rol copiando primero los permisos estándar de ERPNext para no romper el acceso del administrador.
    - `setup_ui.py`: página `tornialum`, icono de escritorio, sidebar, formatos de impresión `Recibo TorniAlum` y `Constancia Reserva TorniAlum`, cupones `CUPON10`/`CUPON15`, sincronización de JS/CSS.
    - `setup_access.py`: oculta iconos estándar a cajero/bodega (solo ven TorniAlum; el administrador conserva ERPNext), configura `app_include_js` y simplifica sidebar.
    - `finalize_credentials.py`: genera contraseñas aleatorias nuevas para las 4 cuentas operativas y asegura la cuenta técnica `Administrator`.
  - Capa backend montada: `patches/tornialum_api.py` (endpoints de catálogo, inventario, compras, recepción, traslados, POS, caja, cobros, devoluciones/cambios, reservas, finanzas y reportes).
  - Capa frontend montada: `patches/tornialum_page/tornialum.js` y `tornialum.css`; redirección de raíz con `patches/tornialum_redirect.js`; logo montado en frontend como `/assets/erpnext/images/LogoTornialum.jpg`.
  - Flujos validados en base limpia antes del reinicio final: compra contado inmediata, compra crédito con recepción bodega y pago posterior, traslado inmediato, venta POS con stock inmediato, pago parcial y cobro rápido, contra entrega con envío Forza/guía, devolución con reembolso, cambio con diferencia cobrada, reservas sin/con anticipo, vencimiento automático sin anticipo, resolución de anticipo por administrador, caja con cuadre y reportes/finanzas.
  - Validación final tras último reinicio limpio: 6 productos, 44 precios, stock Tienda 50/u y Tienda norte 25/u por producto, 0 facturas/compras/pagos/reservas/traslados de prueba, 0 plantillas de IVA, 4 usuarios operativos + cuenta técnica, UI verificada con Chromium para administrador, bodega y cajero.
  - Credenciales finales guardadas en `.opencode/credenciales_tornialum.txt`; no se documentan contraseñas en este historial.
  - Nota: el manual existente en `manual/` corresponde a la etapa anterior y queda pendiente de regeneración si se desea documentación impresa actualizada.

- **2026-12-22 (corrección de permisos de precio en POS)**:
  - Se detectó que el modal “Agregar producto” del POS mostraba el precio como editable para el cajero.
  - Corregido en frontend: el precio queda de solo lectura para cajeros en POS, cambios y reservas; solo el administrador puede editarlo.
  - Reforzado en backend (`tornialum_api.py`): en ventas POS, cambios y reservas, si el usuario no es administrador se ignora cualquier precio enviado y se usa siempre el precio de la lista Minorista/Mayorista configurada para la presentación.
  - Validado visualmente con Chromium: cajero ve precio `readonly`; administrador lo ve editable.

- **2026-12-23/24 (versionado y despliegue en servidor)**:
  - Se separó el repositorio local del clon original de `frappe/frappe_docker`; los archivos upstream se movieron a `/home/lufi/frappe_docker_upstream_backup/`.
  - Se preparó un repositorio limpio de TorniAlum con:
    - `Dockerfile` derivado de `frappe/erpnext:v16.34.1` que incluye API, página, JS/CSS, logo, redirect, parches POS nativo y scripts de bootstrap/migración.
    - `.github/workflows/build-push.yml` para construir y publicar `ghcr.io/luis0523/tornialum-erpnext:latest` y `:sha-<commit>` en GHCR al hacer push a `main`.
    - `deploy/compose.server.yml` para Dockge: contenedores `tornialum-*`, volúmenes `tornialum_*`, red interna `tornialum_net`, frontend conectado a `homelab-net`, puerto local configurable (`127.0.0.1:8099` por defecto), secretos vía `.env`.
    - `deploy/.env.example`, `deploy/README.md`, `scripts/server_bootstrap.sh`, `scripts/server_migrate.sh`.
    - `patches/bootstrap_server.py` (bootstrap único con marcador `.tornialum_bootstrap_done`) y `patches/migrate_server.py` con carpeta `migrations/` y tabla `tornialum_migrations`.
  - Se quitó el commit interno de los scripts de setup para que el bootstrap del servidor pueda ejecutar todo en una sola transacción y el wrapper local haga el commit.
  - Se validó el stack de producción completo en local con una copia temporal: imagen construida, `compose.server.yml` levantado, `create-site`, `bootstrap_server.py`, login admin, `/desk/tornialum`, logo, redirect y reportes; luego se eliminaron contenedores/volúmenes de prueba.
  - Se eligió actualización controlada (no Watchtower automático por ahora) para evitar cambios de esquema sin migración/respaldo; se documenta cómo habilitarlo después solo con labels en contenedores de aplicación.

- **2026-12-27 (plantilla Excel para levantamiento de inventario)**:
  - Revisado el modelo actual de catálogo/inventario en `tornialum_api.py` y `setup_tornialum.py`: `Item`, `Item Group`, `UOM`/presentaciones, `Item Price` Minorista/Mayorista, `Item.standard_rate`, `Item Reorder` y stock por `Bin`.
  - Creada `plantillas/Plantilla_Inventario_TorniAlum.xlsx` con hojas `Instrucciones`, `Productos`, `Categorías`, `Presentaciones`, `Resumen`, `Ejemplo` y `Listas`.
  - Incluye validaciones de Excel, listas desplegables, formato condicional, estado de validación por fila, stock inicial por sucursal, precios por presentación y resumen automático de inventario/ingreso potencial.
  - Creados `scripts/generar_plantilla_inventario.py` (regeneración reproducible) y `scripts/validar_plantilla_inventario.py` (validación en seco y extracción JSON normalizada para futura carga masiva).
  - Creado `patches/importar_inventario.py` (copiado a `/opt/tornialum/scripts/` en la imagen y montado en local) para carga masiva idempotente desde el JSON: crea/actualiza `Item`, `Item Price`, `Item Reorder`, categorías/UOM faltantes y stock inicial con `Stock Reconciliation`; soporta `--dry-run`, `--omitir-stock` y `--forzar-stock`.
  - Documentado el mapeo completo Excel → ERPNext y el flujo de carga en `plantillas/README.md`; pendiente recibir el archivo lleno de la empresa para revisión/estandarización y ejecutar la carga masiva.

# Migraciones TorniAlum

Los cambios que solo tocan **código de la capa TorniAlum** (Python, JS, CSS, logo,
plantillas de impresión estáticas) no necesitan migración: van en la imagen nueva.

Los cambios que tocan **base de datos o configuración de Frappe** (campos
personalizados, permisos, DocTypes, valores por defecto, datos iniciales, etc.)
deben agregarse aquí como scripts numerados:

```text
migrations/001_descripcion.py
migrations/002_otra_descripcion.py
```

Convenciones:

- Usar nombre secuencial y descriptivo.
- El script se ejecuta dentro del contenedor backend con `frappe` disponible.
- Debe ser idempotente en lo posible.
- Antes de ejecutar migraciones en el servidor, hacer respaldo de la base y de `sites`.
- El runner `migrate_server.py` registra cada archivo aplicado en la tabla
  `tornialum_migrations` y no lo vuelve a ejecutar.

Ejemplo de uso en el servidor (desde la carpeta del stack en Dockge):

```bash
docker compose exec -T backend python /opt/tornialum/scripts/migrate_server.py
docker compose restart backend frontend websocket
```

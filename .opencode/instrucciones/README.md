# Proyecto TorniAlum · ERPNext simplificado

Carpeta de instrucciones, plan, objetivo e historial del proyecto.

## Archivos

| Archivo | Contenido |
|---|---|
| `README.md` | Índice y resumen ejecutivo |
| `objetivo_y_plan.md` | Objetivo, alcance final y fases de implementación |
| `especificacion_funcional.md` | Reglas de negocio y comportamiento de cada pantalla |
| `arquitectura_tecnica.md` | Arquitectura, componentes, archivos y operación |
| `historial_decisiones.md` | Historial de lo hecho antes, problemas resueltos y decisiones tomadas |

## Resumen ejecutivo

TorniAlum usa ERPNext 16 como motor de inventario, ventas, compras y contabilidad, pero la interfaz para los usuarios será una **capa nueva, simple y con identidad visual propia**:

- Color base: `#0348aa`
- Blanco y negro como complementos
- Logo: `/home/lufi/frappe_docker/logotipo/LogoTornialum.jpg`
- Sin IVA en toda la operación
- Inventario actualizado inmediatamente en compras, ventas y traslados
- Pantallas nuevas para POS, compra rápida, recepciones, inventario/traslados, catálogo, finanzas y reportes
- El administrador conserva acceso al ERPNext completo en modo avanzado
- Roles finales: Administrador, Bodega, Cajero POS Tienda y Cajero POS Norte

## Estado

- Fecha de inicio de esta etapa: diciembre 2026
- **Implementación base completada y validada** sobre sitio limpio.
- Se ejecutó respaldo de seguridad previo en `backups_pre_reset/backups/`.
- Se reconstruyó la base con scripts repetibles en `patches/`.
- Sistema final limpio: 6 productos de muestra con presentaciones y precios, stock inicial, sin documentos transaccionales de prueba y sin IVA.
- Credenciales nuevas generadas en `.opencode/credenciales_tornialum.txt` (permisos 600; no versionar).
- Pantalla principal nueva: `/desk/tornialum` (la raíz `/desk` redirige allí).
- Acceso avanzado ERPNext para administrador: botón **ERPNext avanzado** hacia `/desk/stock`.
- Los archivos de esta carpeta y el logo se conservan fuera de los volúmenes de Docker.

## Regla de documentación

Toda decisión nueva, cambio relevante, migración o corrección debe anotarse en `historial_decisiones.md` y, si cambia el alcance, actualizar el archivo correspondiente.

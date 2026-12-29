# Análisis y priorización de pruebas manuales

Fuente: `pruebas-manuales/prueba-1.pdf` (23 páginas, 44 casos de prueba).

## 1. Resumen ejecutivo

El PDF cubre tres módulos:

| Módulo / sección | Casos | Fallos documentados | Parciales / pendientes |
|---|---:|---:|---|
| Módulo 1: POS (ventas) | 20 | 3 marcados como fallidos + 1 fallo condicionado (`pago insuficiente`) + 1 bug de usabilidad (`cursor en el buscador`) | Varios casos solo tienen captura, sin veredicto escrito |
| Apertura / cierre de caja | 8 | 1 marcado como fallido (`monto negativo`) + 1 fallo sin severidad (`mensajes al cerrar caja`) | Varios sin veredicto escrito |
| Módulo 2: Compras | 10 | 1 marcado como fallido (`doble clic en Registrar compra`) | 2 parciales (`cantidades` y `costos` negativos/cero) + 1 pendiente (`cuentas por pagar al crédito`) |
| Módulo 3: Recepciones | 6 | 0 documentados | Todos solo tienen captura, sin resultado escrito |

El informe original está incompleto como registro QA:

- Solo 5 fallos tienen formalmente `Estado: Prueba fallida` y `Severidad`.
- Hay 2 fallos funcionales adicionales sin estado/severidad (`pago insuficiente` y `mensajes al cerrar caja`).
- Hay 1 bug de usabilidad descrito en texto pero sin ficha (`cursor en el buscador`).
- Hay 2 casos parciales (`cantidades` y `costos` en compras) y varios casos sin veredicto escrito.
- El módulo 3 completo (6 casos) solo presenta capturas.

## 2. Errores encontrados y clasificación por facilidad y urgencia

### 2.1 Fáciles y urgentes — hacer primero (P1)

| ID | Hallazgo | Módulo | Severidad PDF | Facilidad | Por qué es urgente |
|---|---|---|---|---|---|
| F-01 | **Descuento negativo permitido**: `-10 %` incrementa el total de Q190 a Q209 | POS | Alta | **Fácil** | Cobro incorrecto al cliente |
| F-02 | **Descuento mayor a 100 % permitido**: `110 %` genera total negativo `-Q19` | POS | Alta | **Fácil** (mismo arreglo que F-01) | Total negativo e inconsistencia contable |
| F-03 | **Montos negativos en pagos permitidos**: `-Q50` en efectivo; la venta se registra con pago Q0 y saldo pendiente | POS | Alta | **Fácil** | Venta con datos de pago inválidos |
| F-04 | **Apertura de caja con monto negativo permitida**: `-Q100` y confirma `POS-OPE-2026-00003` | Caja | Alta | **Fácil** | Saldos iniciales y arqueos incorrectos |
| F-05 | **Doble clic en “Registrar compra” genera órdenes duplicadas**: `PUR-ORD-2026-00005` a `00009` | Compras | Alta | **Fácil en frontend / Media en backend** | Duplica inventario y obligaciones financieras |
| F-06 | **Pago insuficiente en cobro normal**: factura Q190 con pago Q100 y saldo Q90 | POS | No indicada | **No es defecto según especificación funcional** | La especificación funcional establece que el pago parcial está permitido y deja saldo pendiente; el caso debe corregirse en el informe QA |
| F-07 | **Cursor del buscador se pierde al escribir**: no se puede buscar bien; con “alu” no muestra resultados | POS | No indicada (propongo **Media/Alta**) | **Fácil** | Bloquea o dificulta la búsqueda de productos en venta |

### 2.2 Urgentes, pero requieren más diagnóstico o definición (P2)

| ID | Hallazgo | Módulo | Severidad PDF | Facilidad | Acción |
|---|---|---|---|---|---|
| F-08 | **Mensajes contradictorios al cerrar caja**: muestra simultáneamente `Caja cerrada: POS-CLO-2026-00003`, `Ocurrió un error` y `Entrada de apertura no válida` | Caja | No documentada; propongo **Alta/Media** | **Media** | Evitar doble envío del modal, proteger cierre duplicado en backend y separar confirmación de error de refresco |
| F-09 | **Cantidades negativas o cero en compras**: acepta `-5` y `0`, muestra totales negativos, pero bloquea con “Agregue productos” | Compras | Media | **Fácil** | Validar cada línea antes de calcular totales y mostrar mensaje específico (“La cantidad debe ser mayor que cero”); validar también en backend |
| F-10 | **Costos negativos o cero en compras**: acepta costo `-Q95`, bloquea al final con mensaje en inglés “Grand Total debe ser >= 0.0” | Compras | Media | **Fácil** | Validar costo unitario `> 0` antes del cálculo, mensaje en español; probar además costo `Q0.00` |

### 2.3 Pendientes de verificación / cierre documental

| ID | Punto | Estado recomendado |
|---|---|---|
| P-01 | **Compra al crédito y cuentas por pagar**: en el módulo 2 la sección “Cuentas por pagar” quedó vacía, pero el módulo 3 muestra `ACC-PINV-2026-00003` por Q95.00 después de recepción y facturación | **Parece funcionar como diseño**; cerrarlo formalmente en el informe |
| P-02 | **Costo unitario exactamente Q0.00** | Falta ejecutar y documentar; con la corrección F-10 debe rechazarse con mensaje claro |
| P-03 | **Módulo 3 completo (6 casos)**: recepción, existencias, almacén destino, recepciones duplicadas, estado de orden, cuentas por pagar | Las capturas muestran evidencia, pero **no hay resultado/estado escrito**; completar registro QA |
| P-04 | **Modal técnico “Cabeza de gastos cambiada”** aparece en las capturas de recepción | Revisar si es un mensaje esperado de ERPNext o un aviso técnico que debería ocultarse |
| P-05 | **Varios casos del módulo 1 y 2** (cupones, presentaciones, pago múltiple, cliente vacío, etc.) solo tienen capturas sin veredicto escrito | Formalizar como aprobados/fallidos en el documento |

## 3. Prevención de errores futuros del mismo tipo

Además de corregir los casos anteriores, se debe generalizar la validación para evitar que aparezcan variantes del mismo problema:

1. **Números finitos y rangos en frontend y backend**: rechazar `NaN`, infinitos, negativos, ceros no permitidos y porcentajes fuera de rango en todos los formularios de dinero/cantidad.
2. **Validación también en backend**: no confiar solo en `min`/`max` HTML ni en validaciones de la UI; cualquier endpoint puede invocarse directamente.
3. **Protección contra doble envío**: deshabilitar el botón mientras se procesa toda acción asíncrona, tanto en modales como en botones de página; añadir idempotencia en backend para compras y ventas.
4. **Mensajes coherentes**: no mostrar éxito y error a la vez; separar el resultado de la operación del refresco de pantalla.
5. **Conservar foco/cursor** cuando un formulario se re-renderice mientras el usuario escribe.
6. **Validar en compras, traslados, devoluciones, reservas, cobros, caja y productos** con reglas equivalentes a las de POS/compras.
7. **Evitar totales negativos** en la interfaz incluso antes de enviar el formulario.

## 4. Orden de trabajo recomendado

### Fase 1 — Quick wins (fáciles + urgentes)

1. Validar descuentos `0–100 %` → resuelve F-01 y F-02.
2. Validar pagos `>= 0` y no filtrar negativos en silencio → resuelve F-03.
3. Validar apertura y cierre de caja `>= 0` → resuelve F-04 y previene variantes.
4. Deshabilitar botones mientras se procesa la acción y añadir idempotencia en compras/ventas → mitiga F-05 y futuros duplicados.
5. Corregir cursor del buscador → F-07.
6. Revisar y documentar que F-06 (pago parcial) es comportamiento permitido por especificación.

### Fase 2 — Cierre de caja y validaciones de compras

7. Corregir mensajes al cerrar caja y proteger cierre duplicado → F-08.
8. Validar cantidades y costos en compras con mensajes claros en español → F-09 y F-10.
9. Reforzar validaciones en formularios restantes (traslados, devoluciones, reservas, pagos de compras, productos).

### Fase 3 — Cierre QA

10. Ejecutar el caso de costo `Q0.00`.
11. Formalizar los 6 casos del módulo 3 y los casos sin veredicto.
12. Verificar si el modal “Cabeza de gastos cambiada” es comportamiento esperado.
13. Cerrar la observación de cuentas por pagar al crédito.

## 5. Criterios de aceptación sugeridos

- Descuento `-10` o `110 %`: rechazado en pantalla y también en llamada directa al backend; total nunca cambia incorrectamente ni queda negativo.
- Pago negativo: rechazado; no se crea `Sales Invoice`.
- Apertura/cierre de caja con monto negativo: rechazado; no se crea el documento.
- Varios clics en “Registrar compra” o “Cobrar / Enviar venta”: se crea **un solo** documento.
- Buscador: al escribir, el cursor permanece en su posición y los productos se filtran correctamente.
- Cierre de caja: un único mensaje coherente con el estado real (éxito o error), sin mensajes simultáneos contradictorios.
- Compras: cantidad y costo inválidos se rechazan antes de calcular totales, con texto en español.
- Pago parcial: permitido por especificación, mostrando claramente saldo pendiente.

## 6. Correcciones aplicadas

Fecha: 2026-12-28.

### Estado por hallazgo

| ID | Estado | Cambio realizado |
|---|---|---|
| F-01 / F-02 | **Corregido** | El frontend valida y revierte descuentos fuera de `0–100 %`; el backend rechaza el valor con mensaje claro y valida también el descuento de cupones. El total nunca se calcula negativo. |
| F-03 | **Corregido** | Se rechazan montos de pago negativos en frontend y backend; los negativos ya no se ignoran silenciosamente. También se rechaza que la suma de pagos supere el total de la venta. |
| F-04 | **Corregido** | Apertura de caja rechaza montos negativos en frontend y backend (`open_cash`). También se validan montos contados en `close_cash`. |
| F-05 | **Corregido** | Se deshabilitan botones mientras se procesa la acción (todos los modales y botones de POS/compras/traslados). Se añadió idempotencia con `request_id` en `Purchase Order` y `Sales Invoice` para evitar duplicados por doble clic o reintento de red. |
| F-06 | **Aclarado, no era defecto** | La especificación funcional permite pago parcial con saldo pendiente; se mantiene el comportamiento y se documenta la corrección del caso de prueba. |
| F-07 | **Corregido** | El buscador de POS conserva la posición del cursor al re-renderizar los resultados. |
| F-08 | **Corregido** | Se evita doble envío del modal, se bloquea/serializa el cierre duplicado en backend, se separa el refresco de pantalla del resultado del cierre y se mejora la extracción de mensajes de error. |
| F-09 | **Corregido** | Compras valida cada línea antes de calcular/enviar: cantidad `> 0` y mensaje específico en español; los totales ya no se muestran negativos. |
| F-10 | **Corregido** | Compras exige costo unitario `> 0` antes del cálculo y en backend, con mensaje en español. El caso `Q0.00` queda rechazado con mensaje claro. |
| F-11 (prevención) | **Corregido** | Se añadieron validaciones numéricas finitas en traslados, devoluciones, cambios, reservas, cobros, pagos de compras, productos y caja para evitar variantes de montos negativos o inválidos. |

### Archivos modificados

- `patches/tornialum_api.py`: helpers de validación numérica (`_number`, `_non_negative`, `_positive`, `_percentage`), validación de descuentos, pagos, caja, compras, traslados, devoluciones, reservas, productos y pagos; idempotencia y bloqueo de cierre de caja.
- `patches/tornialum_page/tornialum.js`: validaciones espejo en frontend, bloqueo de botones durante operaciones asíncronas, corrección del cursor del buscador, mensajes de error más claros y separación entre éxito de operación y refresco de pantalla.
- `patches/setup_tornialum.py`: campos personalizados `tl_request_id` en `Sales Invoice` y `Purchase Order`.
- `migrations/001_idempotencia_solicitudes.py`: migración idempotente para agregar `tl_request_id` en instalaciones existentes.

### Migración requerida en servidor

Los campos de idempotencia requieren aplicar la migración antes o junto con el despliegue:

```bash
docker compose exec -T backend python /opt/tornialum/scripts/migrate_server.py
docker compose restart backend frontend websocket
```

Si no se ha aplicado la migración, el código evita fallar usando `_has_field`, pero la idempotencia backend queda inactiva hasta aplicarla.

### Verificación realizada

- `node --check patches/tornialum_page/tornialum.js`
- `python3 -m py_compile patches/tornialum_api.py patches/setup_tornialum.py migrations/001_idempotencia_solicitudes.py`
- Pruebas directas contra la instancia local ERPNext/TorniAlum:
  - Descuentos `-10 %` y `110 %` rechazados por backend.
  - Pago negativo y pago superior al total rechazados.
  - Pago parcial permitido y registrado con saldo pendiente.
  - Venta repetida con el mismo `request_id` devuelve la misma factura.
  - Apertura/cierre negativos rechazados; cierre duplicado rechazado con mensaje claro.
  - Compra con cantidad/costo `0` o negativo rechazada; compra repetida con el mismo `request_id` devuelve la misma orden.
  - Reservas con anticipo negativo, cantidad cero o anticipo mayor al total rechazadas.
- Pruebas de datos revertidas al finalizar; la base local quedó sin documentos transaccionales de prueba.

## 7. Revisión de inventario, envíos, reservas y PDFs

Fecha: 2026-12-28.

### Inventario en tiempo real

- **Ventas POS:** validado que una venta descuenta `actual_qty` en el `Bin` inmediatamente al enviar la factura (ej.: Tienda CH-001 50 → 48 con venta de 2 unidades).
- **Compras:** validado que una compra con recepción inmediata sube el stock inmediatamente (ej.: Tienda AL-001 50 → 55 con compra de 5). En modo `Bodega`, el stock no cambia hasta que la recepción se confirma; al recibirla sí se refleja (ej.: +4 unidades) y se genera la factura de compra.
- **Traslados:** validado que mueven existencias entre Tienda y Tienda norte al instante.
- **Reservas:** ahora el inventario muestra **físico, reservado y disponible** por sucursal. Se validó que una reserva de 3 unidades sobre 48 físicas deja 45 disponibles y 3 reservadas; no permite reservar más que lo disponible. Al cancelar o vencer una reserva sin anticipo, el stock reservado se libera automáticamente.
- **Reservas con anticipo vencidas:** no se cancelan automáticamente; quedan pendientes para decisión del administrador.
- **Retiro de reserva:** al retirar, se genera la factura, se descuenta el inventario físico y se libera la reserva (validado: 48 físicas y 3 reservadas → 45 físicas y 0 reservadas).
- **Tiempo real:** el backend publica el evento `tornialum_inventory_changed` tras ventas, compras/recepciones, traslados, devoluciones, reservas, retiros y cancelaciones. La interfaz de Inventario y Reservas se suscribe y refresca automáticamente, con respaldo de actualización cada 10 segundos y botón “Actualizar”.
- **Sección de inventario:** renovada con tarjetas de resumen (valor de inventario, unidades físicas, reservadas, productos con alerta) y **tres gráficas**: existencias por sucursal, estado del catálogo y productos con más existencias.

### Envíos

- La opción **Envío** ahora exige courier Forza, **número de guía** y **dirección de envío** (`tl_shipping_address` en `Sales Invoice`).
- El inventario se descuenta inmediatamente al enviar, incluso en contra entrega.
- El pago contra entrega queda pendiente como saldo; el botón de pedidos recientes se muestra como **“Marcar pagado”** y al cobrar se registra el ingreso y se actualiza el estado.
- Se eliminó “Contra entrega” como método de pago manual duplicado; solo se usa mediante la casilla de pago contra entrega.
- Los envíos y su dirección/guía se muestran en el recibo imprimible.

### Reservas y cotizaciones / PDFs

- Se creó la **Cotización** desde el POS (botón “Cotizar”): toma el carrito actual, cliente, fecha de validez, notas y descuento/cupón; guarda una `Quotation` y lanza su PDF. También se listan las cotizaciones recientes en la pestaña Reservas con botón PDF.
- Formatos de impresión actualizados y verificados generando PDF real:
  - `Recibo TorniAlum` (Sales Invoice): corregido el pagado cuando el cobro se hizo mediante `Payment Entry`; incluye pagos, dirección de envío, guía, courier y firmas.
  - `Constancia Reserva TorniAlum` (Sales Order): anticipo/saldo formateados, sucursal, condiciones de vencimiento y firma.
  - `Cotización TorniAlum` (Quotation): cliente, vigencia, artículos, descuento, condiciones y firma.
- Se configuró `host_name` interno (`http://frontend:8080`) para que `wkhtmltopdf` dentro del backend pueda cargar el logo y generar PDFs correctamente.

### Migraciones nuevas

- `migrations/002_inventario_envios_pdfs.py`: agrega `tl_shipping_address` en `Sales Invoice`, actualiza los tres formatos de impresión y configura `host_name` si no existe.
- `patches/setup_ui.py` y `patches/setup_access.py` actualizados para instalaciones limpias.

### Verificación adicional realizada

- Pruebas directas contra ERPNext local (con rollback y limpieza): venta, compra inmediata, compra en bodega + recepción, traslado, reserva, sobre-reserva rechazada, expiración automática, retiro, envío COD, cobro, cotización con descuento y generación de los tres PDFs (`%PDF` válido).

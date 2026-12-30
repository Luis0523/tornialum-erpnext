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

---

## 8. Nuevas pruebas: `PRUEBAS2.5V.pdf` y `PRUEBAS3V.pdf`

### 8.1 `PRUEBAS2.5V.pdf` (43 páginas)

Documento ampliado con la suite completa de 5 módulos: **59 pruebas formales** más observaciones/sugerencias.

#### Módulo 1: POS (19 pruebas)

| Prueba | Estado | Observación principal |
|---|---|---|
| Venta con caja cerrada | Satisfactoria | Bloquea con “Debe abrir la caja antes de vender” |
| Venta con carrito vacío | Satisfactoria | Bloquea con “El carrito está vacío” |
| Cursor en el buscador | **Falla reportada** | El cursor se descontrola al escribir; no se puede buscar |
| Búsqueda de productos | Satisfactoria por nombre | Pendiente verificar búsqueda por código y categoría |
| Búsqueda de producto inexistente | Satisfactoria | Muestra “No hay productos para mostrar” |
| Cantidades negativas | Satisfactoria | Rechaza con “Cantidad inválida” |
| Cantidad cero | Satisfactoria | Rechaza correctamente |
| Cantidad superior al inventario | Satisfactoria | Rechaza con “No hay stock suficiente en Unidad” |
| Descuentos negativos | **Fallida – Alta** | `-10 %` incrementa el total de Q190 a Q209 |
| Descuento superior al 100 % | **Fallida – Alta** | `110 %` genera total `-Q19` |
| Cupón inexistente | Satisfactoria | Rechaza cupón; sugiere validar al ingresar |
| Cupones válidos | Satisfactoria | Sugiere mostrar “Cambio” en vez de saldo negativo |
| Montos negativos en pagos | **Fallida – Alta** | `-Q50` termina registrando pago Q0 y saldo Q190 |
| Pago insuficiente | **Fallo / regla a confirmar** | Factura Q190 con pago Q100 y saldo Q90 |
| Pago con múltiples métodos | Satisfactoria | Q100 efectivo + Q90 tarjeta; pendiente verificar Finanzas |
| Eliminación de productos | Satisfactoria | Recalcula total; pendiente eliminar último producto |
| Cliente con campos vacíos | Satisfactoria | Rechaza con “Escriba el nombre” |
| Cambio de presentación | Satisfactoria | Media docena ×2 = Q1,700; pendiente verificar conversión de stock |
| Existencias según presentación | Satisfactoria | Rechaza 9 medias docenas; sugiere mostrar máximo disponible |

#### Módulo 1.2: Apertura y cierre de caja (8 pruebas + 1 hallazgo)

| Prueba | Estado | Observación principal |
|---|---|---|
| Apertura con monto negativo | **Fallida – Alta** | Permite `-Q100` y crea `POS-OPE-2026-00003` |
| Apertura sin fondo inicial | Satisfactoria | Permite Q0 |
| Apertura con montos decimales | Satisfactoria | Acepta Q100.50; pendiente verificar cierre |
| Validación de caracteres no numéricos | Satisfactoria | Restringe letras/caracteres |
| Cancelación de apertura | Satisfactoria | Mantiene caja cerrada y limpia campos |
| Apertura con saldo inicial válido | Satisfactoria | Q500 y `POS-OPE-2026-00006` |
| Persistencia del estado de caja | Satisfactoria | Conserva estado e identificador tras recargar |
| Inconsistencia de mensajes al cerrar caja | **Fallida** | Muestra éxito + “Ocurrió un error” + “Entrada de apertura no válida” |
| **Hallazgo adicional: saldo de Caja Q0.00** | **Pendiente de verificar** | Panel muestra Q0 pese a apertura con Q500; aclarar si mide saldo o ventas |

#### Módulo 2: Compras (10 pruebas)

| Prueba | Estado | Observación principal |
|---|---|---|
| Compra sin productos | Satisfactoria | “Agregue productos” |
| Cantidades negativas o cero | Parcial – Media | Acepta `-5` y `0`; total `-Q475`; mensaje genérico “Agregue productos” |
| Costos negativos o cero | Parcial – Media | Acepta `-Q95`; bloqueo con mensaje técnico en inglés; pendiente Q0 |
| Varios productos y costos | Satisfactoria | Total correcto; pendiente decimales; sugiere columna subtotal |
| Cambiar presentación | Satisfactoria | Media docena actualiza costo y total |
| Compra al contado | Satisfactoria | `PUR-ORD-2026-00001`; sugiere traducir estados y notificaciones |
| Compra al crédito | Pendiente de verificar | Cuentas por pagar vacías antes de recepción; luego se confirma en Módulo 3 |
| Compra pendiente de recepción | Satisfactoria | Stock no sube hasta recibir |
| Compra con otro almacén | Satisfactoria | Asocia `MAT-PRE-2026-00004` a Tienda norte |
| Presionar repetidamente “Registrar compra” | **Fallida – Alta** | Genera órdenes `PUR-ORD-2026-00005` a `00009` |

#### Módulo 3: Recepciones (6 pruebas)

| Prueba | Estado | Observación principal |
|---|---|---|
| Confirmación de recepción | Satisfactoria | Procesa y retira pendiente; sugiere simplificar mensaje técnico “Cabeza de gastos cambiada” |
| Actualización de existencias | Satisfactoria | Inventario sube correctamente |
| Validación del almacén destino | Satisfactoria | Solo actualiza Tienda norte |
| Prevención de recepciones duplicadas | Satisfactoria | Procesa una sola vez |
| Actualización del estado de OC | Satisfactoria | Diferencia pagado / pendiente / por recibir; sugiere traducir y colorear |
| Cuentas por pagar tras recepción/facturación | Satisfactoria | Genera `ACC-PINV-2026-00003`; cierra observación de compra a crédito |

#### Módulo 4: Inventarios y traslados (8 pruebas)

| Prueba | Estado | Observación principal |
|---|---|---|
| Traslado entre el mismo almacén | Satisfactoria | Rechaza; sugiere excluir origen del destino |
| Traslado sin productos | Satisfactoria | “Agregue productos al traslado” |
| Cantidades negativas o cero | Satisfactoria para negativas | Pendiente caso cero; sugiere validar en campo |
| Traslado superior al stock | Satisfactoria | Rechaza; sugiere mostrar stock disponible |
| Traslado válido entre sucursales | Parcial | `MAT-STE-2026-00001`; pendiente verificar ambos almacenes; advertencia contable “Costo de Ventas - T” |
| Múltiples productos/presentaciones | Satisfactoria en registro | `MAT-STE-2026-00002`; conversión correcta; advertencia contable recurrente |
| Prevención de traslados duplicados | Parcial – Media | Un solo traslado, pero mensajes simultáneos de éxito y bloqueo |
| Validación de stock mínimo | Satisfactoria | Estado “Bajo” correcto; pendiente verificar alerta en panel |

#### Módulo 5: Productos (8 pruebas + 1 sugerencia visual)

| Prueba | Estado | Observación principal |
|---|---|---|
| Campos obligatorios vacíos | Parcial – Baja | Muestra solo “Ocurrió un error” genérico |
| **Sugerencia visual** | — | “Presentaciones y precios” con bajo contraste sobre blanco |
| Código de producto duplicado | Parcial – Baja | “Error desconocido”; no indica que `AL-001` ya existe |
| Precios y costos negativos o cero | Parcial – Media | Acepta negativos/cero y bloquea con mensaje genérico; no se pudo aislar precio Q0 |
| Producto válido QA-001 | Satisfactoria – Reevaluación | Producto creado; pendiente verificar precios y stock mínimo |
| Configuración de presentaciones | Satisfactoria – Reevaluación | Agrega “Medio ciento” a AG-002 sin perder stock/presentaciones |
| Edición de producto existente | Satisfactoria | Actualiza QA-001 sin duplicar; conserva precios de PRO-004 |
| Configuración de stock mínimo | Satisfactoria para Tienda | Rechaza negativos con mensaje específico; sugiere evitar aviso genérico redundante |
| Integración productos ↔ POS/Compras/Inventario | Aprobado | Datos integrados; pendiente verificar precio mayorista Q70 |

### 8.2 `PRUEBAS3V.pdf` (18 páginas) — Revalidación

| Prueba | Estado actual | Observación |
|---|---|---|
| Barra de búsqueda de productos | **Falla reportada** | El puntero se descontrola al escribir |
| Descuentos negativos | Corregido parcialmente | Backend rechaza con “El descuento debe estar entre 0 y 100”; la interfaz aún mostraba total Q209 antes de enviar |
| Descuentos superiores al 100 % | Corregido parcialmente | Backend rechaza; interfaz aún mostraba total `-Q19` antes de enviar |
| Cupones inválidos | Aprobado con observaciones | Rechaza `TEST123`; validación tardía al intentar cobrar |
| Cambio al aplicar cupones válidos | **No corregido** | Cupón 15 % aplica, pero saldo negativo y rechazo “El total de los pagos no puede superar el total”; falta calcular “Cambio” |
| Pagos negativos (intento 1) | Prueba bloqueada | Mensaje `Entrada de Apertura de PdV POS-OPE-2026-00006 está desactualizada. Cierre el PdV y cree una nueva.` |
| Pagos negativos (intento 2) | **No corregido – Alta** | Según el informe, acepta `-Q50` y registra factura `ACC-SINV-2026-00005` con pago Q0 |
| Pagos insuficientes en contado | **No corregido – Alta** | Según el informe, registra `ACC-SINV-2026-00006` con pago insuficiente y deja saldo al cliente genérico |
| Revalidación del cierre de caja | Corregido y aprobado | `POS-CLO-2026-00007` sin mensajes de error; sugiere mejorar contraste del modal |
| Apertura de caja con monto negativo | Corregido y aprobado | Rechaza con mensaje específico |
| Cantidades negativas/cero en compras | **No corregido – Media** | Según el informe, `-5` genera total `-Q475` y rechaza con “Agregue productos” |
| Costos unitarios negativos en compras | Parcial | Muestra mensaje específico, pero la interfaz aún genera total negativo |
| Órdenes de compra duplicadas | Parcial | Registra una sola orden (`PUR-ORD-2026-00011`) pero aparece mensaje de bloqueo por conflicto |
| Recepción de mercancía | Parcial / observación | `MAT-PRE-2026-00011` procesa bien y actualiza stock, pero persiste “Cabeza de gastos cambiada” |
| Traslado individual | Parcial / pendiente | `MAT-STE-2026-00005` correcto, pero persisten advertencias de “Costo de Ventas - T” |
| Traslado de múltiples productos | Parcial / pendiente | `MAT-STE-2026-00006` correcto; persisten 4 advertencias contables |
| Traslados duplicados por múltiples clics | Parcial – Media | `MAT-STE-2026-00007` no se duplica, pero persisten mensajes de bloqueo y advertencias |

### 8.3 Errores y pendientes consolidados de las nuevas pruebas

1. **Cambio en efectivo:** permitir efectivo recibido mayor al total y mostrar **Cambio**, en lugar de saldo negativo/rechazo. (Pendiente / nuevo requerimiento)
2. **Pago insuficiente en contado:** definir regla de negocio; el informe pide exigir pago completo en contado y permitir parciales solo con autorización/cliente identificado. (Decisión de negocio pendiente)
3. **Pagos negativos, descuentos y cantidades/costos negativos:** el informe 3V los marca como no corregidos/parciales; sin embargo, el código desplegado ya contiene validaciones en frontend y backend. Conviene **revalidar con caché limpio** para descartar que la evidencia provenga de la versión anterior del frontend.
4. **Cursor del buscador:** sigue apareciendo como falla en el encabezado de 3V; revalidar con la versión actual.
5. **Mensajes técnicos en recepción:** eliminar/simplificar “Cabeza de gastos cambiada”.
6. **Advertencias contables en traslados:** revisar configuración de cuenta “Costo de Ventas - T”, duplicidad de avisos y traducción.
7. **Mensajes contradictorios en operaciones concurrentes:** compras y traslados muestran bloqueo/confirmación simultáneos; reforzar bloqueo visual/idempotencia y mensajes.
8. **Productos:** mensajes específicos para campos vacíos, código duplicado y precios/costos inválidos; mejorar contraste de “Presentaciones y precios”.
9. **Sesión de caja desactualizada:** `POS-OPE-2026-00006` quedó de un día anterior y bloquea nuevas ventas; cerrar y abrir caja nueva para continuar pruebas.
10. **Verificaciones pendientes:** decimales en cierre de caja, eliminar último producto del carrito, conversión de presentaciones a stock, registro individual de pagos múltiples en Finanzas, precio mayorista Q70, persistencia de precios/stock mínimo, alerta de stock bajo en panel, traducción de estados (“To Receive and Bill”, etc.).

### 8.4 Corregido según la revalidación 3V

- Cierre de caja sin mensajes contradictorios (corregido y aprobado).
- Apertura de caja con monto negativo rechazada (corregido y aprobado).
- Cupones inválidos rechazados funcionalmente (aprobado con observación de validación tardía).
- Producto válido, presentaciones, edición, stock mínimo negativo e integración con módulos (reevaluación satisfactoria).
- Recepción, actualización de stock, almacén destino, prevención de duplicados y cuentas por pagar (satisfactorias).

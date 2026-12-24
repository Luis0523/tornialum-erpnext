# Especificación funcional detallada

## 1. Compra rápida (Administrador)

### Objetivo
Registrar una compra en una sola pantalla y dejar inventario, factura y pago listos sin navegar por varios formularios de ERPNext.

### Campos de pantalla
- Proveedor (seleccionar o crear rápido)
- Fecha
- Almacén destino (`Tienda - T` o `Tienda norte - T`)
- Productos:
  - Producto
  - Presentación / UOM de compra
  - Cantidad
  - Costo unitario (precargado desde el costo actual del producto)
  - Subtotal
- Tipo de pago: Contado / Crédito
- Método de pago (si contado): Efectivo, Transferencia, Depósito, etc.
- Referencia de pago (opcional)
- Observaciones
- Modo de recepción: Bodega confirma / Recibir ahora (administrador)

### Reglas
- Sin IVA.
- Al cambiar el costo de un producto, se actualiza el costo por defecto del producto al guardar la compra.
- Genera automáticamente:
  1. Orden de compra enviada.
  2. Recepción de compra:
     - Si “Recibir ahora”: enviada inmediatamente → inventario sube.
     - Si “Bodega confirma”: queda pendiente; inventario sube al confirmar bodega.
  3. Factura de compra enviada.
  4. Si contado: Payment Entry enviado contra la factura.
  5. Si crédito: la factura queda pendiente por pagar.
- Debe ser transaccional: si falla un paso, no dejar documentos a medias.

### Recepción por bodega
- Bodega ve lista de recepciones pendientes.
- Botón **Recibir** por compra.
- Al recibir: enviar recepción, actualizar inventario; factura/pago se crean si no existían (según diseño transaccional acordado).
- Si el administrador marcó “Recibir ahora”, la recepción no aparece pendiente.

### Cuentas por pagar
- Vista simple de facturas de compra con saldo pendiente.
- Administrador puede registrar pago posterior: método, monto, referencia.
- Al pagar, se crea Payment Entry y baja la deuda.

## 2. Productos / Catálogo

### Campos
- Código de producto (automático o manual según definición)
- Nombre
- Línea / categoría
- Unidad base (Nos/Unidad)
- Costo actual
- Precio minorista base
- Precio mayorista base
- Presentaciones:
  - Unidad
  - Media docena (6)
  - Docena (12)
  - Medio ciento (50)
  - Ciento (100)
  - Por producto se activan solo las que apliquen.
  - Precio independiente por presentación en Minorista y Mayorista.
- Stock mínimo por almacén
- Stock actual por almacén (solo lectura en ficha)
- Activo/Inactivo
- Descripción corta / observaciones

### Reglas
- Un producto puede venderse en varias presentaciones.
- El inventario se controla en unidad base.
- Ejemplo: 1 Docena = 12 unidades; vender 2 docenas descuenta 24 unidades.
- No se muestran lotes, series, vencimientos, barcode, fabricación, calidad ni proyectos.
- Se conserva estructura de lotes deshabilitada/oculta por si se necesita después.

## 3. Inventario y traslados

### Vista de inventario
- Filtros por sucursal/almacén y producto.
- Tabla con producto, categoría, stock por almacén, total, stock mínimo, estado (OK/Bajo/Agotado).
- Indicadores visuales claros: rojo agotado, amarillo bajo, verde OK.
- Búsqueda rápida por nombre/código.

### Traslado
- Campos: almacén origen, almacén destino, productos (producto, presentación, cantidad), observaciones.
- Al guardar se crea y envía Stock Entry Material Transfer.
- Stock se mueve inmediatamente entre sucursales.
- Permitido para administrador y bodega.

### Ajustes
- Si se requiere conteo/ajuste, pantalla simple de ajuste de inventario (Stock Reconciliation) opcional; no exponer herramientas complejas.

## 4. POS TorniAlum

### Acceso
- Página nueva con marca TorniAlum.
- Cajero POS Tienda usa perfil/almacén `Tienda - T`.
- Cajero POS Norte usa perfil/almacén `Tienda norte - T`.
- Administrador puede usar ambos o vista de consulta.

### Apertura / cierre de caja
- Apertura: monto inicial por método de pago (normalmente efectivo).
- Cierre: total esperado por método, monto contado, diferencia.
- El cierre no debe retrasar el descuento de inventario: el inventario ya se actualizó al vender.
- El cierre consolida el cuadre diario de caja.

### Venta
- Seleccionar cliente (obligatorio; cliente de mostrador por defecto/primero).
- Buscar producto por nombre/código.
- Seleccionar presentación disponible; mostrar precio de la lista que corresponda.
- Cantidad, descuento/cupón, total.
- Tipo de entrega:
  - **Mostrador**: entrega inmediata.
  - **Envío**: seleccionar courier Forza y escribir número de guía.
- Forma de pago:
  - Efectivo, tarjeta, transferencia, depósito, cheque.
  - Pago parcial permitido: cobrar una parte, dejar saldo pendiente.
  - Anticipo: registrar monto recibido.
  - Contra entrega: no cobrar al momento; queda pendiente hasta confirmar.
- Referencia de pago.
- Al enviar la venta:
  - Crear y enviar factura de venta con actualización de inventario inmediata.
  - Sin IVA.
  - Registrar pago(s) recibidos.
  - Imprimir recibo (automático o botón) con firma.

### Pedidos recientes
- Lista con cliente, total, estado (pagado, parcial, pendiente/contra entrega), tipo de entrega, sucursal.
- Acciones:
  - Ver detalle
  - Imprimir recibo
  - **Pagar saldo** (si tiene saldo pendiente)
  - **Marcar pagado** (para contra entrega)
  - **Registrar devolución**
  - **Reimprimir**

### Pagos parciales y saldo
- Venta con pago parcial: saldo queda como cuenta por cobrar.
- Cobro rápido desde Pedidos recientes: elegir método y monto; se aplica a la factura; actualiza saldo.
- Si queda pagada, estado pasa a pagada.

### Contra entrega
- Venta marcada contra entrega: inventario descontado al enviar; pago pendiente.
- Cuando se marca pagado: elegir método de cobro (efectivo/transferencia/banco), registrar Payment Entry al cliente; dinero entra a caja o banco; estado pagado.

### Devoluciones
- Desde Pedidos recientes, seleccionar factura/original.
- Total o parcial por producto/cantidad.
- El producto regresa al inventario.
- Opciones:
  - Reembolso en efectivo.
  - Cambio por otro producto (se puede cobrar o devolver diferencia).
- Registrar el documento de devolución y actualizar stock y finanzas.

### Reservas
- Botón Reservar producto en POS.
- Campos: cliente, producto, presentación, cantidad, precio, anticipo (sí/no y monto), fecha esperada de retiro, fecha límite, notas.
- No descuenta inventario físico; lo reserva.
- Genera Constancia de Reserva imprimible (formato de reserva tipo cotización).
- Si no tiene anticipo y vence la fecha límite: se libera la reserva automáticamente.
- Si tiene anticipo: no vence automáticamente; permanece activa hasta decisión del administrador (devolver, conservar/aplicar).
- Al retirar: convertir en venta, descontar inventario, aplicar anticipo y cobrar saldo.
- Al cancelar: liberar reserva; manejo del anticipo según decisión del administrador.

## 5. Envíos

- Integrado en POS como tipo de entrega `Envío`.
- Courier por ahora: Forza.
- Campo número de guía.
- Datos de envío/dirección del cliente.
- Pago: contra entrega, depósito/transferencia u otro.
- El envío genera el movimiento de inventario inmediato.
- Administrador puede ver pedidos enviados y marcar pagos contra entrega.

## 6. Finanzas simples

- Solo administrador.
- Tarjetas/indicadores:
  - Saldo en caja
  - Saldos en bancos
  - Ventas del día/mes
  - Compras/gastos recientes
  - Cuentas por cobrar (saldos de clientes/POS parcial/contra entrega)
  - Cuentas por pagar (compras a crédito)
- Listas simples de movimientos de ingresos y salidas.
- Contabilidad completa de ERPNext disponible en modo avanzado para administrador.

## 7. Reportes por rol

### Cajero
- Mis ventas (por día/turno/sucursal), total vendido, métodos de pago, saldo pendiente.

### Bodega
- Inventario actual por almacén, stock bajo/agotado, recepciones pendientes, traslados recientes.

### Administrador
- Ventas día, mes, año
- Ventas por sucursal
- Ganancia aproximada = ventas − costo del producto vendido
- Productos más vendidos / producto estrella
- Productos con baja rotación
- Stock bajo y agotado
- Compras recientes
- Caja y bancos
- Cuentas por cobrar / contra entrega pendientes
- Cuentas por pagar
- Reportes inmediatos con filtros simples.

## 8. Restricciones y principios

- No borrar ni modificar el core de ERPNext de forma destructiva.
- Las pantallas nuevas se construyen como capa simplificada; ERPNext sigue siendo el motor.
- Sin IVA.
- No mostrar al usuario módulos y campos que no necesita.
- Identidad visual: azul `#0348aa`, blanco, negro, logo TorniAlum.
- Los datos actuales se reinician; no hay información real que conservar.

# Objetivo y plan de implementación

## Objetivo

Construir una interfaz simplificada para TorniAlum sobre ERPNext que:

1. Reduzca la complejidad de uso para todos los usuarios.
2. Automatice las operaciones diarias clave: compra, recepción, venta, cobro, traslado, devolución, reserva y reportes.
3. Mantenga la robustez de ERPNext por debajo para inventario, cuentas, ventas y compras.
4. Use la identidad visual de TorniAlum: azul `#0348aa`, blanco, negro y logo.
5. Opere sin IVA.
6. Actualice inventario de inmediato en cada operación que corresponda.

## Alcance final acordado

### Usuarios y roles

Solo 4 usuarios:

| Usuario | Rol funcional | Responsabilidades |
|---|---|---|
| `admin@tornialum.local` | Administrador | Todo: compras, catálogo, inventario, finanzas, reportes, POS, acceso avanzado ERPNext |
| `bodega@tornialum.local` | Bodega | Confirmar recepción de compras, transferencias entre sucursales, ver inventario |
| `pos@tornialum.local` | Cajero POS Tienda | POS Tienda, apertura/cierre de caja, ventas, reservas, cobros y devoluciones |
| `posnorte@local.com` | Cajero POS Norte | POS Norte, apertura/cierre de caja, ventas, reservas, cobros y devoluciones |

Las contraseñas se generan nuevas durante la implementación y se entregan al finalizar.

### Sucursales / almacenes

- `Tienda - T`
- `Tienda norte - T`

Las transferencias entre sucursales las pueden hacer el administrador y bodega.

### Sin IVA

Se elimina el IVA de:

- Compras
- Ventas
- POS
- Recibos
- Plantillas de impuestos
- Cálculos y experiencias de usuario

Los precios son finales.

### Compras

- Solo el administrador puede registrar compras.
- Pantalla nueva: **Compra rápida**.
- Al registrar una compra se generan automáticamente:
  - Orden de compra
  - Recepción de compra (pendiente o recibida directamente)
  - Factura de compra
  - Pago automático si es de contado
- Bodega puede confirmar la recepción para que entre inventario.
- El administrador también puede marcar “recibido directamente”.
- Compra a crédito: queda saldo pendiente en una vista simple de cuentas por pagar.
- Costo automático:
  - El costo del producto aparece precargado desde el costo actual del producto.
  - Si el administrador cambia el costo, se guarda como nuevo costo por defecto del producto.
- El inventario entra al confirmar la recepción (o al recibir directamente).
- Sin IVA.

### Catálogo comercial

- Catálogo inicial limpio, con productos de prueba basados en los ejemplos anteriores y posibilidad de agregar más.
- Ficha simple de producto:
  - Código
  - Nombre
  - Línea/categoría
  - Unidad base
  - Costo actual
  - Precio minorista
  - Precio mayorista
  - Presentaciones disponibles
  - Precios independientes por presentación y por lista de precios
  - Stock mínimo por almacén
  - Stock actual por sucursal
- Presentaciones posibles:
  - Unidad
  - Media docena (6 unidades)
  - Docena (12 unidades)
  - Medio ciento (50 unidades)
  - Ciento (100 unidades)
- No todos los productos tienen que tener las 5 presentaciones; se configuran las que aplique a cada producto.
- Los precios de cada presentación son independientes (pueden variar entre Minorista y Mayorista).
- Lotes, series, vencimientos, barcodes, fabricación, calidad y proyectos quedan ocultos por ahora; la estructura de lotes puede conservarse por debajo.

### Inventario

- El stock se actualiza inmediatamente en:
  - Recepción de compra
  - Venta POS / envío
  - Transferencia entre sucursales
- El reporte de inventario debe mostrar existencias actualizadas al instante.
- Debe mostrar stock bajo y agotado claramente.
- Se puede ver stock por sucursal y total.

### POS nuevo

Pantalla completamente nueva, simple, con todas las funciones actuales:

- Apertura y cierre de caja
- Cliente
- Búsqueda y selección de producto
- Presentaciones del producto con precio correspondiente
- Listas de precios Minorista y Mayorista
- Cupones y descuentos
- Métodos de pago: efectivo, tarjeta, transferencia, depósito, cheque
- Pago parcial y saldo pendiente
- Anticipos
- Cobro rápido de saldo desde Pedidos recientes
- Referencia de pago
- Recibo con firma
- Pedidos recientes
- Tipo de entrega: **Mostrador** o **Envío**
- Envíos con courier Forza y número de guía
- Pago contra entrega, depósito o transferencia
- Devoluciones totales o parciales
- Reembolso en efectivo o cambio de producto
- Reservas de producto con constancia imprimible
- Descuento inmediato de inventario al vender/enviar
- Marca TorniAlum: azul `#0348aa`, blanco, negro y logo

### Envíos y contra entrega

- La opción de envío está dentro del mismo POS como tipo de entrega.
- Por ahora solo courier **Forza**, con número de guía; el catálogo de couriers queda preparado para agregar más.
- Envío puede pagarse contra entrega o por depósito/transferencia.
- Si es contra entrega:
  - El inventario se descuenta al enviar.
  - El pago queda pendiente hasta que se marque como pagado.
  - Al marcarlo pagado, el dinero se registra en caja o banco y el pedido se marca cobrado.
- Devoluciones:
  - Totales o parciales.
  - El producto regresa al inventario.
  - Reembolso en efectivo o cambio por otro producto.
  - En cambio, se cobra o devuelve la diferencia.

### Reservas / apartados

- Opción de reservar producto desde el POS.
- Campos:
  - Cliente
  - Producto
  - Cantidad y presentación
  - Precio
  - Anticipo opcional y monto
  - Fecha esperada de retiro
  - Fecha límite
  - Notas
- Genera una **Constancia de Reserva** imprimible tipo cotización / hoja de reserva.
- El producto queda reservado, no descontado del inventario físico hasta la entrega.
- Regla de vencimiento:
  - Reserva sin anticipo: vence en la fecha límite y libera el stock automáticamente.
  - Reserva con anticipo: **no se vence automáticamente**; queda pendiente hasta que el administrador decida devolver el anticipo, conservarlo o aplicarlo.
- Al retirar se convierte en venta, se descuenta inventario, se aplica anticipo y se cobra saldo.

### Finanzas simples

- Pantalla simple para administrador:
  - Inventario
  - Ingresos
  - Salidas
  - Caja y bancos
  - Cuentas por cobrar y por pagar
- No habrá usuario contador.
- El administrador puede entrar a la contabilidad completa de ERPNext en modo avanzado si hace falta.

### Reportes

- **Cajero:** solo sus ventas.
- **Bodega:** inventario y traslados.
- **Administrador:** todos los reportes, rápidos y claros:
  - Ventas del día, mes y año
  - Ventas por sucursal
  - Ganancia aproximada = ventas − costo del producto vendido
  - Productos más vendidos / producto estrella
  - Productos con baja rotación
  - Stock bajo y agotado
  - Compras recientes
  - Caja y bancos
  - Contra entregas pendientes de cobro

## Fases de implementación

1. **Respaldo, documentación y reinicio limpio**
   - Guardar instrucciones en `.opencode/instrucciones`.
   - Respaldo de seguridad.
   - Limpiar sitio/volúmenes y reconstruir base.
2. **Estructura base**
   - Empresa Tornialum, Guatemala, GTQ, sin IVA.
   - Almacenes Tienda y Tienda norte.
   - UOMs y presentaciones.
   - Roles y 4 usuarios con contraseñas nuevas.
   - Datos base de catálogo de prueba.
3. **Capa TorniAlum**
   - Página/interfaz nueva con marca azul/blanco/negro y logo.
   - Menús simplificados por rol.
4. **Compra rápida y recepciones**
   - Compra rápida admin.
   - Recepción por bodega o directa admin.
   - Pago contado/crédito.
   - Actualización de costo y stock inmediato.
5. **Inventario, traslados y catálogo**
   - Pantalla de stock por sucursal.
   - Traslados inmediatos.
   - Ficha simple de producto y presentaciones.
6. **POS nuevo**
   - Interfaz nueva, presentaciones, cupones, pagos, parciales, anticipos, devoluciones, envíos, reservas, recibos y firma.
   - Inventario inmediato.
7. **Finanzas y reportes**
   - Pantalla simple de finanzas.
   - Dashboard y reportes por rol.
8. **Ocultar interfaz ERPNext estándar según rol y pruebas**
   - Dejar acceso avanzado solo al administrador.
   - Pruebas integrales y entrega de credenciales.

## Estado de avance (diciembre 2026)

Las fases 1 a 8 quedaron implementadas en la capa TorniAlum y validadas sobre el sitio limpio:

- Base reconstruida con empresa, GTQ, almacenes Tienda/Tienda norte, UOMs/presentaciones, roles y 4 usuarios operativos.
- Compra rápida, recepción bodega/directa, contado/crédito, cuentas por pagar y actualización de costo.
- Catálogo simple y traslados inmediatos entre sucursales.
- POS nuevo con caja, clientes, presentaciones/precios, cupones/descuentos, pagos múltiples/parciales, anticipos, cobro rápido de saldo, contra entrega, envío Forza/guía, devolución/cambio, reservas y recibos con firma.
- Finanzas simples y reportes por rol.
- Menú estándar oculto para cajero/bodega; el administrador conserva el botón **ERPNext avanzado**.
- El detalle técnico y de validación está en `historial_decisiones.md` y `arquitectura_tecnica.md`.

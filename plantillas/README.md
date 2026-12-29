# Plantilla de productos, precios e inventario inicial

Archivo para compartir con la empresa:

- `plantillas/Plantilla_Inventario_TorniAlum.xlsx`

Generado con `scripts/generar_plantilla_inventario.py` y validado con
`scripts/validar_plantilla_inventario.py`.

## Cómo está ordenado el inventario hoy en TorniAlum ERP

El catálogo de TorniAlum vive sobre los DocTypes estándar de ERPNext:

- **Producto**: `Item` (`item_code`, `item_name`, `item_group`, `stock_uom`,
  `description`, `standard_rate`, `disabled`, `uoms`, `item_defaults`,
  `reorder_levels`).
- **Categorías**: `Item Group` (hoy 4 grupos hoja bajo `Products`: `Herrajes`,
  `Cerraduras y Chapas`, `Tornillería`, `Aluminios y Metales`).
- **Presentaciones**: UOM `Unidad` (base) más `Media docena` (6), `Docena` (12),
  `Medio ciento` (50) y `Ciento` (100), configuradas en `Item.uoms`.
- **Precios**: `Item Price` por producto, lista (`Minorista` / `Mayorista`),
  presentación (`uom`) y moneda `GTQ`. Cada presentación tiene precio
  independiente. No se usa IVA: los precios son finales.
- **Costo actual**: `Item.standard_rate`, expresado por `Unidad` (unidad base).
- **Inventario**: stock por almacén (`Tienda - T`, `Tienda norte - T`) en `Bin`;
  stock inicial mediante `Stock Reconciliation` (purpose `Opening Stock`) con
  `valuation_rate` igual al costo; mínimos por almacén en `Item Reorder`.
- **Interfaz actual**: `save_product` en `patches/tornialum_api.py` guarda
  producto, presentaciones, precios y mínimos; el catálogo se muestra en la
  pestaña **Productos** de `/desk/tornialum`.

### Puntos que la plantilla ayuda a estandarizar

1. **Categorías**: el sistema acepta categorías libres y `save_product` usa
   `Herrajes` por defecto si no se envía grupo. La plantilla obliga a escoger de
   una lista controlada y permite proponer nuevas categorías en la hoja
   `Categorías` para revisión antes de cargar.
2. **Códigos**: no hay naming series; la plantilla exige código único, en
   mayúsculas, sin espacios y de máximo 20 caracteres.
3. **Unidad base**: la plantilla fija `Unidad`; no se permiten otras unidades
   base sin revisión.
4. **Presentaciones**: factores fijos (1, 6, 12, 50, 100). Solo se activan las
   que aplican y se exigen precios Minorista y Mayorista cuando aplican.
5. **Precios**: el sistema hace fallback a `precio base × factor` si falta un
   precio; la plantilla exige ambos precios para evitar precios incompletos.
6. **Inventario inicial y mínimos**: se capturan por sucursal en unidades base,
   con validación numérica y resumen automático de unidades, costo e ingreso
   potencial.

## Hojas del archivo

| Hoja | Uso |
|---|---|
| `Instrucciones` | Reglas, pasos y qué no incluir. |
| `Productos` | Registro principal: una fila por producto/SKU. |
| `Categorías` | 4 categorías actuales + espacio para proponer nuevas y registrar su revisión. |
| `Presentaciones` | Equivalencias estándar de presentaciones (solo consulta). |
| `Resumen` | Totales automáticos: productos, unidades, valor al costo, ingreso potencial y margen. |
| `Ejemplo` | Tres productos de muestra con la estructura correcta. |
| `Listas` | Valores internos de las listas desplegables. |

Las celdas amarillas son para que la empresa complete; las grises `[auto]` son
fórmulas y no se deben modificar. Las validaciones de Excel incluyen listas
desplegables, rangos numéricos, formato condicional y una columna
`Estado validación` (`OK` / `REVISAR`) con detalle de errores por fila.

## Mapeo hoja `Productos` → ERPNext / TorniAlum

| Columna(s) | Destino | Regla de carga prevista |
|---|---|---|
| `Código de producto` | `Item.name` / `item_code` | Normalizar a mayúsculas, sin espacios, único. Si existe, actualizar; si no, crear. |
| `Nombre del producto` | `Item.item_name` | Obligatorio. |
| `Categoría` | `Item.item_group` | Debe existir en `Categorías`; crear `Item Group` hoja bajo `Products` si se aprueba una nueva. |
| `Descripción corta` | `Item.description` | Si viene vacía, usar el nombre. |
| `Unidad base` | `Item.stock_uom` | Siempre `Unidad`. |
| `Costo actual unitario (Q)` | `Item.standard_rate` | Costo por unidad base, GTQ, sin IVA. También `valuation_rate` del stock inicial. |
| `Activo (Sí/No)` | `Item.disabled` | `Sí` → 0, `No` → 1. Vacío → activo. |
| `Stock inicial Tienda` / `Tienda norte` | `Stock Reconciliation` (`Opening Stock`) | Líneas por almacén en unidades base, `valuation_rate = costo`. No duplicar si ya existe stock inicial. |
| `Stock mínimo Tienda` / `Tienda norte` | `Item Reorder` | `warehouse_reorder_level = mínimo`; `warehouse_reorder_qty = max(mínimo × 2, 10 Tienda / 5 Norte)` como en `save_product`. |
| `Unidad - Precio Minorista/Mayorista` | `Item Price` | Listas `Minorista` / `Mayorista`, `uom = Unidad`, `currency = GTQ`, `selling = 1`. |
| Presentaciones `¿Aplica?` + precios | `Item.uoms` y `Item Price` | Si aplica: fila de conversión (`factor` estándar) y dos `Item Price` (Minorista/Mayorista) con `uom` de la presentación. Si no aplica: no crear precio ni conversión. |
| Columnas `[auto]` | No se importan | Solo referencia y control interno. |

Valores por defecto que aplica la capa TorniAlum a cada producto (no se piden
en la plantilla):

- `is_stock_item = 1`, `is_sales_item = 1`, `is_purchase_item = 1`,
  `has_variants = 0`.
- `item_defaults`: compañía `Tornialum`, almacén `Tienda - T`, lista
  `Minorista`, cuenta de inventario `1.7.2.9 - Inventario de Mercadería - T`,
  ingreso `Productos - T`, costo/expensa `Costo de Ventas - T`, centro de costo
  `Main - T`.

## Validar y extraer el archivo recibido

Instalar dependencia en un entorno temporal (solo en el host, no en el
contenedor):

```bash
python3 -m venv /tmp/venv_inventario
/tmp/venv_inventario/bin/pip install openpyxl
```

Validación en seco (no modifica el Excel ni el ERP):

```bash
/tmp/venv_inventario/bin/python scripts/validar_plantilla_inventario.py \
  plantillas/Plantilla_Inventario_TorniAlum.xlsx
```

Validación + JSON normalizado para la futura carga masiva:

```bash
/tmp/venv_inventario/bin/python scripts/validar_plantilla_inventario.py \
  /ruta/Al_Inventario_Empresa.xlsx \
  --json /tmp/inventario_normalizado.json
```

El script devuelve código de salida `0` si no hay errores y `1` si hay filas
por corregir. El JSON resultante tiene la forma:

```json
{
  "empresa": "Tornialum",
  "moneda": "GTQ",
  "categorias": {
    "Herrajes": {"origen": "Existente", "estado": "Aprobada"}
  },
  "productos": [
    {
      "code": "AG-001",
      "name": "Agarrador de acero inoxidable 20 cm",
      "group": "Herrajes",
      "description": "Agarrador de acero inoxidable de 20 cm para puertas y ventanas.",
      "stock_uom": "Unidad",
      "cost": 45.0,
      "enabled": true,
      "min_tienda": 10.0,
      "min_norte": 5.0,
      "stock_inicial": {
        "Tienda - T": 50.0,
        "Tienda norte - T": 25.0
      },
      "presentations": [
        {
          "uom": "Unidad",
          "factor": 1,
          "prices": {"Minorista": 85.0, "Mayorista": 72.0}
        }
      ]
    }
  ],
  "resumen": {},
  "advertencias": [],
  "errores": []
}
```

Esta estructura es compatible con `save_product` de `patches/tornialum_api.py`
(campos `code`, `name`, `group`, `description`, `stock_uom`, `cost`, `enabled`,
`min_tienda`, `min_norte`, `presentations`) y agrega `stock_inicial` por
almacén para el `Stock Reconciliation` de apertura.

## Carga masiva al sistema (siguiente paso)

Una vez revisado y aprobado el JSON normalizado, el importador está listo en
`patches/importar_inventario.py` (se copia a `/opt/tornialum/scripts/` en la
imagen Docker y queda montado en el entorno local).

Siempre probar primero en seco dentro del contenedor backend:

```bash
docker cp /tmp/inventario_normalizado.json tornialum-backend:/tmp/inventario.json
docker compose exec -T backend python /opt/tornialum/scripts/importar_inventario.py \
  /tmp/inventario.json --dry-run
```

Si el dry-run es correcto, ejecutar la carga real:

```bash
docker compose exec -T backend python /opt/tornialum/scripts/importar_inventario.py \
  /tmp/inventario.json
```

Opciones:

- `--omitir-stock`: crea/actualiza productos y precios, pero no toca inventario.
- `--forzar-stock`: crea una nueva apertura aunque ya exista una apertura
  marcada por esta carga masiva (por defecto no se duplica).
- En local los contenedores se llaman `frappe_docker-backend-1` y el comando
  dentro del contenedor es el mismo.

El importador:

1. Crea las UOM estándar y las categorías (`Item Group`) que no existan.
2. Crea o actualiza cada `Item` con la misma estructura que `save_product`.
3. Reemplaza los `Item Price` del producto por Minorista/Mayorista y sus
   presentaciones.
4. Carga el stock inicial por almacén con `Stock Reconciliation` (Opening Stock)
   valorizado al costo.
5. No elimina productos existentes que no estén en el JSON. Si la base aún tiene
   el catálogo demo y se quiere reemplazar, debe limpiarse aparte antes de la
   carga.

Antes de ejecutar en producción: respaldar base y `sites`, revisar categorías
pendientes y confirmar con el administrador que los códigos existentes que se
van a actualizar son los correctos.

## Regenerar la plantilla

Requiere `openpyxl` y `pillow`:

```bash
/tmp/venv_inventario/bin/pip install openpyxl pillow
/tmp/venv_inventario/bin/python scripts/generar_plantilla_inventario.py
```

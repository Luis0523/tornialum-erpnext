"""Carga masiva de productos, precios e inventario inicial TorniAlum.

Se ejecuta dentro del contenedor backend con la imagen TorniAlum:

    python /opt/tornialum/scripts/importar_inventario.py /tmp/inventario.json --dry-run
    python /opt/tornialum/scripts/importar_inventario.py /tmp/inventario.json

El JSON de entrada se obtiene con:
    python scripts/validar_plantilla_inventario.py archivo.xlsx --json inventario.json

Reglas:
- Crea/actualiza Item (código, nombre, categoría, descripción, costo, activo,
  presentaciones/UOM, mínimos por almacén).
- Reemplaza los Item Price del producto por las listas Minorista/Mayorista y
  presentaciones indicadas (misma lógica que save_product de la capa TorniAlum).
- Carga stock inicial por almacén mediante Stock Reconciliation (Opening Stock)
  valorizado al costo, salvo que se indique --omitir-stock.
- Por defecto es idempotente para stock inicial: si ya existe un documento de
  apertura creado por esta carga masiva para el almacén, no lo duplica.
- No elimina productos existentes que no vengan en el JSON.
"""
import argparse
import json
import os
import sys
import traceback

import frappe
from frappe.utils import flt, nowdate, nowtime

SITE = "frontend"
SITES_PATH = "/home/frappe/frappe-bench/sites"

COMPANY = "Tornialum"
CURRENCY = "GTQ"
WAREHOUSES = ["Tienda - T", "Tienda norte - T"]
PRICE_LISTS = ["Minorista", "Mayorista"]
UOM_FACTORS = {
    "Unidad": 1,
    "Media docena": 6,
    "Docena": 12,
    "Medio ciento": 50,
    "Ciento": 100,
}
STOCK_TAG = "CARGA_MASIVA_INVENTARIO_TORNIALUM"
ITEM_DEFAULTS = {
    "company": COMPANY,
    "default_warehouse": "Tienda - T",
    "default_price_list": "Minorista",
    "default_inventory_account": "1.7.2.9 - Inventario de Mercadería - T",
    "income_account": "Productos - T",
    "expense_account": "Costo de Ventas - T",
    "default_cogs_account": "Costo de Ventas - T",
    "buying_cost_center": "Main - T",
    "selling_cost_center": "Main - T",
}


def log(msg):
    print(">> " + str(msg))


def _new_doc(doctype):
    doc = frappe.new_doc(doctype)
    doc.flags.ignore_permissions = True
    return doc


def _get_doc(doctype, name):
    doc = frappe.get_doc(doctype, name)
    doc.flags.ignore_permissions = True
    return doc


def ensure_uom(name, dry_run=False):
    if frappe.db.exists("UOM", name):
        return
    if dry_run:
        log(f"UOM se crearía: {name} (simulado)")
        return
    doc = _new_doc("UOM")
    doc.uom_name = name
    doc.must_be_whole_number = 0
    doc.insert()
    log(f"UOM creada: {name}")


def ensure_item_group(name, dry_run=False):
    name = (name or "").strip()
    if not name:
        raise ValueError("Hay un producto sin categoría.")
    if frappe.db.exists("Item Group", name):
        if frappe.db.get_value("Item Group", name, "is_group"):
            raise ValueError(f"El Item Group {name!r} es un grupo padre, no una categoría hoja.")
        return name
    parent = "Products"
    if not frappe.db.exists("Item Group", parent):
        if not frappe.db.exists("Item Group", "All Item Groups"):
            raise ValueError("No existe el Item Group raíz 'All Item Groups'.")
        if dry_run:
            log(f"Item Group padre se crearía: {parent} (simulado)")
        else:
            root = _new_doc("Item Group")
            root.item_group_name = parent
            root.parent_item_group = "All Item Groups"
            root.is_group = 1
            root.insert()
            log(f"Item Group padre creado: {parent}")
    elif not frappe.db.get_value("Item Group", parent, "is_group"):
        if dry_run:
            log(f"Item Group se marcaría como padre: {parent} (simulado)")
        else:
            doc = _get_doc("Item Group", parent)
            doc.is_group = 1
            doc.save()
            log(f"Item Group marcado como padre: {parent}")
    if dry_run:
        log(f"Categoría se crearía: {name} (simulado)")
        return name
    doc = _new_doc("Item Group")
    doc.item_group_name = name
    doc.parent_item_group = parent
    doc.is_group = 0
    doc.insert()
    log(f"Categoría creada: {name}")
    return name


def ensure_price_list(name, dry_run=False):
    if frappe.db.exists("Price List", name):
        return
    if dry_run:
        log(f"Lista de precios se crearía: {name} (simulado)")
        return
    doc = _new_doc("Price List")
    doc.price_list_name = name
    doc.currency = CURRENCY
    doc.selling = 1
    doc.buying = 0
    doc.enabled = 1
    doc.insert()
    log(f"Lista de precios creada: {name}")


def resolve_opening_account():
    for account_name in ("Ajuste de Inventario Inicial", "Merma o Ajuste de Inventario"):
        name = frappe.db.get_value(
            "Account", {"company": COMPANY, "account_name": account_name}, "name"
        )
        if name:
            return name
    default_expense = frappe.db.get_value("Company", COMPANY, "default_expense_account")
    if default_expense:
        return default_expense
    raise ValueError("No se encontró cuenta de ajuste de inventario ni gasto por defecto de la empresa.")


def resolve_cost_center():
    if frappe.db.exists("Cost Center", "Main - T"):
        return "Main - T"
    names = frappe.get_all(
        "Cost Center",
        filters={"company": COMPANY, "is_group": 0},
        pluck="name",
        order_by="name",
        limit_page_length=1,
    )
    if not names:
        raise ValueError("No se encontró Cost Center para la empresa Tornialum.")
    return names[0]


def load_payload(path):
    with open(path, encoding="utf-8") as f:
        payload = json.load(f)
    buttons = payload.get("productos")
    if not isinstance(buttons, list) or not buttons:
        raise ValueError("El JSON no contiene una lista 'productos' con al menos un producto.")
    if payload.get("empresa") and payload["empresa"] != COMPANY:
        raise ValueError(f"El JSON es para la empresa {payload['empresa']!r}, no para {COMPANY!r}.")
    if payload.get("errores"):
        raise ValueError("El JSON contiene errores de validación; corrija el Excel y vuelva a extraerlo.")
    return payload


def build_item_doc(product, dry_run):
    code = (product.get("code") or "").strip().upper()
    name = (product.get("name") or "").strip()
    if not code or not name:
        raise ValueError("Producto sin código o nombre en el JSON.")
    group = (product.get("group") or "").strip()
    if not group:
        raise ValueError(f"Producto {code}: falta categoría/grupo.")

    is_new = not frappe.db.exists("Item", code)
    item = _new_doc("Item") if is_new else _get_doc("Item", code)
    item.item_code = code
    item.item_name = name
    item.item_group = group
    item.stock_uom = product.get("stock_uom") or "Unidad"
    if item.stock_uom != "Unidad":
        raise ValueError(f"Producto {code}: stock_uom debe ser 'Unidad'.")
    item.is_stock_item = 1
    item.is_sales_item = 1
    item.is_purchase_item = 1
    item.has_variants = 0
    item.standard_rate = flt(product.get("cost") or 0)
    item.description = (product.get("description") or name).strip()
    item.disabled = 0 if product.get("enabled", True) else 1

    presentations = product.get("presentations") or []
    if not presentations:
        raise ValueError(f"Producto {code}: no tiene presentaciones/precios.")
    uom_rows = []
    seen_uoms = set()
    for p in presentations:
        uom = (p.get("uom") or "Unidad").strip()
        if uom in seen_uoms:
            raise ValueError(f"Producto {code}: presentación duplicada {uom!r}.")
        seen_uoms.add(uom)
        if uom not in UOM_FACTORS:
            raise ValueError(f"Producto {code}: presentación no estándar {uom!r}.")
        factor = flt(p.get("factor") or UOM_FACTORS[uom])
        if abs(factor - UOM_FACTORS[uom]) > 1e-6:
            raise ValueError(
                f"Producto {code}: factor {factor} no coincide con el estándar "
                f"{UOM_FACTORS[uom]} para {uom!r}."
            )
        if uom != item.stock_uom:
            uom_rows.append({"uom": uom, "conversion_factor": factor})
    if "Unidad" not in seen_uoms:
        raise ValueError(f"Producto {code}: falta la presentación base Unidad.")
    item.set("uoms", uom_rows)

    item.set("item_defaults", [dict(ITEM_DEFAULTS)])
    min_t = flt(product.get("min_tienda") or 0)
    min_n = flt(product.get("min_norte") or 0)
    item.set(
        "reorder_levels",
        [
            {
                "warehouse": "Tienda - T",
                "warehouse_reorder_level": min_t,
                "warehouse_reorder_qty": max(min_t * 2, 10),
                "material_request_type": "Purchase",
            },
            {
                "warehouse": "Tienda norte - T",
                "warehouse_reorder_level": min_n,
                "warehouse_reorder_qty": max(min_n * 2, 5),
                "material_request_type": "Purchase",
            },
        ],
    )

    if not dry_run:
        item.save()
    return item, presentations, is_new


def save_item_prices(code, presentations, dry_run):
    prices_count = 0
    if not dry_run:
        frappe.db.delete("Item Price", {"item_code": code})
    for p in presentations:
        uom = p["uom"]
        prices = p.get("prices") or {}
        for pl in PRICE_LISTS:
            rate = flt(prices.get(pl) or 0)
            if rate <= 0:
                raise ValueError(f"Producto {code}: precio {pl} inválido para {uom!r}.")
            prices_count += 1
            if dry_run:
                continue
            doc = _new_doc("Item Price")
            doc.item_code = code
            doc.price_list = pl
            doc.price_list_rate = rate
            doc.currency = CURRENCY
            doc.uom = uom
            doc.selling = 1
            doc.valid_from = nowdate()
            doc.insert()
    return prices_count


def create_opening_stock(products, dry_run, force_stock):
    created = []
    skipped = []
    account = resolve_opening_account()
    cost_center = resolve_cost_center()

    for warehouse in WAREHOUSES:
        lines = []
        for p in products:
            qty = flt((p.get("stock_inicial") or {}).get(warehouse) or 0)
            if qty <= 0:
                continue
            lines.append(
                {
                    "item_code": p["code"],
                    "warehouse": warehouse,
                    "qty": qty,
                    "valuation_rate": flt(p.get("cost") or 0),
                    "stock_uom": "Unidad",
                }
            )
        if not lines:
            skipped.append(f"{warehouse}: sin cantidades iniciales")
            continue

        tagged_exists = frappe.db.sql(
            """
            SELECT sr.name
            FROM `tabStock Reconciliation` sr
            JOIN `tabStock Reconciliation Item` sri ON sri.parent = sr.name
            WHERE sr.company = %s AND sr.purpose = 'Opening Stock'
              AND sr.docstatus = 1 AND sri.warehouse = %s
              AND sr.remarks LIKE %s
            LIMIT 1
            """,
            (COMPANY, warehouse, f"%{STOCK_TAG}%"),
        )
        if tagged_exists and not force_stock:
            skipped.append(f"{warehouse}: ya existe apertura de carga masiva ({tagged_exists[0][0]})")
            continue

        any_opening = frappe.db.sql(
            """
            SELECT sr.name
            FROM `tabStock Reconciliation` sr
            JOIN `tabStock Reconciliation Item` sri ON sri.parent = sr.name
            WHERE sr.company = %s AND sr.purpose = 'Opening Stock'
              AND sr.docstatus = 1 AND sri.warehouse = %s
            LIMIT 1
            """,
            (COMPANY, warehouse),
        )
        if any_opening and not dry_run:
            log(
                f"Advertencia: ya existe stock inicial previo en {warehouse} ({any_opening[0][0]}); "
                "la nueva apertura fijará las cantidades indicadas en la plantilla."
            )

        if dry_run:
            created.append({"warehouse": warehouse, "items": len(lines), "name": "(simulado)"})
            continue

        sr = _new_doc("Stock Reconciliation")
        sr.company = COMPANY
        sr.purpose = "Opening Stock"
        sr.posting_date = nowdate()
        sr.posting_time = nowtime()
        sr.set_posting_time = 1
        sr.expense_account = account
        sr.cost_center = cost_center
        sr.remarks = f"Carga masiva de inventario inicial - {STOCK_TAG}"
        for line in lines:
            sr.append("items", line)
        sr.insert()
        sr.submit()
        created.append({"warehouse": warehouse, "items": len(lines), "name": sr.name})
        log(f"Stock inicial cargado en {warehouse}: {sr.name} ({len(lines)} productos)")

    return created, skipped


def main():
    parser = argparse.ArgumentParser(description="Carga masiva de inventario TorniAlum desde JSON validado.")
    parser.add_argument("json", help="Ruta del JSON generado por validar_plantilla_inventario.py")
    parser.add_argument("--dry-run", action="store_true", help="Simula sin escribir en la base.")
    parser.add_argument("--omitir-stock", action="store_true", help="No crear Stock Reconciliation de apertura.")
    parser.add_argument(
        "--forzar-stock",
        action="store_true",
        help="Crear apertura aunque ya exista una apertura marcada por esta carga masiva.",
    )
    args = parser.parse_args()

    os.chdir(SITES_PATH)
    frappe.init(site=SITE, sites_path=SITES_PATH)
    frappe.connect()
    try:
        frappe.set_user("Administrator")
        frappe.flags.ignore_permissions = True
        payload = load_payload(args.json)
        products = payload["productos"]

        # Maestros base (idempotentes)
        if not frappe.db.exists("Company", COMPANY):
            raise ValueError(f"No existe la empresa {COMPANY!r}. Ejecute primero el bootstrap del sitio.")
        for uom in UOM_FACTORS:
            ensure_uom(uom, args.dry_run)
        for pl in PRICE_LISTS:
            ensure_price_list(pl, args.dry_run)
        for cat in sorted({(p.get("group") or "").strip() for p in products}):
            ensure_item_group(cat, args.dry_run)

        created_items = 0
        updated_items = 0
        total_prices = 0
        for product in products:
            code = (product.get("code") or "").strip().upper()
            product["code"] = code
            _item, presentations, is_new = build_item_doc(product, args.dry_run)
            total_prices += save_item_prices(code, presentations, args.dry_run)
            if is_new:
                created_items += 1
            else:
                updated_items += 1

        stock_created = []
        stock_skipped = []
        if not args.omitir_stock:
            stock_created, stock_skipped = create_opening_stock(
                products, args.dry_run, args.forzar_stock
            )
        else:
            stock_skipped.append("Stock inicial omitido por --omitir-stock")

        if not args.dry_run:
            frappe.db.commit()
            frappe.clear_cache()
            log("Carga masiva completada y confirmada en base de datos.")
        else:
            frappe.db.rollback()
            log("DRY-RUN completado: no se escribió nada en la base de datos.")

        print("\nRESUMEN")
        print(f"Productos en JSON: {len(products)}")
        print(f"Items nuevos: {created_items}")
        print(f"Items actualizados: {updated_items}")
        print(f"Item Prices procesados: {total_prices}")
        print("Stock inicial:")
        for row in stock_created:
            print(f"  - {row['warehouse']}: {row['items']} productos -> {row['name']}")
        for msg in stock_skipped:
            print(f"  - Omitido: {msg}")
        print("IMPORTACION_TORNIALUM_OK" if not args.dry_run else "DRY_RUN_TORNIALUM_OK")
    except Exception:
        frappe.db.rollback()
        traceback.print_exc()
        sys.exit(1)
    finally:
        frappe.destroy()


if __name__ == "__main__":
    main()

"""Agrega dirección de envío y actualiza formatos de impresión (recibo, reserva y cotización)."""

import json
from pathlib import Path

import frappe

PF_DIR = Path("/home/frappe/frappe-bench/apps/erpnext/erpnext/selling/page/tornialum/print_formats")
SITE_CONFIG = Path("/home/frappe/frappe-bench/sites/frontend/site_config.json")


def ensure_custom_field(dt, fieldname, label, fieldtype, insert_after):
    if frappe.db.exists("Custom Field", {"dt": dt, "fieldname": fieldname}):
        return
    doc = frappe.get_doc({
        "doctype": "Custom Field",
        "dt": dt,
        "fieldname": fieldname,
        "label": label,
        "fieldtype": fieldtype,
        "insert_after": insert_after,
    })
    doc.insert()
    print("custom field created: %s.%s" % (dt, fieldname))


def upsert_print_format(name, dt, module, filename):
    path = PF_DIR / filename
    if not path.exists():
        frappe.throw("Plantilla de impresión no encontrada: %s" % path)
    html = path.read_text(encoding="utf-8")
    if frappe.db.exists("Print Format", name):
        pf = frappe.get_doc("Print Format", name)
    else:
        pf = frappe.new_doc("Print Format")
        pf.name = name
    pf.doc_type = dt
    pf.module = module
    pf.standard = "No"
    pf.print_format_type = "Jinja"
    pf.custom_format = 1
    pf.disabled = 0
    pf.html = html
    pf.save()
    print("print format updated: %s" % name)


ensure_custom_field(
    "Sales Invoice",
    "tl_shipping_address",
    "Dirección de envío",
    "Small Text",
    "tl_tracking_no",
)

upsert_print_format("Recibo TorniAlum", "Sales Invoice", "Accounts", "recibo.html")
upsert_print_format("Constancia Reserva TorniAlum", "Sales Order", "Selling", "reserva.html")
upsert_print_format("Cotización TorniAlum", "Quotation", "Selling", "cotizacion.html")

# wkhtmltopdf corre dentro del backend y necesita una URL interna alcanzable para el logo
if SITE_CONFIG.exists():
    cfg = json.loads(SITE_CONFIG.read_text(encoding="utf-8"))
    if not cfg.get("host_name"):
        cfg["host_name"] = "http://frontend:8080"
        SITE_CONFIG.write_text(json.dumps(cfg, indent=1), encoding="utf-8")
        print("host_name configured: http://frontend:8080")

"""Agrega campos de idempotencia a Sales Invoice y Purchase Order.

Se usan para evitar ventas u órdenes de compra duplicadas cuando el usuario
repite el envío (doble clic, reintento de red, etc.).
"""

import frappe


def ensure_custom_field(dt, fieldname, label, insert_after):
    if frappe.db.exists("Custom Field", {"dt": dt, "fieldname": fieldname}):
        return
    doc = frappe.get_doc({
        "doctype": "Custom Field",
        "dt": dt,
        "fieldname": fieldname,
        "label": label,
        "fieldtype": "Data",
        "insert_after": insert_after,
    })
    doc.insert()
    print("custom field created: %s.%s" % (dt, fieldname))


ensure_custom_field("Sales Invoice", "tl_request_id", "Solicitud idempotente", "tl_coupon_code")
ensure_custom_field("Purchase Order", "tl_request_id", "Solicitud idempotente", "tl_receive_mode")

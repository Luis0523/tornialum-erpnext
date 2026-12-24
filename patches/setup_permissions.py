import frappe
from frappe.permissions import setup_custom_perms

frappe.set_user("Administrator")
frappe.flags.ignore_permissions = True
frappe.conf.developer_mode = 1

ROLE_PERMS = {
    "TorniAlum Cajero": {
        "Account": ["read"], "Cost Center": ["read"], "Company": ["read"],
        "Warehouse": ["read"], "Currency": ["read"], "Item": ["read"],
        "Item Price": ["read"], "Price List": ["read"], "UOM": ["read"],
        "Mode of Payment": ["read"], "POS Profile": ["read"],
        "Customer": ["read", "create", "write"],
        "Sales Invoice": ["read", "create", "write", "submit"],
        "Sales Order": ["read", "create", "write", "submit", "cancel"],
        "Payment Entry": ["read", "create", "write", "submit"],
        "POS Opening Entry": ["read", "create", "write", "submit"],
        "POS Closing Entry": ["read", "create", "write", "submit"],
        "Stock Entry": ["read"],
        "Stock Reservation Entry": ["read", "create", "write", "submit", "cancel"],
    },
    "TorniAlum Bodega": {
        "Account": ["read"], "Cost Center": ["read"], "Company": ["read"],
        "Warehouse": ["read"], "Currency": ["read"], "Item": ["read"],
        "Item Price": ["read"], "Price List": ["read"], "UOM": ["read"],
        "Mode of Payment": ["read"], "POS Profile": ["read"],
        "Purchase Order": ["read"],
        "Purchase Receipt": ["read", "write", "submit"],
        "Purchase Invoice": ["read"],
        "Stock Entry": ["read", "create", "write", "submit"],
        "Bin": ["read"],
        "Stock Reservation Entry": ["read"],
    },
}

ALL_PTYPES = ["read", "write", "create", "delete", "submit", "cancel", "amend",
              "report", "export", "import", "share", "print", "email", "select"]

for role, doctypes in ROLE_PERMS.items():
    for dt, ptypes in doctypes.items():
        # Copia los permisos estándar existentes a Custom DocPerm antes de modificarlos
        setup_custom_perms(dt)
        existing = frappe.db.get_value(
            "Custom DocPerm",
            {"parent": dt, "role": role, "permlevel": 0, "if_owner": 0},
            "name",
        )
        if existing:
            doc = frappe.get_doc("Custom DocPerm", existing)
        else:
            doc = frappe.new_doc("Custom DocPerm")
            doc.parent = dt
            doc.parenttype = "DocType"
            doc.parentfield = "permissions"
            doc.role = role
            doc.permlevel = 0
            doc.if_owner = 0
        doc.flags.ignore_permissions = True
        for pt in ALL_PTYPES:
            doc.set(pt, 1 if pt in ptypes else 0)
        doc.save()
        print("perm", role, dt, ptypes)

print("PERMS_DONE")

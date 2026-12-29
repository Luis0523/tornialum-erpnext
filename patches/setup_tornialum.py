"""
Setup base limpio de TorniAlum sobre ERPNext.
Ejecutar dentro del contenedor backend con el env de frappe.
Sin IVA, catalogo de prueba, almacenes, UOMs, roles, usuarios, POS profiles, custom fields.
"""
import frappe
from frappe.utils import today, add_days

COMPANY = "Tornialum"
ABBR = "T"
CUR = "GTQ"
frappe.set_user("Administrator")
frappe.flags.ignore_permissions = True


def log(msg):
    print(">> " + str(msg))


# ---------------- Accounts ----------------
def ensure_account(account_name, parent, account_type=None, account_number=None):
    existing = frappe.db.get_value("Account", {"account_name": account_name, "company": COMPANY})
    if existing:
        return existing
    data = {
        "doctype": "Account",
        "account_name": account_name,
        "parent_account": parent,
        "company": COMPANY,
        "is_group": 0,
        "account_currency": CUR,
    }
    if account_type:
        data["account_type"] = account_type
    if account_number and not frappe.db.exists("Account", {"account_number": account_number, "company": COMPANY}):
        data["account_number"] = account_number
    doc = frappe.get_doc(data).insert()
    log("account created: %s -> %s" % (account_name, doc.name))
    return doc.name


def find_account_group(query):
    val = frappe.db.get_value("Account", {"company": COMPANY, "is_group": 1, "name": ["like", query]}, "name")
    return val


# Create needed accounts
inventory_acc = ensure_account("Inventario de Mercadería", "1.7.2 - Mercadería (Mercancías) - T", "Stock", "1.7.2.9")
cash_acc = ensure_account("Caja General", "1.9.1 - Caja - T", "Cash", "1.9.1.1")
bank_acc = ensure_account("Cuenta Corriente", "1.9.2.1 - Bancos Nacionales - T", "Bank", "1.9.2.1.1.1")
card_acc = ensure_account("Tarjetas por Cobrar", "1.9.2 - Equivalentes de Efectivo (Bancos) - T", "Bank", "1.9.2.9")
receivable_acc = ensure_account("Clientes", "1.8 - Cobrables - T", "Receivable", "1.8.9")
payable_acc = ensure_account("Proveedores Nacionales", "2 - Pasivos - T", "Payable", "2.9")
adv_received_acc = ensure_account("Anticipos de Clientes", "2 - Pasivos - T", None, "2.1.9")
# prepaid parent
prepaid_parent = frappe.db.get_value("Account", {"company": COMPANY, "is_group": 1, "name": ["like", "1.6.1%"]}, "name")
adv_paid_acc = ensure_account("Anticipos a Proveedores", prepaid_parent or "1.6 - Activos Devengables y Otros Activos - T", None, "1.6.1.9")
discount_acc = ensure_account("Descuentos sobre Ventas", "6 - Gastos - T", None, "6.9")
courier_receivable_acc = ensure_account(
    "Cuentas por Cobrar a Operadores de Envío",
    "1.8.3 - Otras Cuentas por Cobrar - T",
    "Receivable",
    "1.8.3.9",
)
opening_diff_acc = ensure_account(
    "Ajuste de Inventario Inicial",
    "1.7.9.1 - Merma o Ajuste de Inventario - T",
    "Stock Adjustment",
    "1.7.9.1.9",
)

# Delete tax templates (no IVA)
for dt in ("Sales Taxes and Charges Template", "Purchase Taxes and Charges Template"):
    for nm in frappe.get_all(dt, pluck="name"):
        try:
            frappe.delete_doc(dt, nm, force=1, ignore_permissions=True)
            log("deleted tax template: %s %s" % (dt, nm))
        except Exception as e:
            log("could not delete tax template %s: %s" % (nm, e))

# ---------------- Warehouses ----------------
def ensure_warehouse(wh_name, parent):
    full = wh_name + " - " + ABBR
    if frappe.db.exists("Warehouse", full):
        return full
    doc = frappe.get_doc({
        "doctype": "Warehouse",
        "warehouse_name": wh_name,
        "parent_warehouse": parent,
        "company": COMPANY,
    })
    doc.insert()
    log("warehouse created: " + doc.name)
    return doc.name


all_wh = "All Warehouses - T"
# create group Sucursales
if not frappe.db.exists("Warehouse", "Sucursales - T"):
    doc = frappe.get_doc({
        "doctype": "Warehouse",
        "warehouse_name": "Sucursales",
        "parent_warehouse": all_wh,
        "company": COMPANY,
        "is_group": 1,
    })
    doc.insert()
    log("warehouse group created: Sucursales - T")
else:
    w = frappe.get_doc("Warehouse", "Sucursales - T")
    if not w.is_group:
        w.is_group = 1
        w.save()

tienda = ensure_warehouse("Tienda", "Sucursales - T")
tienda_norte = ensure_warehouse("Tienda norte", "Sucursales - T")

# Company defaults
company = frappe.get_doc("Company", COMPANY)
defaults = {
    "default_cash_account": cash_acc,
    "default_bank_account": bank_acc,
    "default_receivable_account": receivable_acc,
    "default_payable_account": payable_acc,
    "default_expense_account": "Gastos Diversos - T",
    "default_income_account": "Productos - T",
    "default_discount_account": discount_acc,
    "default_advance_received_account": adv_received_acc,
    "default_advance_paid_account": adv_paid_acc,
    "default_inventory_account": inventory_acc,
    "default_provisional_account": "Inventario Recibido pero No Cobrado - T",
    "default_in_transit_warehouse": "Goods In Transit - T",
    "default_warehouse_for_sales_return": "Tienda - T",
    "default_fg_warehouse": "Finished Goods - T",
    "default_wip_warehouse": "Work In Progress - T",
}
for k, v in defaults.items():
    if company.meta.has_field(k):
        company.set(k, v)
company.save()
log("company defaults updated")


# ---------------- Item groups ----------------
def ensure_item_group(name, parent="Products", is_group=0):
    if frappe.db.exists("Item Group", name):
        return name
    doc = frappe.get_doc({
        "doctype": "Item Group",
        "item_group_name": name,
        "parent_item_group": parent,
        "is_group": is_group,
    }).insert()
    log("item group created: " + name)
    return name


if frappe.db.exists("Item Group", "Products"):
    p = frappe.get_doc("Item Group", "Products")
    if not p.is_group:
        p.is_group = 1
        p.save()
for g in ["Herrajes", "Cerraduras y Chapas", "Tornillería", "Aluminios y Metales"]:
    ensure_item_group(g, "Products")

# ---------------- UOMs ----------------
def ensure_uom(name):
    if frappe.db.exists("UOM", name):
        return
    frappe.get_doc({"doctype": "UOM", "uom_name": name, "must_be_whole_number": 0}).insert()
    log("UOM created: " + name)


for u in ["Unidad", "Media docena", "Docena", "Medio ciento", "Ciento"]:
    ensure_uom(u)

# ---------------- Price lists / customer groups / territories ----------------
def ensure_price_list(name, selling=1, buying=0):
    if frappe.db.exists("Price List", name):
        return
    frappe.get_doc({
        "doctype": "Price List",
        "price_list_name": name,
        "currency": CUR,
        "selling": selling,
        "buying": buying,
        "enabled": 1,
    }).insert()
    log("price list created: " + name)


ensure_price_list("Minorista", 1, 0)
ensure_price_list("Mayorista", 1, 0)


def ensure_customer_group(name):
    if frappe.db.exists("Customer Group", name):
        return
    frappe.get_doc({
        "doctype": "Customer Group",
        "customer_group_name": name,
        "parent_customer_group": "All Customer Groups",
        "is_group": 0,
    }).insert()
    log("customer group created: " + name)


ensure_customer_group("Minorista")
ensure_customer_group("Mayorista")

if not frappe.db.exists("Territory", "Guatemala"):
    frappe.get_doc({"doctype": "Territory", "territory_name": "Guatemala", "parent_territory": "All Territories"}).insert()
    log("territory created: Guatemala")

# ---------------- Payment modes ----------------
def ensure_mop(name, mop_type, account):
    if frappe.db.exists("Mode of Payment", name):
        doc = frappe.get_doc("Mode of Payment", name)
    else:
        doc = frappe.new_doc("Mode of Payment")
        doc.mode_of_payment = name
    doc.type = mop_type
    doc.enabled = 1
    doc.set("accounts", [{"company": COMPANY, "default_account": account}])
    doc.save()
    log("payment mode ready: " + name)


ensure_mop("Efectivo", "Cash", cash_acc)
ensure_mop("Tarjeta", "Bank", card_acc)
ensure_mop("Transferencia", "Bank", bank_acc)
ensure_mop("Depósito", "Bank", bank_acc)
ensure_mop("Cheque", "Bank", bank_acc)
ensure_mop("Contra entrega", "General", courier_receivable_acc)

# Disable legacy English payment modes
for legacy in ["Cash", "Credit Card", "Wire Transfer", "Bank Draft"]:
    if frappe.db.exists("Mode of Payment", legacy):
        d = frappe.get_doc("Mode of Payment", legacy)
        d.enabled = 0
        try:
            d.save()
        except Exception:
            pass

# ---------------- Roles ----------------
def ensure_role(name, desk_access=1):
    if frappe.db.exists("Role", name):
        return
    frappe.get_doc({
        "doctype": "Role",
        "role_name": name,
        "desk_access": desk_access,
        "disabled": 0,
    }).insert()
    log("role created: " + name)


for r in ["TorniAlum Admin", "TorniAlum Bodega", "TorniAlum Cajero"]:
    ensure_role(r)

# ---------------- Customers / Suppliers naming ----------------
def ensure_property_setter(dt, fieldname, prop, value, ptype="Text"):
    existing = frappe.db.get_value("Property Setter", {"doc_type": dt, "field_name": fieldname, "property": prop})
    if existing:
        doc = frappe.get_doc("Property Setter", existing)
        doc.value = value
        doc.save()
    else:
        frappe.get_doc({
            "doctype": "Property Setter",
            "doctype_or_field": "DocField",
            "doc_type": dt,
            "field_name": fieldname,
            "property": prop,
            "value": value,
            "property_type": ptype,
        }).insert()


selling = frappe.get_doc("Selling Settings")
selling.cust_master_name = "Naming Series"
selling.customer_group = "Minorista"
selling.territory = "Guatemala"
selling.save()
ensure_property_setter("Customer", "naming_series", "options", "CUST-.####\nMIN-.####\nMAY-.####")
ensure_property_setter("Customer", "naming_series", "default", "MIN-.####")

buying = frappe.get_doc("Buying Settings")
buying.supp_master_name = "Naming Series"
buying.save()
ensure_property_setter("Supplier", "naming_series", "options", "SUP-.####")
ensure_property_setter("Supplier", "naming_series", "default", "SUP-.####")

# ---------------- Users ----------------
def ensure_user(email, first_name, last_name, password, roles):
    if frappe.db.exists("User", email):
        user = frappe.get_doc("User", email)
    else:
        user = frappe.new_doc("User")
        user.email = email
    user.first_name = first_name
    user.last_name = last_name
    user.user_type = "System User"
    user.enabled = 1
    user.send_welcome_email = 0
    user.language = "es"
    user.time_zone = "America/Guatemala"
    existing = {r.role for r in user.roles}
    for role in roles:
        if role not in existing:
            user.append("roles", {"role": role})
    user.new_password = password
    user.save()
    log("user ready: " + email)
    return user


ensure_user("admin@tornialum.local", "Administrador", "Tornialum", "AdminTorni2026!", ["System Manager", "Desk User", "All", "TorniAlum Admin"])
ensure_user("bodega@tornialum.local", "Bodega", "Tornialum", "BodegaTorni2026!", ["Desk User", "All", "TorniAlum Bodega"])
ensure_user("pos@tornialum.local", "Cajero", "Tienda", "PosTorni2026!", ["Desk User", "All", "TorniAlum Cajero"])
ensure_user("posnorte@local.com", "Cajero", "Norte", "NorteTorni2026!", ["Desk User", "All", "TorniAlum Cajero"])

# ---------------- Customers / Suppliers demo ----------------
def ensure_customer(name, group, price_list, series):
    existing = frappe.db.get_value("Customer", {"customer_name": name})
    if existing:
        return existing
    doc = frappe.new_doc("Customer")
    doc.naming_series = series
    doc.customer_name = name
    doc.customer_type = "Individual" if group == "Minorista" else "Company"
    doc.customer_group = group
    doc.territory = "Guatemala"
    doc.default_price_list = price_list
    doc.insert()
    log("customer ready: %s -> %s" % (name, doc.name))
    return doc.name


ensure_customer("Cliente de Mostrador", "Minorista", "Minorista", "MIN-.####")
ensure_customer("Cliente Minorista Demo", "Minorista", "Minorista", "MIN-.####")
ensure_customer("Cliente Mayorista Demo", "Mayorista", "Mayorista", "MAY-.####")


def ensure_supplier_group(name):
    if frappe.db.exists("Supplier Group", name):
        return
    frappe.get_doc({
        "doctype": "Supplier Group",
        "supplier_group_name": name,
        "parent_supplier_group": "All Supplier Groups",
        "is_group": 0,
    }).insert()


for sg in ["Herrajes", "Tornillería", "Aluminios y Metales"]:
    ensure_supplier_group(sg)


def ensure_supplier(name, group):
    if frappe.db.exists("Supplier", {"supplier_name": name}):
        return frappe.db.get_value("Supplier", {"supplier_name": name}, "name")
    doc = frappe.new_doc("Supplier")
    doc.naming_series = "SUP-.####"
    doc.supplier_name = name
    doc.supplier_group = group
    doc.supplier_type = "Company"
    doc.country = "Guatemala"
    doc.default_currency = CUR
    doc.default_price_list = "Standard Buying"
    doc.insert()
    log("supplier ready: %s -> %s" % (name, doc.name))
    return doc.name


ensure_supplier("Proveedor Herrajes Demo", "Herrajes")
ensure_supplier("Proveedor Tornillería Demo", "Tornillería")
ensure_supplier("Proveedor Aluminios Demo", "Aluminios y Metales")

# ---------------- Custom fields ----------------
def ensure_custom_field(dt, fieldname, label, fieldtype, insert_after=None, options=None):
    if frappe.db.exists("Custom Field", {"dt": dt, "fieldname": fieldname}):
        return
    data = {
        "doctype": "Custom Field",
        "dt": dt,
        "fieldname": fieldname,
        "label": label,
        "fieldtype": fieldtype,
    }
    if insert_after:
        data["insert_after"] = insert_after
    if options:
        data["options"] = options
    frappe.get_doc(data).insert()
    log("custom field created: %s.%s" % (dt, fieldname))


# Sales Invoice delivery fields
ensure_custom_field("Sales Invoice", "tl_delivery_type", "Tipo de entrega", "Select", "remarks", "Mostrador\nEnvío")
ensure_custom_field("Sales Invoice", "tl_courier", "Courier", "Data", "tl_delivery_type")
ensure_custom_field("Sales Invoice", "tl_tracking_no", "Número de guía", "Data", "tl_courier")
ensure_custom_field("Sales Invoice", "tl_shipping_address", "Dirección de envío", "Small Text", "tl_tracking_no")
ensure_custom_field("Sales Invoice", "tl_is_cod", "Contra entrega", "Check", "tl_shipping_address")
ensure_custom_field("Sales Invoice", "tl_coupon_code", "Cupón", "Data", "tl_is_cod")
ensure_custom_field("Sales Invoice", "tl_request_id", "Solicitud idempotente", "Data", "tl_coupon_code")
# Purchase Order
ensure_custom_field("Purchase Order", "tl_payment_type", "Tipo de pago", "Select", "remarks", "Contado\nCrédito")
ensure_custom_field("Purchase Order", "tl_payment_mode", "Método de pago", "Data", "tl_payment_type")
ensure_custom_field("Purchase Order", "tl_payment_reference", "Referencia de pago", "Data", "tl_payment_mode")
ensure_custom_field("Purchase Order", "tl_receive_mode", "Modo de recepción", "Select", "tl_payment_reference", "Bodega\nInmediato")
ensure_custom_field("Purchase Order", "tl_request_id", "Solicitud idempotente", "Data", "tl_receive_mode")
# Sales Order reservations
ensure_custom_field("Sales Order", "tl_is_reservation", "Es reserva", "Check", "remarks")
ensure_custom_field("Sales Order", "tl_reservation_deadline", "Fecha límite reserva", "Date", "tl_is_reservation")
ensure_custom_field("Sales Order", "tl_reservation_advance", "Anticipo reserva", "Currency", "tl_reservation_deadline")
ensure_custom_field("Sales Order", "tl_reservation_notes", "Notas reserva", "Small Text", "tl_reservation_advance")
ensure_custom_field("Sales Order", "tl_reservation_status", "Estado reserva", "Select", "tl_reservation_notes", "Activa\nPendiente con anticipo\nVencida\nRetirada\nCancelada\nCancelada - anticipo devuelto\nCancelada - anticipo retenido\nCancelada - anticipo disponible")
ensure_custom_field("Sales Order", "tl_pos_profile", "POS Perfil reserva", "Data", "tl_reservation_notes")

# ---------------- Sample Products ----------------
UOM_FACTORS = {
    "Unidad": 1,
    "Media docena": 6,
    "Docena": 12,
    "Medio ciento": 50,
    "Ciento": 100,
}

PRODUCTS = [
    # code, name, group, cost, presentations, prices {uom: (Minorista, Mayorista)}
    ("AG-001", "Agarrador de acero inoxidable 20 cm", "Herrajes", 45,
     ["Unidad", "Media docena", "Docena", "Medio ciento", "Ciento"],
     {"Unidad": (85, 72), "Media docena": (480, 410), "Docena": (930, 800), "Medio ciento": (3800, 3300), "Ciento": (7400, 6400)}),
    ("AG-002", "Agarrador de aluminio 15 cm", "Herrajes", 30,
     ["Unidad", "Media docena", "Docena"],
     {"Unidad": (60, 51), "Media docena": (340, 290), "Docena": (660, 570)}),
    ("CH-001", "Chapa de seguridad de sobreponer", "Cerraduras y Chapas", 110,
     ["Unidad", "Docena", "Ciento"],
     {"Unidad": (190, 162), "Docena": (2100, 1800), "Ciento": (17000, 14500)}),
    ("CH-002", "Chapa de pomo de latón", "Cerraduras y Chapas", 75,
     ["Unidad", "Medio ciento", "Ciento"],
     {"Unidad": (135, 115), "Medio ciento": (6200, 5300), "Ciento": (12000, 10300)}),
    ("AL-001", "Perfil de aluminio cuadrado 1\" x 6 m", "Aluminios y Metales", 95,
     ["Unidad", "Media docena", "Docena", "Medio ciento", "Ciento"],
     {"Unidad": (150, 130), "Media docena": (850, 740), "Docena": (1650, 1450), "Medio ciento": (6700, 5900), "Ciento": (13000, 11500)}),
    ("TO-001", "Tornillo autoperforante 1\" (caja 100)", "Tornillería", 18,
     ["Unidad", "Docena", "Ciento"],
     {"Unidad": (32, 27), "Docena": (360, 305), "Ciento": (2800, 2400)}),
]

item_codes = [p[0] for p in PRODUCTS]

for code, name, group, cost, presentations, prices in PRODUCTS:
    item = frappe.get_doc("Item", code) if frappe.db.exists("Item", code) else frappe.new_doc("Item")
    item.item_code = code
    item.item_name = name
    item.item_group = group
    item.stock_uom = "Unidad"
    item.is_stock_item = 1
    item.is_sales_item = 1
    item.is_purchase_item = 1
    item.has_variants = 0
    item.standard_rate = cost
    item.description = name
    item.set("uoms", [{"uom": u, "conversion_factor": UOM_FACTORS[u]} for u in presentations if u != "Unidad"])
    item.set("item_defaults", [{
        "company": COMPANY,
        "default_warehouse": tienda,
        "default_price_list": "Minorista",
        "default_inventory_account": inventory_acc,
        "income_account": "Productos - T",
        "expense_account": "Costo de Ventas - T",
        "default_cogs_account": "Costo de Ventas - T",
        "buying_cost_center": "Main - T",
        "selling_cost_center": "Main - T",
    }])
    item.set("reorder_levels", [
        {"warehouse": tienda, "warehouse_reorder_level": 10, "warehouse_reorder_qty": 20, "material_request_type": "Purchase"},
        {"warehouse": tienda_norte, "warehouse_reorder_level": 5, "warehouse_reorder_qty": 10, "material_request_type": "Purchase"},
    ])
    item.save()
    frappe.db.delete("Item Price", {"item_code": code})
    log("item ready: " + code)
    for u in presentations:
        for pl, idx in [("Minorista", 0), ("Mayorista", 1)]:
            frappe.get_doc({
                "doctype": "Item Price",
                "item_code": code,
                "price_list": pl,
                "price_list_rate": prices[u][idx],
                "currency": CUR,
                "uom": u,
                "selling": 1,
                "valid_from": today(),
            }).insert()

# ---------------- Opening stock ----------------
def ensure_opening_stock(warehouse, qty):
    already = frappe.db.sql(
        """SELECT sr.name FROM `tabStock Reconciliation` sr
           JOIN `tabStock Reconciliation Item` sri ON sri.parent = sr.name
           WHERE sr.company = %s AND sr.purpose = 'Opening Stock' AND sr.docstatus = 1
             AND sri.warehouse = %s LIMIT 1""",
        (COMPANY, warehouse),
    )
    if already:
        log("opening stock already exists for " + warehouse)
        return
    sr = frappe.new_doc("Stock Reconciliation")
    sr.company = COMPANY
    sr.purpose = "Opening Stock"
    sr.posting_date = today()
    sr.posting_time = "12:00:00"
    sr.set_posting_time = 1
    sr.expense_account = opening_diff_acc
    sr.cost_center = "Main - T"
    for code, name, group, cost, presentations, prices in PRODUCTS:
        sr.append("items", {
            "item_code": code,
            "warehouse": warehouse,
            "qty": qty,
            "valuation_rate": cost,
            "stock_uom": "Unidad",
        })
    sr.insert()
    sr.submit()
    log("opening stock submitted: %s -> %s" % (warehouse, sr.name))


ensure_opening_stock(tienda, 50)
ensure_opening_stock(tienda_norte, 25)

# ---------------- Stock reservation support ----------------
stock_settings = frappe.get_doc("Stock Settings")
stock_settings.enable_stock_reservation = 1
stock_settings.allow_partial_reservation = 1
stock_settings.save()
log("Stock reservation enabled")

# ---------------- POS Settings / Profiles ----------------
pos_settings = frappe.get_doc("POS Settings")
pos_settings.invoice_type = "Sales Invoice"
pos_settings.save()
log("POS Settings invoice_type = Sales Invoice")

# payment modes list
mop_names = ["Efectivo", "Tarjeta", "Transferencia", "Depósito", "Cheque", "Contra entrega"]


def ensure_pos_profile(name, warehouse, users):
    if frappe.db.exists("POS Profile", name):
        p = frappe.get_doc("POS Profile", name)
    else:
        p = frappe.new_doc("POS Profile")
        p.name = name
    p.company = COMPANY
    p.warehouse = warehouse
    p.currency = CUR
    p.selling_price_list = "Minorista"
    p.taxes_and_charges = None
    p.income_account = "Productos - T"
    p.expense_account = "Gastos Diversos - T"
    p.write_off_account = discount_acc
    p.write_off_cost_center = "Main - T"
    p.account_for_change_amount = cash_acc
    p.cost_center = "Main - T"
    p.update_stock = 1
    p.validate_stock_on_save = 1
    p.allow_partial_payment = 1
    p.print_receipt_on_order_complete = 0
    p.disabled = 0
    p.set("payments", [
        {"mode_of_payment": m, "default": 1 if m == "Efectivo" else 0, "allow_in_returns": 1}
        for m in mop_names
    ])
    p.set("applicable_for_users", [{"user": u, "default": 1 if u in users and i == 0 else 0} for i, u in enumerate(users)])
    p.set("item_groups", [{"item_group": g} for g in ["Herrajes", "Cerraduras y Chapas", "Tornillería", "Aluminios y Metales"]])
    p.set("customer_groups", [{"customer_group": c} for c in ["Minorista", "Mayorista"]])
    p.save()
    log("POS profile ready: " + name)


ensure_pos_profile("POS Tienda", tienda, ["pos@tornialum.local", "admin@tornialum.local"])
ensure_pos_profile("POS Norte", tienda_norte, ["posnorte@local.com", "admin@tornialum.local"])

print("BASE_SETUP_DONE")

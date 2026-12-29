import frappe
from frappe.utils import today, add_days, add_years

frappe.set_user("Administrator")
frappe.flags.ignore_permissions = True
COMPANY = "Tornialum"


def log(m): print(">> " + str(m))


# ---------------- Page ----------------
PAGE_NAME = "tornialum"
if not frappe.db.exists("Page", PAGE_NAME):
    page = frappe.new_doc("Page")
    page.name = PAGE_NAME
    page.page_name = PAGE_NAME
    page.title = "TorniAlum"
    page.module = "Selling"
    page.standard = "No"
    page.set("roles", [
        {"role": "System Manager"},
        {"role": "TorniAlum Admin"},
        {"role": "TorniAlum Bodega"},
        {"role": "TorniAlum Cajero"},
    ])
    frappe.conf.developer_mode = 1
    page.flags.do_not_update_json = True
    page.insert()
    log("Page created: " + PAGE_NAME)
else:
    page = frappe.get_doc("Page", PAGE_NAME)
    existing = {r.role for r in page.roles}
    for role in ["System Manager", "TorniAlum Admin", "TorniAlum Bodega", "TorniAlum Cajero"]:
        if role not in existing:
            page.append("roles", {"role": role})
    page.standard = "No"
    frappe.conf.developer_mode = 1
    page.flags.do_not_update_json = True
    page.save()
    log("Page updated: " + PAGE_NAME)


# ---------------- Workspace Sidebar / Desktop Icon ----------------
if not frappe.db.exists("Workspace Sidebar", "TorniAlum"):
    sb = frappe.new_doc("Workspace Sidebar")
    sb.title = "TorniAlum"
    sb.header_icon = "shopping-cart"
    sb.app = "erpnext"
    sb.standard = 0
    sb.set("items", [
        {"label": "TorniAlum", "type": "Link", "link_type": "Page", "link_to": PAGE_NAME, "icon": "shopping-cart", "idx": 1},
    ])
    sb.insert()
    log("Workspace Sidebar created: TorniAlum")
else:
    log("Workspace Sidebar exists")

if not frappe.db.exists("Desktop Icon", "TorniAlum"):
    di = frappe.new_doc("Desktop Icon")
    di.label = "TorniAlum"
    di.icon_type = "Link"
    di.link_type = "Workspace Sidebar"
    di.link_to = "TorniAlum"
    di.icon = "shopping-cart"
    di.logo_url = "/assets/erpnext/images/LogoTornialum.jpg"
    di.app = "erpnext"
    di.standard = 1
    di.hidden = 0
    di.parent_icon = None
    di.idx = 0
    di.bg_color = "blue"
    di.restrict_removal = 1
    di.set("roles", [
        {"role": "System Manager"},
        {"role": "TorniAlum Admin"},
        {"role": "TorniAlum Bodega"},
        {"role": "TorniAlum Cajero"},
    ])
    di.insert()
    log("Desktop Icon created: TorniAlum")
else:
    log("Desktop Icon exists")

# ---------------- Print formats ----------------
from pathlib import Path

PF_DIR = Path("/home/frappe/frappe-bench/apps/erpnext/erpnext/selling/page/tornialum/print_formats")


def load_print_format_template(filename):
    path = PF_DIR / filename
    if not path.exists():
        frappe.throw("Plantilla de impresión no encontrada: %s" % path)
    return path.read_text(encoding="utf-8")


recibo_html = load_print_format_template("recibo.html")
reserva_html = load_print_format_template("reserva.html")
cotizacion_html = load_print_format_template("cotizacion.html")

for name, dt, html, module in [
    ("Recibo TorniAlum", "Sales Invoice", recibo_html, "Accounts"),
    ("Constancia Reserva TorniAlum", "Sales Order", reserva_html, "Selling"),
    ("Cotización TorniAlum", "Quotation", cotizacion_html, "Selling"),
]:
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
    log("Print format ready: " + name)

# ---------------- Coupons / Pricing Rules ----------------
def ensure_coupon(code, pct):
    title = "Cupon %s" % pct
    rule_name = frappe.db.get_value("Pricing Rule", {"title": title})
    if rule_name:
        rule = frappe.get_doc("Pricing Rule", rule_name)
    else:
        rule = frappe.new_doc("Pricing Rule")
    rule.title = title
    rule.selling = 1
    rule.buying = 0
    rule.company = COMPANY
    rule.apply_on = "Transaction"
    rule.coupon_code_based = 1
    rule.rate_or_discount = "Discount Percentage"
    rule.discount_percentage = pct
    rule.apply_discount_on = "Grand Total"
    rule.valid_from = today()
    rule.valid_upto = add_years(today(), 1)
    rule.priority = "1"
    rule.save()
    if frappe.db.exists("Coupon Code", code):
        c = frappe.get_doc("Coupon Code", code)
    else:
        c = frappe.new_doc("Coupon Code")
        c.coupon_name = code
    c.coupon_name = code
    c.coupon_type = "Promotional"
    c.coupon_code = code
    c.pricing_rule = rule.name
    c.valid_from = today()
    c.valid_upto = add_years(today(), 1)
    c.maximum_use = 9999
    c.save()
    log("Coupon ready: %s (%s%%)" % (code, pct))


ensure_coupon("CUPON10", 10)
ensure_coupon("CUPON15", 15)

# POS profile print format
for pname in ["POS Tienda", "POS Norte"]:
    if frappe.db.exists("POS Profile", pname):
        p = frappe.get_doc("POS Profile", pname)
        p.print_format = "Recibo TorniAlum"
        p.taxes_and_charges = None
        p.save()

# ---------------- Sync JS/CSS to Page ----------------
from pathlib import Path
base = Path("/home/frappe/frappe-bench/apps/erpnext/erpnext/selling/page/tornialum")
if (base / "tornialum.js").exists():
    pg = frappe.get_doc("Page", PAGE_NAME)
    pg.script = (base / "tornialum.js").read_text()
    pg.style = (base / "tornialum.css").read_text()
    pg.flags.ignore_permissions = True
    pg.flags.do_not_update_json = True
    pg.save()
    print("Page script/style synced")

print("UI_SETUP_DONE")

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
recibo_html = r'''
<style>
  @page { size: A4; margin: 12mm; }
  body { font-family: Arial, Helvetica, sans-serif; color: #111; font-size: 12px; }
  .head { display:flex; justify-content:space-between; align-items:flex-start; border-bottom:3px solid #0348aa; padding-bottom:10px; gap:20px; }
  .logo { height: 65px; max-width: 270px; object-fit: contain; }
  .company h2 { margin:4px 0 2px 0; color:#0348aa; font-size:19px; }
  .company div { color:#555; line-height:1.4; }
  .docbox { text-align:right; }
  .docbox h3 { margin:0 0 5px 0; color:#0348aa; font-size:16px; }
  .meta { display:flex; justify-content:space-between; gap:20px; margin:12px 0; }
  .meta div { line-height:1.5; }
  table.items { width:100%; border-collapse:collapse; margin-top:8px; }
  table.items th { background:#0348aa; color:#fff; padding:6px; text-align:left; font-size:11px; }
  table.items td { padding:6px; border-bottom:1px solid #d9e2ef; vertical-align:top; }
  .right { text-align:right; }
  .totals { width:44%; margin-left:auto; margin-top:10px; border-collapse:collapse; }
  .totals td { padding:4px 6px; }
  .totals tr.grand td { border-top:2px solid #0348aa; font-weight:bold; font-size:14px; color:#0348aa; }
  .payments { width:65%; margin-top:10px; border-collapse:collapse; }
  .payments td { padding:4px 6px; border-bottom:1px solid #eee; }
  .signature { margin-top:50px; width:260px; text-align:center; }
  .signature .line { border-top:1px solid #222; margin-top:42px; padding-top:5px; }
  .footer { margin-top:18px; border-top:1px solid #ccc; padding-top:6px; text-align:center; color:#666; font-size:10px; }
</style>

{% set seller = frappe.db.get_value("User", doc.owner, "full_name") or doc.owner %}
<div class="head">
  <div class="company">
    <img class="logo" src="/assets/erpnext/images/LogoTornialum.jpg">
    <h2>{{ doc.company }}</h2>
    <div>{{ doc.company_address_display or "" }}</div>
  </div>
  <div class="docbox">
    <h3>RECIBO DE VENTA</h3>
    <div><strong>No.:</strong> {{ doc.name }}</div>
    <div><strong>Fecha:</strong> {{ doc.get_formatted("posting_date") }} {{ doc.get_formatted("posting_time") }}</div>
    <div><strong>Sucursal:</strong> {{ (doc.set_warehouse or "").replace(" - T", "") }}</div>
  </div>
</div>

<div class="meta">
  <div>
    <strong>Cliente:</strong> {{ doc.customer_name }}<br>
    <strong>Código:</strong> {{ doc.customer }}
  </div>
  <div>
    <strong>Vendedor:</strong> {{ seller }}<br>
    <strong>Tipo:</strong> {{ doc.tl_delivery_type or "Mostrador" }}
    {% if doc.tl_delivery_type == "Envío" %}<br><strong>Courier:</strong> {{ doc.tl_courier or "Forza" }} · Guía: {{ doc.tl_tracking_no or "" }}{% endif %}
    {% if doc.tl_is_cod %}<br><strong>Pago:</strong> Contra entrega{% endif %}
  </div>
</div>

<table class="items">
  <thead><tr><th style="width:12%">Código</th><th>Descripción</th><th class="right" style="width:12%">Cant.</th><th class="right" style="width:15%">Precio</th><th class="right" style="width:17%">Importe</th></tr></thead>
  <tbody>
    {% for item in doc.items %}
    <tr>
      <td>{{ item.item_code }}</td>
      <td>{{ item.item_name }}</td>
      <td class="right">{{ item.get_formatted("qty") }} {{ item.uom or item.stock_uom }}</td>
      <td class="right">{{ item.get_formatted("rate", doc) }}</td>
      <td class="right">{{ item.get_formatted("amount", doc) }}</td>
    </tr>
    {% endfor %}
  </tbody>
</table>

<table class="totals">
  {% if doc.discount_amount %}
  <tr><td>Descuento</td><td class="right">- {{ doc.get_formatted("discount_amount") }}</td></tr>
  {% endif %}
  <tr class="grand"><td>Total</td><td class="right">{{ doc.get_formatted("grand_total") }}</td></tr>
  <tr><td>Pagado</td><td class="right">{{ doc.get_formatted("paid_amount") }}</td></tr>
  {% if doc.outstanding_amount %}
  <tr class="grand"><td>Saldo pendiente</td><td class="right">{{ doc.get_formatted("outstanding_amount") }}</td></tr>
  {% endif %}
</table>

<table class="payments">
  <tr><th style="text-align:left;background:#0348aa;color:#fff;">Forma de pago</th><th style="text-align:right;background:#0348aa;color:#fff;">Monto</th><th style="text-align:left;background:#0348aa;color:#fff;">Referencia</th></tr>
  {% for p in doc.payments %}
  <tr><td>{{ p.mode_of_payment }}</td><td class="right">{{ p.get_formatted("amount", doc) }}</td><td>{{ p.reference_no or "" }}</td></tr>
  {% endfor %}
</table>

<div style="margin-top:10px;font-style:italic;color:#444;">Son: {{ doc.in_words }}</div>
<div style="margin-top:8px;color:#666;font-size:11px;">Precios finales.</div>

<div class="signature"><div class="line">Firma del vendedor</div><div>{{ seller }}</div></div>
<div class="footer">Gracias por su compra · {{ doc.company }} · TorniAlum</div>
'''

reserva_html = r'''
<style>
  @page { size: A4; margin: 12mm; }
  body { font-family: Arial, Helvetica, sans-serif; color: #111; font-size: 12px; }
  .head { display:flex; justify-content:space-between; align-items:flex-start; border-bottom:3px solid #0348aa; padding-bottom:10px; gap:20px; }
  .logo { height: 60px; max-width: 260px; object-fit: contain; }
  .company h2 { margin:4px 0 2px 0; color:#0348aa; font-size:19px; }
  .docbox { text-align:right; }
  .docbox h3 { margin:0 0 5px 0; color:#0348aa; font-size:16px; }
  .meta { display:flex; justify-content:space-between; gap:20px; margin:12px 0; }
  .meta div { line-height:1.6; }
  table.items { width:100%; border-collapse:collapse; margin-top:10px; }
  table.items th { background:#0348aa; color:#fff; padding:6px; text-align:left; font-size:11px; }
  table.items td { padding:6px; border-bottom:1px solid #d9e2ef; }
  .right { text-align:right; }
  .totals { width:45%; margin-left:auto; margin-top:10px; border-collapse:collapse; }
  .totals td { padding:4px 6px; }
  .signature { margin-top:50px; width:260px; text-align:center; }
  .signature .line { border-top:1px solid #222; margin-top:42px; padding-top:5px; }
  .footer { margin-top:18px; border-top:1px solid #ccc; padding-top:6px; text-align:center; color:#666; font-size:10px; }
  .cond { margin-top:12px; padding:8px 10px; background:#f2f7ff; border-left:4px solid #0348aa; }
</style>
{% set seller = frappe.db.get_value("User", doc.owner, "full_name") or doc.owner %}
<div class="head">
  <div class="company">
    <img class="logo" src="/assets/erpnext/images/LogoTornialum.jpg">
    <h2>{{ doc.company }}</h2>
  </div>
  <div class="docbox">
    <h3>CONSTANCIA DE RESERVA</h3>
    <div><strong>Reserva No.:</strong> {{ doc.name }}</div>
    <div><strong>Fecha:</strong> {{ doc.get_formatted("transaction_date") }}</div>
    <div><strong>Estado:</strong> {{ doc.tl_reservation_status or "Activa" }}</div>
  </div>
</div>
<div class="meta">
  <div><strong>Cliente:</strong> {{ doc.customer_name }}<br><strong>Código:</strong> {{ doc.customer }}</div>
  <div><strong>Retiro esperado:</strong> {{ doc.get_formatted("delivery_date") }}<br><strong>Fecha límite:</strong> {{ doc.get_formatted("tl_reservation_deadline") }}</div>
</div>
<table class="items">
  <thead><tr><th style="width:12%">Código</th><th>Descripción</th><th class="right" style="width:12%">Cant.</th><th class="right" style="width:15%">Precio</th><th class="right" style="width:17%">Importe</th></tr></thead>
  <tbody>
    {% for item in doc.items %}
    <tr><td>{{ item.item_code }}</td><td>{{ item.item_name }}</td><td class="right">{{ item.get_formatted("qty") }} {{ item.uom }}</td><td class="right">{{ item.get_formatted("rate", doc) }}</td><td class="right">{{ item.get_formatted("amount", doc) }}</td></tr>
    {% endfor %}
  </tbody>
</table>
<table class="totals">
  <tr class="grand"><td>Total</td><td class="right">{{ doc.get_formatted("grand_total") }}</td></tr>
  <tr><td>Anticipo</td><td class="right">{{ doc.get_formatted("advance_paid") }}</td></tr>
  <tr><td>Saldo</td><td class="right">{{ doc.get_formatted("rounded_total") if false else (doc.grand_total - (doc.advance_paid or 0)) }}</td></tr>
</table>
{% if doc.tl_reservation_notes %}<div class="cond"><strong>Observaciones:</strong> {{ doc.tl_reservation_notes }}</div>{% endif %}
<div class="cond">El producto queda reservado. El saldo debe cancelarse al retirar. La reserva sin anticipo vence en la fecha límite y libera el stock.</div>
<div class="signature"><div class="line">Firma / Recibido</div><div>{{ seller }}</div></div>
<div class="footer">{{ doc.company }} · TorniAlum · Documento de reserva</div>
'''

for name, dt, html, module in [
    ("Recibo TorniAlum", "Sales Invoice", recibo_html, "Accounts"),
    ("Constancia Reserva TorniAlum", "Sales Order", reserva_html, "Selling"),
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

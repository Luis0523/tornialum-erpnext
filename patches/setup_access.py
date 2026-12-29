import json
import frappe

frappe.set_user('Administrator')
frappe.flags.ignore_permissions = True
frappe.conf.developer_mode = 1

admin_roles = ["System Manager", "TorniAlum Admin"]
all_roles = ["System Manager", "TorniAlum Admin", "TorniAlum Bodega", "TorniAlum Cajero"]

# Desktop icons: admin ve todos los de ERPNext; bodega/cajero solo ven TorniAlum
for di in frappe.get_all("Desktop Icon", fields=["name"]):
    doc = frappe.get_doc("Desktop Icon", di.name)
    desired = all_roles if di.name == "TorniAlum" else admin_roles
    doc.set("roles", [{"role": r} for r in desired])
    doc.flags.ignore_permissions = True
    doc.save()
print("desktop icons restricted")

# app_include_js redirect to TorniAlum
cfg_path = '/home/frappe/frappe-bench/sites/frontend/site_config.json'
cfg = json.load(open(cfg_path))
cfg['app_include_js'] = ['/assets/erpnext/js/tornialum_redirect.js']
# URL interna del frontend para que wkhtmltopdf pueda cargar logo/recursos al generar PDFs
if not cfg.get('host_name'):
    cfg['host_name'] = 'http://frontend:8080'
json.dump(cfg, open(cfg_path, 'w'), indent=1)
print("app_include_js set")

# Keep Sidebar TorniAlum simple
if frappe.db.exists("Workspace Sidebar", "TorniAlum"):
    sb = frappe.get_doc("Workspace Sidebar", "TorniAlum")
    sb.set("items", [{"label": "TorniAlum", "type": "Link", "link_type": "Page", "link_to": "tornialum", "icon": "shopping-cart", "idx": 1}])
    sb.flags.ignore_permissions = True
    sb.save()
    print("sidebar simplified")


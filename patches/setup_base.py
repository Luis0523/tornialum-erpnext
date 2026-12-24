"""Crea la empresa/base limpia TorniAlum en un sitio Frappe recién creado."""
import frappe
from frappe.desk.page.setup_wizard.setup_wizard import setup_complete
from frappe.utils import nowdate

frappe.set_user("Administrator")
year = nowdate()[:4]
args = {
    "company_name": "Tornialum",
    "company_abbr": "T",
    "company_tagline": "Tornillos, Herrajes y Consumibles",
    "currency": "GTQ",
    "country": "Guatemala",
    "chart_of_accounts": "Guatemala - Cuentas",
    "domain": "Retail",
    "fy_start_date": year + "-01-01",
    "fy_end_date": year + "-12-31",
    "language": "Spanish",
    "timezone": "America/Guatemala",
    "email": "admin@tornialum.local",
    "full_name": "Administrador Tornialum",
    "password": "CambiarEstaClaveInicial-2026!",
    "enable_telemetry": 0,
    "setup_demo": 0,
}
res = setup_complete(args)
print("setup_complete result:", res)

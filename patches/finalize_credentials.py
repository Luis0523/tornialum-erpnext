"""Genera contraseñas nuevas para las cuentas de TorniAlum y las entrega en JSON."""
import json
import os
import secrets
import string

import frappe

frappe.set_user("Administrator")
frappe.flags.ignore_permissions = True

ALPHABET = string.ascii_letters + string.digits
SYMBOLS = "!@#%+-_"

def gen_password(length=18):
    chars = [secrets.choice(string.ascii_uppercase), secrets.choice(string.ascii_lowercase),
             secrets.choice(string.digits), secrets.choice(SYMBOLS)]
    chars += [secrets.choice(ALPHABET) for _ in range(length - len(chars))]
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)

USERS = [
    ("admin@tornialum.local", "Administrador Tornialum"),
    ("bodega@tornialum.local", "Bodega Tornialum"),
    ("pos@tornialum.local", "Cajero Tienda"),
    ("posnorte@local.com", "Cajero Norte"),
]

out = {}
for email, full_name in USERS:
    pwd = gen_password()
    user = frappe.get_doc("User", email)
    user.first_name = full_name.split(" ")[0]
    user.last_name = " ".join(full_name.split(" ")[1:])
    user.enabled = 1
    user.user_type = "System User"
    user.send_welcome_email = 0
    user.language = "es"
    user.time_zone = "America/Guatemala"
    user.new_password = pwd
    user.flags.ignore_permissions = True
    user.save()
    out[email] = pwd

# Cuenta técnica integrada de Frappe: contraseña aleatoria no operativa
admin_pwd = gen_password()
frappe.db.set_value("User", "Administrator", "enabled", 1)
admin_user = frappe.get_doc("User", "Administrator")
admin_user.new_password = admin_pwd
admin_user.flags.ignore_permissions = True
admin_user.save()
out["_technical_Administrator"] = admin_pwd

# Guardar copia en la carpeta privada del sitio (volumen sites) con permisos restringidos
try:
    private_dir = "/home/frappe/frappe-bench/sites/frontend/private"
    os.makedirs(private_dir, exist_ok=True)
    cred_path = os.path.join(private_dir, "tornialum_credentials.txt")
    with open(cred_path, "w") as f:
        f.write("Credenciales TorniAlum - generadas automáticamente\n\n")
        for k, v in out.items():
            label = "Cuenta técnica Frappe (no operativa)" if k.startswith("_") else k
            f.write(f"{label}: {v}\n")
    os.chmod(cred_path, 0o600)
    print("Credenciales guardadas en:", cred_path)
except Exception as e:
    print("Aviso: no se pudo escribir archivo de credenciales:", e)

print("TORNIALUM_CREDENTIALS_JSON=" + json.dumps(out))

"""Bootstrap único de una instalación limpia de TorniAlum en el servidor.

Se ejecuta dentro del contenedor backend con la imagen TorniAlum:
    python /opt/tornialum/scripts/bootstrap_server.py

No volver a ejecutar sobre una instalación ya inicializada.
"""
import os
import traceback

import frappe

SITE = "frontend"
SITES_PATH = "/home/frappe/frappe-bench/sites"
SCRIPTS = "/opt/tornialum/scripts"
MARKER = "/home/frappe/frappe-bench/sites/frontend/private/.tornialum_bootstrap_done"


def run(name):
    path = os.path.join(SCRIPTS, name)
    print(f"\n>>> Ejecutando {name}")
    code = compile(open(path).read(), path, "exec")
    exec(code, globals())


def main():
    os.chdir(SITES_PATH)
    frappe.init(site=SITE, sites_path=SITES_PATH)
    frappe.connect()
    try:
        if os.path.exists(MARKER):
            print("TorniAlum ya fue inicializado en este servidor. Bootstrap omitido.")
            return
        frappe.set_user("Administrator")
        frappe.flags.ignore_permissions = True

        # Si la empresa ya existe (por ejemplo tras un fallo anterior), no recrear el setup base.
        if not frappe.db.exists("Company", "Tornialum"):
            run("setup_base.py")
        else:
            print("Empresa Tornialum ya existe; se omite setup_base.py")

        run("setup_tornialum.py")
        run("setup_permissions.py")
        run("setup_ui.py")
        run("setup_access.py")
        run("finalize_credentials.py")

        frappe.db.commit()
        frappe.clear_cache()
        os.makedirs(os.path.dirname(MARKER), exist_ok=True)
        with open(MARKER, "w") as f:
            f.write("TorniAlum bootstrap completed\n")
        os.chmod(MARKER, 0o600)
        print("\nBOOTSTRAP_TORNIALUM_OK")
    except Exception:
        frappe.db.rollback()
        traceback.print_exc()
        raise
    finally:
        frappe.destroy()


if __name__ == "__main__":
    main()

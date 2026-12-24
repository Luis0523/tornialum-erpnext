"""Ejecuta migraciones versionadas de TorniAlum dentro del contenedor backend.

Uso:
    python /opt/tornialum/scripts/migrate_server.py

Cada archivo .py en /opt/tornialum/migrations se ejecuta una sola vez y queda
registrado en la tabla `tornialum_migrations`.
"""
import glob
import os

import frappe

SITE = "frontend"
SITES_PATH = "/home/frappe/frappe-bench/sites"
MIGRATIONS_DIR = "/opt/tornialum/migrations"


def main():
    os.chdir(SITES_PATH)
    frappe.init(site=SITE, sites_path=SITES_PATH)
    frappe.connect()
    try:
        frappe.set_user("Administrator")
        frappe.flags.ignore_permissions = True

        frappe.db.sql(
            """
            CREATE TABLE IF NOT EXISTS `tornialum_migrations` (
                `name` varchar(255) NOT NULL,
                `applied_at` datetime NOT NULL,
                PRIMARY KEY (`name`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """
        )

        applied = {
            row[0]
            for row in frappe.db.sql("SELECT name FROM `tornialum_migrations`")
        }

        files = sorted(glob.glob(os.path.join(MIGRATIONS_DIR, "*.py")))
        pending = [f for f in files if os.path.basename(f) not in applied]

        if not pending:
            print("Sin migraciones pendientes.")
            return

        for path in pending:
            name = os.path.basename(path)
            print(f">>> Aplicando migración {name}")
            code = compile(open(path).read(), path, "exec")
            exec(code, globals())
            frappe.db.sql(
                "INSERT INTO `tornialum_migrations` (name, applied_at) VALUES (%s, NOW())",
                (name,),
            )
            frappe.db.commit()
            print(f">>> Migración aplicada: {name}")

        frappe.clear_cache()
        print("MIGRACIONES_TORNIALUM_OK")
    except Exception:
        frappe.db.rollback()
        raise
    finally:
        frappe.destroy()


if __name__ == "__main__":
    main()

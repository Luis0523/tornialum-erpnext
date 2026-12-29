FROM frappe/erpnext:v16.34.1

LABEL org.opencontainers.image.title="TorniAlum ERP" \
      org.opencontainers.image.description="Capa TorniAlum sobre ERPNext" \
      org.opencontainers.image.source="https://github.com/Luis0523/tornialum-erpnext"

# Capa TorniAlum (código, página, estilos, logo y redirección)
COPY --chown=frappe:frappe patches/tornialum_api.py /home/frappe/frappe-bench/apps/frappe/frappe/tornialum_api.py
COPY --chown=frappe:frappe patches/tornialum_page/ /home/frappe/frappe-bench/apps/erpnext/erpnext/selling/page/tornialum/
COPY --chown=frappe:frappe patches/tornialum_redirect.js /home/frappe/frappe-bench/apps/erpnext/erpnext/public/js/tornialum_redirect.js
COPY --chown=frappe:frappe logotipo/LogoTornialum.jpg /home/frappe/frappe-bench/apps/erpnext/erpnext/public/images/LogoTornialum.jpg

# Parches previos del POS nativo (acceso avanzado del administrador)
COPY --chown=frappe:frappe patches/point_of_sale.py /home/frappe/frappe-bench/apps/erpnext/erpnext/selling/page/point_of_sale/point_of_sale.py
COPY --chown=frappe:frappe patches/point_of_sale.css /home/frappe/frappe-bench/apps/erpnext/erpnext/selling/page/point_of_sale/point_of_sale.css

# Scripts de instalación/migración (no se ejecutan automáticamente)
COPY --chown=frappe:frappe patches/bootstrap_server.py patches/migrate_server.py \
    patches/setup_base.py patches/setup_tornialum.py patches/setup_permissions.py \
    patches/setup_ui.py patches/setup_access.py patches/finalize_credentials.py \
    patches/importar_inventario.py \
    /opt/tornialum/scripts/
COPY --chown=frappe:frappe migrations/ /opt/tornialum/migrations/

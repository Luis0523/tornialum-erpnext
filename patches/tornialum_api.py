"""
API backend de la interfaz simplificada TorniAlum.
Se monta en apps/frappe/frappe/tornialum_api.py y se invoca como
frappe.call({method: "frappe.tornialum_api.<funcion>"}).
"""
import json
import math
from collections import defaultdict

import frappe
from frappe.utils import add_days, cint, flt, getdate, nowdate, nowtime

COMPANY = "Tornialum"
CURRENCY = "GTQ"
WAREHOUSES = ["Tienda - T", "Tienda norte - T"]
DEFAULT_PROFILE_BY_USER = {
    "pos@tornialum.local": "POS Tienda",
    "posnorte@local.com": "POS Norte",
}
PROFILE_WAREHOUSE = {
    "POS Tienda": "Tienda - T",
    "POS Norte": "Tienda norte - T",
}
PAYMENT_MODES = ["Efectivo", "Tarjeta", "Transferencia", "Depósito", "Cheque", "Contra entrega"]
ADMIN_ROLES = {"System Manager", "TorniAlum Admin"}
BODEGA_ROLES = {"TorniAlum Bodega", "TorniAlum Admin", "System Manager"}
CAJERO_ROLES = {"TorniAlum Cajero", "TorniAlum Admin", "System Manager"}
ALL_ROLES = ADMIN_ROLES | BODEGA_ROLES | CAJERO_ROLES

ACCOUNT_CASH = "1.9.1.1 - Caja General - T"
ACCOUNT_BANK = "1.9.2.1.1.1 - Cuenta Corriente - T"
ACCOUNT_CARD = "1.9.2.9 - Tarjetas por Cobrar - T"
ACCOUNT_RECEIVABLE = "1.8.9 - Clientes - T"
ACCOUNT_PAYABLE = "2.9 - Proveedores Nacionales - T"
ACCOUNT_COURIER = "1.8.3.9 - Cuentas por Cobrar a Operadores de Envío - T"
ACCOUNT_COGS = "Costo de Ventas - T"
ACCOUNT_INCOME = "Productos - T"
ACCOUNT_DISCOUNT = "6.9 - Descuentos sobre Ventas - T"
COST_CENTER = "Main - T"
PRICE_LISTS = ["Minorista", "Mayorista"]
UOM_FACTORS_DEFAULT = {"Unidad": 1, "Media docena": 6, "Docena": 12, "Medio ciento": 50, "Ciento": 100}



def _new_doc(dt):
    doc = frappe.new_doc(dt)
    doc.flags.ignore_permissions = True
    return doc


def _get_doc(dt, name):
    doc = frappe.get_doc(dt, name)
    doc.flags.ignore_permissions = True
    return doc


def _as_dict(value):
    if isinstance(value, str):
        return frappe._dict(json.loads(value))
    return frappe._dict(value or {})


def _roles():
    return set(frappe.get_roles(frappe.session.user))


def _require(allowed):
    if not (_roles() & set(allowed)):
        frappe.throw("No tiene permiso para esta operación.", frappe.PermissionError)
    frappe.flags.ignore_permissions = True


def _log_user():
    return frappe.session.user


def _is_admin():
    return bool(_roles() & ADMIN_ROLES)


def _number(value, label, default=0.0):
    if value in (None, ""):
        return float(default)
    if isinstance(value, bool):
        frappe.throw("%s debe ser un número válido." % label)
    try:
        number = float(value)
    except (TypeError, ValueError):
        frappe.throw("%s debe ser un número válido." % label)
    if not math.isfinite(number):
        frappe.throw("%s debe ser un número válido." % label)
    return number


def _non_negative(value, label, default=0.0):
    number = _number(value, label, default)
    if number < 0:
        frappe.throw("%s no puede ser negativo." % label)
    return number


def _positive(value, label, default=0.0):
    number = _number(value, label, default)
    if number <= 0:
        frappe.throw("%s debe ser mayor que cero." % label)
    return number


def _percentage(value, label):
    number = _number(value, label)
    if number < 0 or number > 100:
        frappe.throw("%s debe estar entre 0 y 100." % label)
    return number


def _request_id(data):
    key = data.get("request_id") or data.get("idempotency_key") or ""
    key = str(key).strip()
    if len(key) > 140:
        frappe.throw("Identificador de solicitud no válido.")
    return key


def _has_field(doctype, fieldname):
    return bool(frappe.get_meta(doctype).has_field(fieldname))


def _notify_inventory_change(reason="inventory"):
    try:
        frappe.publish_realtime(
            "tornialum_inventory_changed",
            {"reason": reason, "ts": str(frappe.utils.now())},
            after_commit=True,
        )
    except Exception:
        pass


def _expire_reservations():
    """Cancela reservas vencidas sin anticipo para liberar stock reservado."""
    today = getdate(nowdate())
    changed = False
    rows = frappe.get_all(
        "Sales Order",
        filters={
            "company": COMPANY,
            "tl_is_reservation": 1,
            "docstatus": 1,
            "tl_reservation_status": "Activa",
            "tl_reservation_deadline": ["<", today],
        },
        fields=["name", "tl_reservation_advance", "advance_paid"],
    )
    for row in rows:
        if flt(row.tl_reservation_advance) > 0 or flt(row.advance_paid) > 0:
            continue
        try:
            doc = _get_doc("Sales Order", row.name)
            doc.cancel()
            doc.db_set("tl_reservation_status", "Vencida")
            changed = True
        except Exception:
            pass
    if changed:
        _notify_inventory_change("reservation_expired")
    return changed


def _mode_account(mode):
    acct = frappe.db.get_value(
        "Mode of Payment Account", {"parent": mode, "company": COMPANY}, "default_account"
    )
    if not acct:
        mapping = {
            "Efectivo": ACCOUNT_CASH,
            "Tarjeta": ACCOUNT_CARD,
            "Transferencia": ACCOUNT_BANK,
            "Depósito": ACCOUNT_BANK,
            "Cheque": ACCOUNT_BANK,
            "Contra entrega": ACCOUNT_COURIER,
        }
        acct = mapping.get(mode)
    return acct


def _payment_methods():
    return [
        {"name": m, "account": _mode_account(m)}
        for m in PAYMENT_MODES
    ]


def _user_profile(user=None):
    user = user or _log_user()
    if user in DEFAULT_PROFILE_BY_USER:
        return DEFAULT_PROFILE_BY_USER[user]
    if _roles() & {"System Manager", "TorniAlum Admin"}:
        return "POS Tienda"
    return "POS Tienda"


def _profile_for_request(payload):
    profile = (payload.get("pos_profile") or "").strip() or _user_profile()
    if profile not in PROFILE_WAREHOUSE:
        frappe.throw("Perfil de POS no válido.")
    if not (_roles() & {"System Manager", "TorniAlum Admin"}) and profile != _user_profile():
        frappe.throw("No tiene acceso a este POS.")
    return profile


def _warehouse_for_profile(profile):
    return PROFILE_WAREHOUSE.get(profile) or frappe.db.get_value("POS Profile", profile, "warehouse")


def _get_item_uoms(item_code):
    item = frappe.get_cached_doc("Item", item_code)
    factors = [(item.stock_uom, 1.0)]
    for row in item.get("uoms") or []:
        if row.uom != item.stock_uom:
            factors.append((row.uom, flt(row.conversion_factor) or 1.0))
    # keep deterministic order
    order = {u: i for i, u in enumerate(UOM_FACTORS_DEFAULT)}
    factors.sort(key=lambda x: order.get(x[0], 99))
    return item, factors


def _uom_factor(item_code, uom):
    item, factors = _get_item_uoms(item_code)
    if not uom:
        uom = item.stock_uom
    for u, f in factors:
        if u == uom:
            return item, u, f
    frappe.throw("La presentación %s no está configurada para %s." % (uom, item_code))


def _item_price(item_code, price_list, uom):
    rate = frappe.db.get_value(
        "Item Price",
        {
            "item_code": item_code,
            "price_list": price_list,
            "selling": 1,
            "uom": uom,
        },
        "price_list_rate",
        order_by="valid_from desc",
    )
    if rate is not None:
        return flt(rate)
    return None


def _item_price_or_fallback(item_code, price_list, uom, factor):
    rate = _item_price(item_code, price_list, uom)
    if rate is not None:
        return rate
    item = frappe.get_cached_doc("Item", item_code)
    base_price = _item_price(item_code, price_list, item.stock_uom)
    if base_price is None:
        base_price = flt(item.standard_rate) * (factor or 1)
    if uom and uom != item.stock_uom:
        return flt(base_price) * flt(factor or 1)
    return flt(base_price)


def _catalog_rows(warehouse=None, include_zero=True):
    _expire_reservations()
    items = frappe.get_all(
        "Item",
        filters={"is_sales_item": 1, "disabled": 0},
        fields=["name", "item_name", "item_group", "stock_uom", "standard_rate", "description"],
        order_by="item_group, name",
    )
    item_codes = [i.name for i in items]
    prices = {}
    if item_codes:
        for ip in frappe.get_all(
            "Item Price",
            filters={"item_code": ["in", item_codes], "selling": 1, "price_list": ["in", PRICE_LISTS]},
            fields=["item_code", "price_list", "uom", "price_list_rate"],
        ):
            prices.setdefault(ip.item_code, {}).setdefault(ip.price_list, {})[ip.uom] = flt(ip.price_list_rate)
    bins = {}
    if item_codes:
        wh_filter = {"item_code": ["in", item_codes]}
        if warehouse:
            wh_filter["warehouse"] = warehouse
        for b in frappe.get_all(
            "Bin",
            filters=wh_filter,
            fields=["item_code", "warehouse", "actual_qty", "reserved_qty", "projected_qty"],
        ):
            entry = bins.setdefault(b.item_code, {}).setdefault(b.warehouse, {"qty": 0.0, "reserved": 0.0, "projected": 0.0})
            entry["qty"] = flt(b.actual_qty)
            entry["reserved"] = flt(b.reserved_qty)
            entry["projected"] = flt(b.projected_qty)

    reorder = {}
    for r in frappe.get_all("Item Reorder", fields=["parent", "warehouse", "warehouse_reorder_level", "warehouse_reorder_qty"]):
        reorder.setdefault(r.parent, {})[r.warehouse] = {
            "min": flt(r.warehouse_reorder_level),
            "qty": flt(r.warehouse_reorder_qty),
        }

    rows = []
    for it in items:
        code = it.name
        item, factors = _get_item_uoms(code)
        pres = []
        for uom, factor in factors:
            pres.append({
                "uom": uom,
                "factor": factor,
                "prices": {
                    pl: _item_price_or_fallback(code, pl, uom, factor)
                    for pl in PRICE_LISTS
                },
            })
        bin_data = bins.get(code, {})
        stock = {}
        reserved = {}
        available = {}
        for wh, data in bin_data.items():
            qty = flt(data.get("qty"))
            res = flt(data.get("reserved"))
            stock[wh] = qty
            reserved[wh] = res
            available[wh] = max(0.0, qty - res)
        wh_list = [warehouse] if warehouse else WAREHOUSES
        stock = {w: flt(stock.get(w)) for w in wh_list if w in stock or not warehouse}
        reserved = {w: flt(reserved.get(w)) for w in wh_list if w in reserved or not warehouse}
        available = {w: flt(available.get(w)) for w in wh_list if w in available or not warehouse}
        total_qty = sum(flt(stock.get(w)) for w in wh_list)
        total_reserved = sum(flt(reserved.get(w)) for w in wh_list)
        total_available = sum(flt(available.get(w)) for w in wh_list)
        if not include_zero and total_available <= 0:
            continue
        rows.append({
            "code": code,
            "name": it.item_name,
            "group": it.item_group,
            "description": it.description or it.item_name,
            "stock_uom": it.stock_uom,
            "cost": flt(it.standard_rate),
            "presentations": pres,
            "prices": {
                pl: {
                    p["uom"]: p["prices"][pl]
                    for p in pres
                } for pl in PRICE_LISTS
            },
            "stock": stock,
            "reserved": reserved,
            "available": available,
            "total_stock": total_qty,
            "total_reserved": total_reserved,
            "total_available": total_available,
            "reorder": reorder.get(code, {}),
        })
    return rows


# ---------------------------------------------------------------------------
# Contexto inicial
# ---------------------------------------------------------------------------
@frappe.whitelist()
def get_context():
    if frappe.session.user == "Guest":
        frappe.throw("Sesión no válida.", frappe.PermissionError)
    roles = _roles()
    if roles & ADMIN_ROLES:
        role = "admin"
    elif roles & BODEGA_ROLES:
        role = "bodega"
    elif roles & CAJERO_ROLES:
        role = "cajero"
    else:
        role = "none"
    profile = _user_profile()
    open_entry = None
    if role in ("cajero", "admin"):
        open_entry = frappe.db.get_value(
            "POS Opening Entry",
            {"pos_profile": profile, "status": "Open", "docstatus": 1},
            ["name", "period_start_date", "user", "pos_profile"],
            as_dict=True,
        )
    return {
        "user": frappe.session.user,
        "full_name": frappe.db.get_value("User", frappe.session.user, "full_name"),
        "role": role,
        "profile": profile,
        "profiles": list(PROFILE_WAREHOUSE.keys()) if role == "admin" else [profile],
        "warehouses": WAREHOUSES,
        "payment_modes": _payment_methods(),
        "logo_url": "/assets/erpnext/images/LogoTornialum.jpg",
        "company": COMPANY,
        "currency": CURRENCY,
        "open_entry": open_entry,
        "default_customer": "MIN-0001",
        "price_lists": PRICE_LISTS,
    }


@frappe.whitelist()
def get_customers(search=""):
    _require(ALL_ROLES)
    filters = {"disabled": 0}
    or_filters = None
    if search:
        or_filters = [["name", "like", f"%{search}%"], ["customer_name", "like", f"%{search}%"]]
    rows = frappe.get_all(
        "Customer",
        filters=filters,
        or_filters=or_filters,
        fields=["name", "customer_name", "customer_group", "default_price_list"],
        order_by="name",
        limit_page_length=100,
    )
    return rows


@frappe.whitelist()
def create_customer(data):
    _require(ALL_ROLES)
    data = _as_dict(data)
    name = (data.get("customer_name") or "").strip()
    if not name:
        frappe.throw("El nombre del cliente es obligatorio.")
    group = data.get("customer_group") or "Minorista"
    existing = frappe.db.get_value("Customer", {"customer_name": name})
    if existing:
        return {"name": existing, "customer_name": name, "customer_group": group}
    doc = _new_doc("Customer")
    doc.naming_series = "MAY-.####" if group == "Mayorista" else "MIN-.####"
    doc.customer_name = name
    doc.customer_type = "Company" if group == "Mayorista" else "Individual"
    doc.customer_group = group
    doc.territory = "Guatemala"
    doc.default_price_list = "Mayorista" if group == "Mayorista" else "Minorista"
    doc.insert()
    return {"name": doc.name, "customer_name": doc.customer_name, "customer_group": doc.customer_group}


# ---------------------------------------------------------------------------
# Catálogo / inventario
# ---------------------------------------------------------------------------
@frappe.whitelist()
def get_catalog(warehouse=None, include_zero=1):
    _require(ALL_ROLES)
    return _catalog_rows(warehouse=warehouse, include_zero=cint(include_zero))


@frappe.whitelist()
def get_inventory(warehouse=None):
    _require(BODEGA_ROLES)
    rows = []
    for r in _catalog_rows(include_zero=True):
        stock = r["stock"]
        reserved = r["reserved"]
        available = r["available"]
        total = sum(flt(stock.get(w)) for w in WAREHOUSES)
        total_reserved = sum(flt(reserved.get(w)) for w in WAREHOUSES)
        total_available = sum(flt(available.get(w)) for w in WAREHOUSES)
        statuses = []
        for w in WAREHOUSES:
            q = flt(stock.get(w))
            res = flt(reserved.get(w))
            avail = flt(available.get(w))
            minimum = flt((r["reorder"].get(w) or {}).get("min"))
            if q <= 0:
                st = "agotado"
            elif avail <= 0:
                st = "reservado"
            elif minimum and avail <= minimum:
                st = "bajo"
            else:
                st = "ok"
            statuses.append({
                "warehouse": w,
                "qty": q,
                "reserved": res,
                "available": avail,
                "min": minimum,
                "status": st,
            })
        if total <= 0:
            overall = "agotado"
        elif total_available <= 0:
            overall = "reservado"
        elif any(x["status"] in ("bajo", "agotado", "reservado") for x in statuses):
            overall = "bajo"
        else:
            overall = "ok"
        rows.append({
            "code": r["code"],
            "name": r["name"],
            "group": r["group"],
            "stock_uom": r["stock_uom"],
            "cost": r["cost"],
            "stock": stock,
            "reserved": reserved,
            "available": available,
            "total_stock": total,
            "total_reserved": total_reserved,
            "total_available": total_available,
            "warehouses": statuses,
            "status": overall,
        })
    return rows


@frappe.whitelist()
def save_product(data):
    _require(ADMIN_ROLES)
    data = _as_dict(data)
    code = (data.get("code") or "").strip().upper()
    name = (data.get("name") or "").strip()
    group = data.get("group") or "Herrajes"
    if not code:
        frappe.throw("El código del producto es obligatorio.")
    if not name:
        frappe.throw("El nombre del producto es obligatorio.")
    cost = _positive(data.get("cost"), "El costo actual")
    is_new = not frappe.db.exists("Item", code)
    if not is_new and not cint(data.get("editing") or 0):
        frappe.throw("El código %s ya se encuentra registrado." % code)
    item = _new_doc("Item") if is_new else _get_doc("Item", code)
    item.item_code = code
    item.item_name = name
    item.item_group = group
    item.stock_uom = data.get("stock_uom") or "Unidad"
    item.is_stock_item = 1
    item.is_sales_item = 1
    item.is_purchase_item = 1
    item.has_variants = 0
    item.standard_rate = cost
    item.description = data.get("description") or name
    item.disabled = 0 if data.get("enabled", 1) else 1
    presentations = data.get("presentations") or []
    if not presentations:
        presentations = [{"uom": "Unidad"}]
    # UOM rows
    uom_rows = []
    for p in presentations:
        if not isinstance(p, dict):
            frappe.throw("Hay una presentación no válida.")
        uom = p.get("uom") or "Unidad"
        raw_factor = p.get("factor")
        factor = _positive(
            raw_factor if raw_factor not in (None, "") else UOM_FACTORS_DEFAULT.get(uom, 1),
            "El factor de la presentación %s" % uom,
        )
        if uom != item.stock_uom:
            uom_rows.append({"uom": uom, "conversion_factor": factor})
    item.set("uoms", uom_rows)
    item.set("item_defaults", [{
        "company": COMPANY,
        "default_warehouse": "Tienda - T",
        "default_price_list": "Minorista",
        "default_inventory_account": "1.7.2.9 - Inventario de Mercadería - T",
        "income_account": ACCOUNT_INCOME,
        "expense_account": ACCOUNT_COGS,
        "default_cogs_account": ACCOUNT_COGS,
        "buying_cost_center": COST_CENTER,
        "selling_cost_center": COST_CENTER,
    }])
    min_tienda = _non_negative(data.get("min_tienda"), "El stock mínimo de Tienda")
    min_norte = _non_negative(data.get("min_norte"), "El stock mínimo de Tienda norte")
    item.set("reorder_levels", [
        {"warehouse": "Tienda - T", "warehouse_reorder_level": min_tienda, "warehouse_reorder_qty": max(min_tienda * 2, 10), "material_request_type": "Purchase"},
        {"warehouse": "Tienda norte - T", "warehouse_reorder_level": min_norte, "warehouse_reorder_qty": max(min_norte * 2, 5), "material_request_type": "Purchase"},
    ])
    item.save()
    frappe.db.delete("Item Price", {"item_code": code})
    for p in presentations:
        uom = p.get("uom") or "Unidad"
        prices = p.get("prices") or {}
        if not isinstance(prices, dict):
            frappe.throw("Precios no válidos para la presentación %s." % uom)
        for pl in PRICE_LISTS:
            rate = _positive(prices.get(pl), "El precio %s de %s" % (pl, uom))
            price_doc = _new_doc("Item Price")
            price_doc.item_code = code
            price_doc.price_list = pl
            price_doc.price_list_rate = rate
            price_doc.currency = CURRENCY
            price_doc.uom = uom
            price_doc.selling = 1
            price_doc.valid_from = nowdate()
            price_doc.insert()
    return {"code": code, "name": name}


@frappe.whitelist()
def get_groups():
    _require(ADMIN_ROLES)
    return frappe.get_all("Item Group", filters={"is_group": 0}, pluck="name", order_by="name")


@frappe.whitelist()
def get_uoms():
    _require(ALL_ROLES)
    return frappe.get_all("UOM", pluck="name", order_by="name")


# ---------------------------------------------------------------------------
# Compras
# ---------------------------------------------------------------------------
def _ensure_supplier(name):
    existing = frappe.db.get_value("Supplier", {"supplier_name": name})
    if existing:
        return existing
    doc = _new_doc("Supplier")
    doc.naming_series = "SUP-.####"
    doc.supplier_name = name
    doc.supplier_group = "Herrajes"
    doc.supplier_type = "Company"
    doc.country = "Guatemala"
    doc.default_currency = CURRENCY
    doc.default_price_list = "Standard Buying"
    doc.insert()
    return doc.name


@frappe.whitelist()
def get_purchase_data():
    _require(ADMIN_ROLES)
    return {
        "suppliers": frappe.get_all(
            "Supplier", filters={"disabled": 0}, fields=["name", "supplier_name", "supplier_group"], order_by="supplier_name"
        ),
        "warehouses": WAREHOUSES,
        "items": _catalog_rows(include_zero=True),
        "payment_modes": _payment_methods(),
    }


def _create_payment_entry_supplier(pi, payment_mode, reference_no=""):
    account = _mode_account(payment_mode) or ACCOUNT_CASH
    pe = _new_doc("Payment Entry")
    pe.payment_type = "Pay"
    pe.party_type = "Supplier"
    pe.party = pi.supplier
    pe.company = COMPANY
    pe.posting_date = nowdate()
    pe.posting_time = nowtime()
    pe.paid_from = account
    pe.paid_to = ACCOUNT_PAYABLE
    pe.paid_amount = flt(pi.grand_total)
    pe.received_amount = flt(pi.grand_total)
    pe.mode_of_payment = payment_mode
    pe.reference_no = reference_no or pi.name
    pe.reference_date = nowdate()
    pe.party_account = ACCOUNT_PAYABLE
    pe.party_account_currency = CURRENCY
    pe.append("references", {
        "reference_doctype": "Purchase Invoice",
        "reference_name": pi.name,
        "allocated_amount": flt(pi.grand_total),
    })
    pe.run_method("set_missing_values")
    pe.insert()
    pe.submit()
    return pe.name


def _finalize_receipt(pr_name):
    pr = _get_doc("Purchase Receipt", pr_name)
    if pr.docstatus == 0:
        pr.submit()
    elif pr.docstatus != 1:
        frappe.throw("La recepción no se puede procesar en su estado actual.")
    # find PO
    po_name = None
    for row in pr.items:
        if row.get("purchase_order"):
            po_name = row.purchase_order
            break
    po = _get_doc("Purchase Order", po_name) if po_name else None
    payment_type = (po.get("tl_payment_type") if po else None) or "Contado"
    payment_mode = (po.get("tl_payment_mode") if po else None) or "Efectivo"
    payment_ref = (po.get("tl_payment_reference") if po else None) or ""
    # Existing PI for this PO?
    pi_name = frappe.db.get_value("Purchase Invoice Item", {"purchase_receipt": pr.name}, "parent")
    if pi_name and frappe.db.get_value("Purchase Invoice", pi_name, "docstatus") == 1:
        pi = _get_doc("Purchase Invoice", pi_name)
    else:
        pi = _new_doc("Purchase Invoice")
        pi.company = COMPANY
        pi.supplier = pr.supplier
        pi.posting_date = nowdate()
        pi.posting_time = nowtime()
        pi.set_posting_time = 1
        pi.currency = CURRENCY
        pi.conversion_rate = 1
        pi.buying_price_list = "Standard Buying"
        pi.ignore_pricing_rule = 1
        pi.bill_no = pr.name
        pi.bill_date = pr.posting_date
        po_items = {r.name: r for r in (po.items if po else [])}
        stock_not_billed = frappe.get_cached_value("Company", COMPANY, "stock_received_but_not_billed")
        for r in pr.items:
            pi.append("items", {
                "item_code": r.item_code,
                "item_name": r.item_name,
                "qty": r.qty,
                "uom": r.uom,
                "stock_uom": r.stock_uom,
                "conversion_factor": r.conversion_factor,
                "rate": r.rate,
                "warehouse": r.warehouse,
                "purchase_receipt": pr.name,
                "pr_detail": r.name,
                "purchase_order": r.get("purchase_order"),
                "po_detail": r.get("purchase_order_item"),
                "expense_account": stock_not_billed,
            })
        pi.insert()
        pi.submit()
        pi_name = pi.name
        pi = _get_doc("Purchase Invoice", pi_name)
    # Update item default costs based on purchase (base unit)
    for r in pr.items:
        factor = flt(r.conversion_factor) or 1
        base_cost = flt(r.rate) / factor
        frappe.db.set_value("Item", r.item_code, "standard_rate", base_cost)
    # Payment if contado
    payment_entry = None
    if payment_type == "Contado":
        if frappe.db.get_value("Purchase Invoice", pi_name, "outstanding_amount") > 0:
            payment_entry = _create_payment_entry_supplier(pi, payment_mode, payment_ref)
    _notify_inventory_change("receipt")
    return {
        "pr": pr_name,
        "pi": pi_name,
        "po": po_name,
        "payment_type": payment_type,
        "payment_entry": payment_entry,
        "status": frappe.db.get_value("Purchase Invoice", pi_name, "status"),
    }


@frappe.whitelist()
def create_purchase(data):
    _require(ADMIN_ROLES)
    data = _as_dict(data)
    request_id = _request_id(data)
    if request_id and _has_field("Purchase Order", "tl_request_id"):
        existing = frappe.db.get_value(
            "Purchase Order", {"tl_request_id": request_id}, ["name", "tl_receive_mode"], as_dict=True
        )
        if existing:
            pr_rows = frappe.db.sql(
                """SELECT pr.name FROM `tabPurchase Receipt` pr
                   JOIN `tabPurchase Receipt Item` pri ON pri.parent=pr.name
                   WHERE pri.purchase_order=%s ORDER BY pr.creation DESC LIMIT 1""",
                (existing.name,),
            )
            return {
                "po": existing.name,
                "pr": pr_rows[0][0] if pr_rows else None,
                "receive_mode": existing.get("tl_receive_mode") or data.get("receive_mode") or "Bodega",
                "duplicate": True,
            }
    supplier_name = (data.get("supplier") or "").strip()
    warehouse = data.get("warehouse") or "Tienda - T"
    items = data.get("items") or []
    payment_type = data.get("payment_type") or "Contado"
    payment_mode = data.get("payment_mode") or "Efectivo"
    payment_reference = data.get("payment_reference") or ""
    receive_mode = data.get("receive_mode") or "Bodega"
    notes = data.get("notes") or ""
    if not supplier_name:
        frappe.throw("Seleccione un proveedor.")
    if not isinstance(items, list) or not items:
        frappe.throw("Agregue al menos un producto.")
    if warehouse not in WAREHOUSES:
        frappe.throw("Almacén no válido.")
    if payment_type not in ("Contado", "Crédito"):
        frappe.throw("Tipo de pago no válido.")
    if payment_mode not in PAYMENT_MODES:
        frappe.throw("Método de pago no válido.")
    if receive_mode not in ("Bodega", "Inmediato"):
        frappe.throw("Modo de recepción no válido.")
    supplier = supplier_name if frappe.db.exists("Supplier", supplier_name) else _ensure_supplier(supplier_name)
    po = _new_doc("Purchase Order")
    po.company = COMPANY
    po.supplier = supplier
    po.transaction_date = nowdate()
    po.schedule_date = nowdate()
    po.currency = CURRENCY
    po.conversion_rate = 1
    po.buying_price_list = "Standard Buying"
    po.ignore_pricing_rule = 1
    po.set_warehouse = warehouse
    po.tl_payment_type = payment_type
    po.tl_payment_mode = payment_mode
    po.tl_payment_reference = payment_reference
    po.tl_receive_mode = receive_mode
    if request_id and _has_field("Purchase Order", "tl_request_id"):
        po.tl_request_id = request_id
    if notes:
        po.remarks = notes
    valid_lines = 0
    for line in items:
        if not isinstance(line, dict):
            frappe.throw("Hay una línea de compra no válida.")
        code = line.get("item_code")
        if not code:
            continue
        item, uom, factor = _uom_factor(code, line.get("uom") or "Unidad")
        qty = _positive(line.get("qty"), "La cantidad de %s" % code)
        raw_cost = line.get("cost")
        cost_value = raw_cost if raw_cost not in (None, "") else item.standard_rate * factor
        cost = _positive(cost_value, "El costo unitario de %s" % code)
        frappe.db.set_value("Item", code, "standard_rate", cost / factor)
        po.append("items", {
            "item_code": code,
            "item_name": item.item_name,
            "qty": qty,
            "uom": uom,
            "stock_uom": item.stock_uom,
            "conversion_factor": factor,
            "rate": cost,
            "warehouse": warehouse,
            "schedule_date": nowdate(),
        })
        valid_lines += 1
    if not valid_lines:
        frappe.throw("Agregue al menos un producto válido.")
    po.insert()
    po.submit()
    # Create draft PR linked to PO
    pr = _new_doc("Purchase Receipt")
    pr.company = COMPANY
    pr.supplier = supplier
    pr.posting_date = nowdate()
    pr.posting_time = nowtime()
    pr.set_posting_time = 1
    pr.currency = CURRENCY
    pr.conversion_rate = 1
    pr.ignore_pricing_rule = 1
    pr.supplier_delivery_note = payment_reference or po.name
    for row in po.items:
        pr.append("items", {
            "item_code": row.item_code,
            "item_name": row.item_name,
            "qty": row.qty,
            "uom": row.uom,
            "stock_uom": row.stock_uom,
            "conversion_factor": row.conversion_factor,
            "rate": row.rate,
            "warehouse": row.warehouse,
            "purchase_order": po.name,
            "purchase_order_item": row.name,
        })
    pr.insert()
    result = {"po": po.name, "pr": pr.name, "receive_mode": receive_mode}
    if receive_mode == "Inmediato":
        result.update(_finalize_receipt(pr.name))
    return result


@frappe.whitelist()
def get_pending_receipts():
    _require(BODEGA_ROLES)
    rows = []
    for pr in frappe.get_all(
        "Purchase Receipt",
        filters={"docstatus": 0, "company": COMPANY},
        fields=["name", "supplier", "supplier_name", "posting_date", "grand_total", "status"],
        order_by="creation desc",
    ):
        doc = _get_doc("Purchase Receipt", pr.name)
        po_name = None
        items = []
        for r in doc.items:
            po_name = po_name or r.get("purchase_order")
            items.append({"item_code": r.item_code, "item_name": r.item_name, "qty": r.qty, "uom": r.uom, "rate": r.rate})
        po = _get_doc("Purchase Order", po_name) if po_name else None
        rows.append({
            "name": pr.name,
            "po": po_name,
            "supplier": pr.supplier,
            "supplier_name": pr.supplier_name or pr.supplier,
            "posting_date": str(pr.posting_date),
            "total": flt(pr.grand_total),
            "items": items,
            "payment_type": (po.get("tl_payment_type") if po else None) or "Contado",
            "payment_mode": (po.get("tl_payment_mode") if po else None) or "Efectivo",
            "warehouse": doc.items[0].warehouse if doc.items else "",
        })
    return rows


@frappe.whitelist()
def receive_purchase(pr_name):
    _require(BODEGA_ROLES)
    if not frappe.db.exists("Purchase Receipt", pr_name):
        frappe.throw("Recepción no encontrada.")
    return _finalize_receipt(pr_name)


@frappe.whitelist()
def get_recent_purchases(limit=30):
    _require(ADMIN_ROLES)
    rows = []
    for po in frappe.get_all(
        "Purchase Order",
        filters={"company": COMPANY},
        fields=["name", "supplier", "supplier_name", "transaction_date", "grand_total", "status", "tl_payment_type", "tl_payment_mode", "tl_receive_mode"],
        order_by="creation desc",
        limit_page_length=cint(limit),
    ):
        pr = frappe.db.sql(
            """SELECT pr.name, pr.docstatus FROM `tabPurchase Receipt` pr
               JOIN `tabPurchase Receipt Item` pri ON pri.parent=pr.name
               WHERE pri.purchase_order=%s ORDER BY pr.creation DESC LIMIT 1""",
            (po.name,),
            as_dict=True,
        )
        pi = frappe.db.sql(
            """SELECT pi.name, pi.docstatus, pi.status, pi.outstanding_amount FROM `tabPurchase Invoice` pi
               JOIN `tabPurchase Invoice Item` pii ON pii.parent=pi.name
               WHERE pii.purchase_order=%s ORDER BY pi.creation DESC LIMIT 1""",
            (po.name,),
            as_dict=True,
        )
        rows.append({
            "po": po.name,
            "supplier": po.supplier_name or po.supplier,
            "transaction_date": str(po.transaction_date),
            "total": flt(po.grand_total),
            "status": po.status,
            "payment_type": po.get("tl_payment_type") or "Contado",
            "payment_mode": po.get("tl_payment_mode") or "",
            "receive_mode": po.get("tl_receive_mode") or "",
            "pr": pr[0].name if pr else None,
            "pr_status": pr[0].docstatus if pr else None,
            "pi": pi[0].name if pi else None,
            "pi_status": pi[0].status if pi else None,
            "outstanding": flt(pi[0].outstanding_amount) if pi else 0,
        })
    return rows


@frappe.whitelist()
def get_payables():
    _require(ADMIN_ROLES)
    rows = frappe.get_all(
        "Purchase Invoice",
        filters={"docstatus": 1, "outstanding_amount": [">", 0], "company": COMPANY},
        fields=["name", "supplier", "supplier_name", "posting_date", "grand_total", "outstanding_amount", "status", "bill_no"],
        order_by="posting_date desc",
    )
    for r in rows:
        r["posting_date"] = str(r.posting_date)
        r["grand_total"] = flt(r.grand_total)
        r["outstanding_amount"] = flt(r.outstanding_amount)
    return rows


@frappe.whitelist()
def pay_purchase_invoice(data):
    _require(ADMIN_ROLES)
    data = _as_dict(data)
    pi = _get_doc("Purchase Invoice", data.get("invoice"))
    if pi.docstatus != 1:
        frappe.throw("La factura debe estar enviada.")
    outstanding = flt(pi.outstanding_amount)
    if outstanding <= 0:
        frappe.throw("La factura no tiene saldo pendiente.")
    raw_amount = data.get("amount")
    amount = _positive(raw_amount if raw_amount not in (None, "") else outstanding, "El monto a pagar")
    if amount > outstanding + 0.01:
        frappe.throw("El monto no puede superar el saldo pendiente: %.2f" % outstanding)
    mode = data.get("mode_of_payment") or "Efectivo"
    if mode not in PAYMENT_MODES:
        frappe.throw("Método de pago no válido.")
    account = _mode_account(mode) or ACCOUNT_CASH
    pe = _new_doc("Payment Entry")
    pe.payment_type = "Pay"
    pe.party_type = "Supplier"
    pe.party = pi.supplier
    pe.company = COMPANY
    pe.posting_date = nowdate()
    pe.posting_time = nowtime()
    pe.paid_from = account
    pe.paid_to = ACCOUNT_PAYABLE
    pe.paid_amount = amount
    pe.received_amount = amount
    pe.mode_of_payment = mode
    pe.reference_no = data.get("reference") or pi.name
    pe.reference_date = nowdate()
    pe.party_account = ACCOUNT_PAYABLE
    pe.party_account_currency = CURRENCY
    pe.append("references", {
        "reference_doctype": "Purchase Invoice",
        "reference_name": pi.name,
        "allocated_amount": min(amount, flt(pi.outstanding_amount)),
    })
    pe.run_method("set_missing_values")
    pe.insert()
    pe.submit()
    return {"payment_entry": pe.name, "invoice": pi.name}


# ---------------------------------------------------------------------------
# Inventario / traslados
# ---------------------------------------------------------------------------
@frappe.whitelist()
def transfer_stock(data):
    _require(ADMIN_ROLES | {"TorniAlum Bodega"})
    data = _as_dict(data)
    from_wh = data.get("from_warehouse")
    to_wh = data.get("to_warehouse")
    items = data.get("items") or []
    if from_wh not in WAREHOUSES or to_wh not in WAREHOUSES or from_wh == to_wh:
        frappe.throw("Seleccione almacenes de origen y destino válidos.")
    if not items:
        frappe.throw("Agregue productos al traslado.")
    se = _new_doc("Stock Entry")
    se.company = COMPANY
    se.stock_entry_type = "Material Transfer"
    se.purpose = "Material Transfer"
    se.posting_date = nowdate()
    se.posting_time = nowtime()
    se.set_posting_time = 1
    se.from_warehouse = from_wh
    se.to_warehouse = to_wh
    if not isinstance(items, list):
        frappe.throw("Agregue productos al traslado.")
    stock_adjustment_account = frappe.get_cached_value("Company", COMPANY, "stock_adjustment_account")
    for line in items:
        code = line.get("item_code")
        if not code:
            continue
        item, uom, factor = _uom_factor(code, line.get("uom") or "Unidad")
        qty_base = _positive(line.get("qty"), "La cantidad de %s" % code) * factor
        se.append("items", {
            "item_code": code,
            "item_name": item.item_name,
            "qty": qty_base,
            "uom": item.stock_uom,
            "stock_uom": item.stock_uom,
            "conversion_factor": 1,
            "s_warehouse": from_wh,
            "t_warehouse": to_wh,
            "basic_rate": flt(item.standard_rate),
            "expense_account": stock_adjustment_account,
        })
    se.run_method("set_missing_values")
    se.run_method("calculate_rate_and_amount")
    se.insert()
    se.submit()
    _notify_inventory_change("transfer")
    return {"name": se.name, "from_warehouse": from_wh, "to_warehouse": to_wh}


@frappe.whitelist()
def get_transfers(limit=30):
    _require(ADMIN_ROLES | {"TorniAlum Bodega"})
    rows = frappe.get_all(
        "Stock Entry",
        filters={"stock_entry_type": "Material Transfer", "company": COMPANY},
        fields=["name", "docstatus", "from_warehouse", "to_warehouse", "posting_date", "posting_time", "remarks"],
        order_by="creation desc",
        limit_page_length=cint(limit),
    )
    for r in rows:
        r["posting_date"] = str(r.posting_date)
        r["items"] = frappe.get_all(
            "Stock Entry Detail", filters={"parent": r.name}, fields=["item_code", "item_name", "qty", "uom", "s_warehouse", "t_warehouse"]
        )
    return rows


# ---------------------------------------------------------------------------
# POS: caja y ventas
# ---------------------------------------------------------------------------
@frappe.whitelist()
def get_cash_state(pos_profile=None):
    _require(ADMIN_ROLES | CAJERO_ROLES)
    profile = pos_profile or _user_profile()
    if not (_roles() & {"System Manager", "TorniAlum Admin"}) and profile != _user_profile():
        frappe.throw("No tiene acceso a este POS.")
    entry = frappe.db.get_value(
        "POS Opening Entry",
        {"pos_profile": profile, "status": "Open", "docstatus": 1},
        ["name", "period_start_date", "user", "pos_profile"],
        as_dict=True,
    )
    balances = []
    if entry:
        e = _get_doc("POS Opening Entry", entry.name)
        balances = [{"mode_of_payment": r.mode_of_payment, "amount": flt(r.opening_amount)} for r in e.balance_details]
    stale = bool(
        entry
        and entry.get("period_start_date")
        and getdate(entry.period_start_date) < getdate(nowdate())
    )
    return {"profile": profile, "open_entry": entry, "balances": balances, "stale": stale}


@frappe.whitelist()
def open_cash(data):
    _require(ADMIN_ROLES | CAJERO_ROLES)
    data = _as_dict(data)
    profile = _profile_for_request(data)
    if frappe.db.exists("POS Opening Entry", {"pos_profile": profile, "status": "Open", "docstatus": 1}):
        frappe.throw("Ya existe una apertura abierta para este POS.")
    balances = data.get("balances") or []
    if not isinstance(balances, list):
        frappe.throw("Los montos iniciales no son válidos.")
    if not balances:
        balances = [{"mode_of_payment": m, "amount": 0} for m in PAYMENT_MODES]
    doc = _new_doc("POS Opening Entry")
    doc.period_start_date = frappe.utils.now_datetime()
    doc.posting_date = nowdate()
    doc.user = frappe.session.user
    doc.company = COMPANY
    doc.pos_profile = profile
    for b in balances:
        if not isinstance(b, dict):
            frappe.throw("Los montos iniciales no son válidos.")
        mode = b.get("mode_of_payment") or "Efectivo"
        if mode not in PAYMENT_MODES:
            frappe.throw("Método de pago no válido: %s" % mode)
        amount = _non_negative(b.get("amount"), "El monto inicial de %s" % mode)
        doc.append("balance_details", {
            "mode_of_payment": mode,
            "opening_amount": amount,
        })
    doc.insert()
    doc.submit()
    return {"name": doc.name, "profile": profile, "status": doc.status}


@frappe.whitelist()
def close_cash(data):
    _require(ADMIN_ROLES | CAJERO_ROLES)
    data = _as_dict(data)
    profile = _profile_for_request(data)
    opening_name = data.get("opening_entry")
    if not opening_name:
        opening_name = frappe.db.get_value("POS Opening Entry", {"pos_profile": profile, "status": "Open", "docstatus": 1}, "name")
    if not opening_name:
        frappe.throw("No hay apertura de caja abierta.")
    # Bloquea la apertura para serializar cierres duplicados simultáneos.
    opening_state = frappe.db.sql(
        "SELECT name, docstatus, status FROM `tabPOS Opening Entry` WHERE name=%s FOR UPDATE",
        (opening_name,),
        as_dict=True,
    )
    if not opening_state:
        frappe.throw("No hay apertura de caja abierta.")
    existing_closing = frappe.db.sql(
        """SELECT name FROM `tabPOS Closing Entry`
           WHERE pos_opening_entry=%s AND docstatus=1 LIMIT 1 FOR UPDATE""",
        (opening_name,),
        as_dict=True,
    )
    if existing_closing:
        frappe.throw("La caja ya fue cerrada con el cierre %s." % existing_closing[0].name)
    if opening_state[0].docstatus != 1 or opening_state[0].status != "Open":
        frappe.throw("No hay apertura de caja abierta.")
    opening = _get_doc("POS Opening Entry", opening_name)
    raw_counts = data.get("counted") or {}
    if not isinstance(raw_counts, dict):
        frappe.throw("Los montos contados no son válidos.")
    counts = {}
    for mode, raw_value in raw_counts.items():
        if mode not in PAYMENT_MODES:
            continue
        counts[mode] = _non_negative(raw_value, "El monto contado de %s" % mode)
    invoices = frappe.get_all(
        "Sales Invoice",
        filters={
            "company": COMPANY,
            "docstatus": 1,
            "is_pos": 1,
            "is_created_using_pos": 1,
            "pos_profile": profile,
            "posting_date": [">=", getdate(opening.period_start_date)],
            "pos_closing_entry": ["in", ["", None]],
        },
        fields=["name", "posting_date", "customer", "grand_total", "is_return", "return_against"],
        order_by="creation asc",
    )
    # expected payments from invoices
    expected = defaultdict(float)
    for inv in invoices:
        for p in frappe.get_all(
            "Sales Invoice Payment",
            filters={"parent": inv.name},
            fields=["mode_of_payment", "amount"],
        ):
            expected[p.mode_of_payment] += flt(p.amount)
    # Also include Payment Entries created by the same user during the shift
    # (quick balance collection, reservation advances/pickups, refunds, etc.)
    for pe in frappe.get_all(
        "Payment Entry",
        filters={
            "company": COMPANY,
            "docstatus": 1,
            "owner": opening.user,
            "creation": [">=", opening.period_start_date],
        },
        fields=["name", "payment_type", "paid_from", "paid_to", "paid_amount", "mode_of_payment"],
    ):
        mode = pe.mode_of_payment
        if mode not in PAYMENT_MODES:
            continue
        acct = _mode_account(mode)
        if pe.payment_type == "Receive" and pe.paid_to == acct:
            expected[mode] += flt(pe.paid_amount)
        elif pe.payment_type == "Pay" and pe.paid_from == acct:
            expected[mode] -= flt(pe.paid_amount)
    opening_amounts = {r.mode_of_payment: flt(r.opening_amount) for r in opening.balance_details}
    payment_rows = []
    for mode in PAYMENT_MODES:
        opening_amt = opening_amounts.get(mode, 0)
        expected_amt = opening_amt + expected.get(mode, 0)
        counted_amt = counts.get(mode, 0)
        payment_rows.append({
            "mode_of_payment": mode,
            "opening_amount": opening_amt,
            "expected_amount": expected_amt,
            "closing_amount": counted_amt,
            "difference": counted_amt - expected_amt,
        })
    closing = _new_doc("POS Closing Entry")
    closing.period_start_date = opening.period_start_date
    closing.period_end_date = frappe.utils.now_datetime()
    closing.posting_date = nowdate()
    closing.posting_time = nowtime()
    closing.pos_opening_entry = opening.name
    closing.pos_profile = profile
    closing.company = COMPANY
    closing.user = opening.user
    for inv in invoices:
        closing.append("sales_invoices", {
            "sales_invoice": inv.name,
            "posting_date": inv.posting_date,
            "customer": inv.customer,
            "grand_total": inv.grand_total,
            "is_return": inv.is_return,
            "return_against": inv.return_against,
        })
    for row in payment_rows:
        closing.append("payment_reconciliation", row)
    closing.insert()
    closing.submit()
    return {
        "name": closing.name,
        "status": closing.status,
        "invoices": [i.name for i in invoices],
        "payment_reconciliation": payment_rows,
    }


def _parse_payments(payments, total, is_cod=False):
    rows = []
    if not payments:
        rows.append({
            "mode_of_payment": "Contra entrega" if is_cod else "Efectivo",
            "amount": 0,
            "reference_no": "",
            "account": _mode_account("Contra entrega" if is_cod else "Efectivo"),
        })
        return rows
    if not isinstance(payments, list):
        frappe.throw("Los datos de pago no son válidos.")
    for p in payments:
        if not isinstance(p, dict):
            frappe.throw("Los datos de pago no son válidos.")
        mode = p.get("mode_of_payment") or "Efectivo"
        amt = _non_negative(p.get("amount"), "El monto del pago en %s" % mode)
        if amt <= 0:
            continue
        if mode not in PAYMENT_MODES:
            frappe.throw("Método de pago no válido: %s" % mode)
        if mode == "Contra entrega" and not is_cod:
            frappe.throw("Para pago contra entrega marque la opción correspondiente.")
        rows.append({
            "mode_of_payment": mode,
            "amount": amt,
            "reference_no": p.get("reference_no") or "",
            "account": _mode_account(mode),
        })
    if not rows:
        rows.append({
            "mode_of_payment": "Contra entrega" if is_cod else "Efectivo",
            "amount": 0,
            "reference_no": "",
            "account": _mode_account("Contra entrega" if is_cod else "Efectivo"),
        })
    return rows


def _get_coupon_percent(code):
    if not code:
        return 0
    code = str(code).strip()
    name = frappe.db.get_value("Coupon Code", {"coupon_code": code}, "name") or (
        code if frappe.db.exists("Coupon Code", code) else None
    )
    if not name:
        return 0
    doc = _get_doc("Coupon Code", name)
    pct = 0
    if doc.get("pricing_rule"):
        pct = flt(frappe.db.get_value("Pricing Rule", doc.pricing_rule, "discount_percentage"))
    return pct


@frappe.whitelist()
def validate_coupon(code=""):
    _require(ALL_ROLES)
    code = str(code or "").strip()
    pct = _get_coupon_percent(code)
    return {"valid": bool(pct), "percent": flt(pct), "code": code}


def _pos_sale_result(inv, change_amount=0.0):
    return {
        "name": inv.name,
        "grand_total": flt(inv.grand_total),
        "paid_amount": flt(inv.paid_amount),
        "outstanding_amount": flt(inv.outstanding_amount),
        "change_amount": flt(change_amount),
        "status": inv.status,
        "customer": inv.customer,
        "customer_name": inv.customer_name,
        "posting_date": str(inv.posting_date),
        "posting_time": str(inv.posting_time),
        "delivery_type": inv.get("tl_delivery_type") or "Mostrador",
        "courier": inv.get("tl_courier") or "",
        "tracking_no": inv.get("tl_tracking_no") or "",
        "shipping_address": inv.get("tl_shipping_address") or "",
        "is_cod": bool(cint(inv.get("tl_is_cod") or 0)),
        "warehouse": inv.get("set_warehouse") or "",
    }


@frappe.whitelist()
def pos_sale(data):
    _require(ADMIN_ROLES | CAJERO_ROLES)
    data = _as_dict(data)
    profile = _profile_for_request(data)
    warehouse = _warehouse_for_profile(profile)
    _expire_reservations()
    request_id = _request_id(data)
    if request_id and _has_field("Sales Invoice", "tl_request_id"):
        existing_name = frappe.db.get_value("Sales Invoice", {"tl_request_id": request_id}, "name")
        if existing_name:
            return _pos_sale_result(_get_doc("Sales Invoice", existing_name))
    # must have open entry
    opening = frappe.db.get_value(
        "POS Opening Entry",
        {"pos_profile": profile, "status": "Open", "docstatus": 1},
        ["name", "user", "period_start_date"],
        as_dict=True,
    )
    if not opening:
        frappe.throw("Debe abrir la caja antes de vender en este POS.")
    opening_date = getdate(opening.period_start_date) if opening.get("period_start_date") else None
    if opening_date and opening_date < getdate(nowdate()):
        frappe.throw(
            "La apertura de caja %s es de un día anterior. Cierre la caja y abra una nueva."
            % opening.name
        )
    customer = data.get("customer") or "MIN-0001"
    if not frappe.db.exists("Customer", customer):
        frappe.throw("Cliente no encontrado.")
    cust = _get_doc("Customer", customer)
    price_list = cust.default_price_list if cust.default_price_list in PRICE_LISTS else "Minorista"
    items = data.get("items") or []
    if not isinstance(items, list) or not items:
        frappe.throw("El carrito está vacío.")
    delivery_type = data.get("delivery_type") or "Mostrador"
    if delivery_type not in ("Mostrador", "Envío"):
        frappe.throw("Tipo de entrega no válido.")
    courier = (data.get("courier") or "").strip()
    tracking_no = (data.get("tracking_no") or "").strip()
    shipping_address = (data.get("shipping_address") or "").strip()
    is_cod = cint(data.get("is_cod") or 0)
    if delivery_type == "Envío":
        courier = courier or "Forza"
        if not tracking_no:
            frappe.throw("Ingrese el número de guía para el envío.")
        if not shipping_address:
            frappe.throw("Ingrese la dirección de envío.")
    else:
        courier = ""
        tracking_no = ""
        shipping_address = ""
        is_cod = 0
    # Validate stock availability at warehouse (base UOM), descontando reservas
    need = defaultdict(float)
    for line in items:
        if not isinstance(line, dict):
            frappe.throw("Hay una línea de venta no válida.")
        code = line.get("item_code") or line.get("code")
        if not code:
            continue
        _item, _uom, _factor = _uom_factor(code, line.get("uom") or "Unidad")
        need[code] += _positive(line.get("qty"), "La cantidad de %s" % code) * _factor
    for code, qty_base in need.items():
        if qty_base <= 0:
            continue
        bin_row = frappe.db.get_value(
            "Bin", {"item_code": code, "warehouse": warehouse}, ["actual_qty", "reserved_qty"], as_dict=True
        ) or {}
        actual = flt(bin_row.get("actual_qty"))
        reserved = flt(bin_row.get("reserved_qty"))
        available = max(0.0, actual - reserved)
        if qty_base > available + 1e-6:
            frappe.throw(
                "Stock insuficiente para %s en %s. Disponible: %s (físico: %s, reservado: %s)."
                % (code, warehouse, available, actual, reserved)
            )
    inv = _new_doc("Sales Invoice")
    inv.company = COMPANY
    inv.customer = customer
    inv.posting_date = nowdate()
    inv.posting_time = nowtime()
    inv.set_posting_time = 1
    inv.due_date = nowdate()
    inv.currency = CURRENCY
    inv.conversion_rate = 1
    inv.price_list_currency = CURRENCY
    inv.plc_conversion_rate = 1
    inv.selling_price_list = price_list
    inv.set_warehouse = warehouse
    inv.update_stock = 1
    inv.is_pos = 1
    inv.is_created_using_pos = 1
    inv.pos_profile = profile
    inv.ignore_pricing_rule = 1
    inv.tl_delivery_type = delivery_type
    inv.tl_courier = courier
    inv.tl_tracking_no = tracking_no
    if _has_field("Sales Invoice", "tl_shipping_address"):
        inv.tl_shipping_address = shipping_address
    inv.tl_is_cod = 1 if is_cod else 0
    if request_id and _has_field("Sales Invoice", "tl_request_id"):
        inv.tl_request_id = request_id
    if data.get("notes"):
        inv.remarks = data.get("remarks") or data.get("notes")
    total_before_discount = 0.0
    for line in items:
        if not isinstance(line, dict):
            frappe.throw("Hay una línea de venta no válida.")
        code = line.get("item_code") or line.get("code")
        if not code:
            continue
        item, uom, factor = _uom_factor(code, line.get("uom") or "Unidad")
        qty = _positive(line.get("qty"), "La cantidad de %s" % code)
        if _is_admin():
            raw_rate = line.get("rate")
            rate_value = raw_rate if raw_rate not in (None, "") else _item_price_or_fallback(code, price_list, uom, factor)
            rate = _non_negative(rate_value, "El precio de %s" % code)
        else:
            rate = _non_negative(_item_price_or_fallback(code, price_list, uom, factor), "El precio de %s" % code)
        total_before_discount += qty * rate
        inv.append("items", {
            "item_code": code,
            "item_name": item.item_name,
            "qty": qty,
            "uom": uom,
            "stock_uom": item.stock_uom,
            "conversion_factor": factor,
            "rate": rate,
            "price_list_rate": rate,
            "warehouse": warehouse,
            "cost_center": COST_CENTER,
        })
    if not inv.items:
        frappe.throw("El carrito está vacío.")
    coupon = data.get("coupon_code") or ""
    discount_pct = _percentage(data.get("discount_percentage") or 0, "El descuento")
    if coupon:
        cpct = _get_coupon_percent(coupon)
        if not cpct:
            frappe.throw("Cupón no válido o vencido: %s" % coupon)
        discount_pct = _percentage(cpct, "El descuento del cupón")
        inv.tl_coupon_code = str(coupon).strip()
    if discount_pct > 0:
        inv.additional_discount_percentage = discount_pct
        inv.apply_discount_on = "Grand Total"
    # First let ERPNext fill POS profile fields/accounts, then apply discount & payments
    inv.run_method("set_missing_values")
    if discount_pct > 0:
        inv.additional_discount_percentage = discount_pct
        inv.apply_discount_on = "Grand Total"
    inv.calculate_taxes_and_totals()
    # payments after set_missing_values (which rebuilds payment rows from POS profile)
    total_est = flt(inv.grand_total)
    if total_est < -0.005:
        frappe.throw("El total de la venta no puede ser negativo.")
    change_amount = 0.0
    if is_cod:
        payments = [{"mode_of_payment": "Contra entrega", "amount": 0, "reference_no": "", "account": ACCOUNT_COURIER}]
    else:
        payments = _parse_payments(data.get("payments") or [], total_est, is_cod=False)
        paid_total = sum(flt(p.get("amount")) for p in payments)
        if paid_total > total_est + 0.01:
            # El excedente se devuelve como cambio; solo puede provenir de efectivo.
            change_amount = round(paid_total - total_est, 2)
            cash_rows = [p for p in payments if p.get("mode_of_payment") == "Efectivo" and flt(p.get("amount")) > 0]
            cash_total = sum(flt(p.get("amount")) for p in cash_rows)
            if not cash_rows or cash_total + 0.01 < change_amount:
                frappe.throw("El cambio solo se puede otorgar con pago en efectivo.")
            remaining = change_amount
            for row in cash_rows:
                amt = flt(row.get("amount"))
                cut = min(amt, remaining)
                row["amount"] = round(amt - cut, 2)
                remaining = round(remaining - cut, 2)
                if remaining <= 0.005:
                    break
            payments = [p for p in payments if flt(p.get("amount")) > 0.0001 or p.get("mode_of_payment") == "Efectivo"]
            if not payments:
                payments = [{"mode_of_payment": "Efectivo", "amount": 0, "reference_no": "", "account": _mode_account("Efectivo")}]
            paid_total = sum(flt(p.get("amount")) for p in payments)
        allow_partial = cint(data.get("allow_partial") or 0)
        if paid_total + 0.01 < total_est:
            if not allow_partial:
                frappe.throw("El pago debe cubrir el total de la venta. Para pago parcial active la opción Crédito / pago parcial.")
            if customer == "MIN-0001":
                frappe.throw("Seleccione un cliente identificado para dejar saldo pendiente.")
    inv.set("payments", payments)
    inv.insert()
    inv.submit()
    _notify_inventory_change("sale")
    return _pos_sale_result(inv, change_amount=change_amount)


@frappe.whitelist()
def get_recent_sales(limit=50):
    _require(ADMIN_ROLES | CAJERO_ROLES)
    filters = {"company": COMPANY, "is_created_using_pos": 1, "docstatus": 1}
    if not (_roles() & {"System Manager", "TorniAlum Admin"}):
        filters["owner"] = frappe.session.user
        filters["pos_profile"] = _user_profile()
    si_fields = [
        "name", "customer", "customer_name", "grand_total", "outstanding_amount",
        "status", "posting_date", "posting_time", "owner", "pos_profile",
        "set_warehouse", "tl_delivery_type", "tl_courier", "tl_tracking_no", "tl_is_cod",
        "tl_coupon_code", "is_return", "return_against",
    ]
    if _has_field("Sales Invoice", "tl_shipping_address"):
        si_fields.append("tl_shipping_address")
    rows = frappe.get_all(
        "Sales Invoice",
        filters=filters,
        fields=si_fields,
        order_by="creation desc",
        limit_page_length=cint(limit),
    )
    for r in rows:
        r["posting_date"] = str(r.posting_date)
        r["posting_time"] = str(r.posting_time)
        r["grand_total"] = flt(r["grand_total"])
        r["outstanding_amount"] = flt(r["outstanding_amount"])
        r["items"] = frappe.get_all(
            "Sales Invoice Item",
            filters={"parent": r.name},
            fields=["item_code", "item_name", "qty", "uom", "rate", "amount", "warehouse"],
        )
        r["payments"] = frappe.get_all(
            "Sales Invoice Payment",
            filters={"parent": r.name},
            fields=["mode_of_payment", "amount", "reference_no", "account"],
        )
    return rows


@frappe.whitelist()
def collect_balance(data):
    _require(ADMIN_ROLES | CAJERO_ROLES)
    data = _as_dict(data)
    inv_name = data.get("invoice")
    inv = _get_doc("Sales Invoice", inv_name)
    if inv.docstatus != 1:
        frappe.throw("La factura no está enviada.")
    if not (_roles() & {"System Manager", "TorniAlum Admin"}):
        if inv.owner != frappe.session.user:
            frappe.throw("No puede cobrar esta factura.")
    outstanding = flt(inv.outstanding_amount)
    raw_amount = data.get("amount")
    amount = _positive(raw_amount if raw_amount not in (None, "") else outstanding, "El monto a cobrar")
    if amount > outstanding + 0.01:
        frappe.throw("Monto inválido. Saldo pendiente: %.2f" % outstanding)
    mode = data.get("mode_of_payment") or "Efectivo"
    if mode not in PAYMENT_MODES or mode == "Contra entrega":
        frappe.throw("Método de pago no válido.")
    account = _mode_account(mode) or ACCOUNT_CASH
    pe = _new_doc("Payment Entry")
    pe.payment_type = "Receive"
    pe.party_type = "Customer"
    pe.party = inv.customer
    pe.company = COMPANY
    pe.posting_date = nowdate()
    pe.posting_time = nowtime()
    pe.paid_from = ACCOUNT_RECEIVABLE
    pe.paid_to = account
    pe.paid_amount = amount
    pe.received_amount = amount
    pe.mode_of_payment = mode
    pe.reference_no = data.get("reference") or inv.name
    pe.reference_date = nowdate()
    pe.party_account = ACCOUNT_RECEIVABLE
    pe.party_account_currency = CURRENCY
    pe.append("references", {
        "reference_doctype": "Sales Invoice",
        "reference_name": inv.name,
        "allocated_amount": amount,
    })
    pe.run_method("set_missing_values")
    pe.insert()
    pe.submit()
    inv.reload()
    return {"payment_entry": pe.name, "invoice": inv.name, "status": inv.status, "outstanding_amount": flt(inv.outstanding_amount)}


# ---------------------------------------------------------------------------
# Devoluciones
# ---------------------------------------------------------------------------
@frappe.whitelist()
def create_return(data):
    _require(ADMIN_ROLES | CAJERO_ROLES)
    data = _as_dict(data)
    orig_name = data.get("invoice")
    orig = _get_doc("Sales Invoice", orig_name)
    if orig.docstatus != 1:
        frappe.throw("La factura original debe estar enviada.")
    return_items = data.get("items") or []
    if not return_items:
        frappe.throw("Seleccione productos a devolver.")
    resolution = data.get("resolution") or "efectivo"  # efectivo / cambio
    if resolution not in ("efectivo", "cambio"):
        frappe.throw("Resolución de devolución no válida.")
    if not isinstance(return_items, list):
        frappe.throw("Seleccione productos a devolver.")
    # Validate returned quantities against original minus previous returns
    sold = defaultdict(float)
    for r in orig.items:
        sold[r.item_code] += flt(r.stock_qty) if r.stock_qty else flt(r.qty) * flt(r.conversion_factor or 1)
    prev = {}
    for row in frappe.db.sql(
        """SELECT sii.item_code, SUM(ABS(sii.stock_qty)) AS qty
           FROM `tabSales Invoice Item` sii
           JOIN `tabSales Invoice` si ON si.name = sii.parent
           WHERE si.is_return = 1 AND si.return_against = %s AND si.docstatus = 1
           GROUP BY sii.item_code""",
        (orig.name,),
        as_dict=True,
    ):
        prev[row.item_code] = flt(row.qty)
    requested = defaultdict(float)
    for line in return_items:
        if not isinstance(line, dict) or not line.get("item_code"):
            frappe.throw("Hay una línea de devolución no válida.")
        code = line.get("item_code")
        qty = _positive(line.get("qty"), "La cantidad a devolver de %s" % code)
        item, uom, factor = _uom_factor(code, line.get("uom") or "Unidad")
        requested[code] += qty * factor
    for code, qty in requested.items():
        available = sold.get(code, 0) - prev.get(code, 0)
        if qty > available + 1e-6:
            frappe.throw("Cantidad a devolver mayor a la vendida para %s (disponible: %s)." % (code, available))
    # Create return invoice
    ret = _new_doc("Sales Invoice")
    ret.company = COMPANY
    ret.customer = orig.customer
    ret.posting_date = nowdate()
    ret.posting_time = nowtime()
    ret.set_posting_time = 1
    ret.currency = CURRENCY
    ret.conversion_rate = 1
    ret.price_list_currency = CURRENCY
    ret.plc_conversion_rate = 1
    ret.selling_price_list = orig.selling_price_list or "Minorista"
    ret.is_return = 1
    ret.return_against = orig.name
    ret.update_stock = 1
    ret.set_warehouse = orig.set_warehouse or "Tienda - T"
    ret.ignore_pricing_rule = 1
    for line in return_items:
        code = line.get("item_code")
        qty = _positive(line.get("qty"), "La cantidad a devolver de %s" % code)
        item, uom, factor = _uom_factor(code, line.get("uom") or "Unidad")
        orig_item = None
        for r in orig.items:
            if r.item_code == code:
                orig_item = r
                break
        rate = flt(orig_item.rate) if orig_item else _item_price_or_fallback(code, ret.selling_price_list, uom, factor)
        if orig_item and flt(orig_item.conversion_factor) and abs(flt(orig_item.conversion_factor) - factor) > 1e-6:
            # Convert original per-uom rate to requested presentation if different
            rate = flt(orig_item.rate) * factor / flt(orig_item.conversion_factor)
        ret.append("items", {
            "item_code": code,
            "item_name": item.item_name,
            "qty": -abs(qty),
            "uom": uom,
            "stock_uom": item.stock_uom,
            "conversion_factor": factor,
            "rate": rate,
            "price_list_rate": rate,
            "warehouse": orig.set_warehouse or "Tienda - T",
            "cost_center": COST_CENTER,
        })
    ret.flags.ignore_permissions = True
    ret.insert()
    ret.submit()
    ret_total = abs(flt(ret.grand_total))
    result = {
        "return_invoice": ret.name,
        "return_total": ret_total,
        "customer": orig.customer,
        "customer_name": orig.customer_name,
    }
    if resolution == "efectivo":
        # Refund via Payment Entry against the credit note (negative allocation)
        mode = data.get("refund_mode") or data.get("difference_mode") or "Efectivo"
        if mode not in PAYMENT_MODES:
            mode = "Efectivo"
        pe = _new_doc("Payment Entry")
        pe.payment_type = "Pay"
        pe.party_type = "Customer"
        pe.party = orig.customer
        pe.company = COMPANY
        pe.posting_date = nowdate()
        pe.posting_time = nowtime()
        pe.paid_from = _mode_account(mode) or ACCOUNT_CASH
        pe.paid_to = ACCOUNT_RECEIVABLE
        pe.paid_amount = ret_total
        pe.received_amount = ret_total
        pe.mode_of_payment = mode
        pe.reference_no = ret.name
        pe.reference_date = nowdate()
        pe.party_account = ACCOUNT_RECEIVABLE
        pe.party_account_currency = CURRENCY
        pe.append("references", {
            "reference_doctype": "Sales Invoice",
            "reference_name": ret.name,
            "allocated_amount": -ret_total,
            "outstanding_amount": -ret_total,
        })
        pe.run_method("set_missing_values")
        pe.insert()
        pe.submit()
        result["refund_payment_entry"] = pe.name
        result["resolution"] = "efectivo"
        result["difference"] = -ret_total
        result["difference_direction"] = "devolver"
    elif resolution == "cambio":
        new_items = data.get("new_items") or []
        if not new_items:
            frappe.throw("Agregue los productos nuevos para el cambio.")
        new_inv = _create_exchange_sale(orig, new_items, data)
        new_total = new_inv["grand_total"]
        diff = flt(new_total) - ret_total
        mode = data.get("difference_mode") or data.get("refund_mode") or "Efectivo"
        if mode not in PAYMENT_MODES:
            mode = "Efectivo"
        result["exchange_invoice"] = new_inv["name"]
        result["exchange_total"] = new_total
        result["difference"] = diff
        if diff > 0.005:
            pe = _exchange_payment_entry(orig, new_inv["name"], new_total, ret.name, ret_total, mode, "Receive", diff)
            result["difference_direction"] = "cobrar"
            result["difference_payment_entry"] = pe
        elif diff < -0.005:
            pe = _exchange_payment_entry(orig, new_inv["name"], new_total, ret.name, ret_total, mode, "Pay", abs(diff))
            result["difference_direction"] = "devolver"
            result["difference_payment_entry"] = pe
        else:
            # Exact exchange: settle both documents with two zero-net PEs
            pe1 = _exchange_payment_entry(orig, new_inv["name"], new_total, None, 0, mode, "Receive", new_total)
            pe2 = _exchange_payment_entry(orig, None, 0, ret.name, ret_total, mode, "Pay", ret_total)
            result["difference_direction"] = "igual"
            result["difference_payment_entry"] = pe1
            result["refund_payment_entry"] = pe2
        result["resolution"] = "cambio"
    _notify_inventory_change("return")
    return result


def _exchange_payment_entry(orig, new_inv_name, new_total, ret_name, ret_total, mode, payment_type, amount):
    account = _mode_account(mode) or ACCOUNT_CASH
    pe = _new_doc("Payment Entry")
    pe.payment_type = payment_type
    pe.party_type = "Customer"
    pe.party = orig.customer
    pe.company = COMPANY
    pe.posting_date = nowdate()
    pe.posting_time = nowtime()
    if payment_type == "Receive":
        pe.paid_from = ACCOUNT_RECEIVABLE
        pe.paid_to = account
    else:
        pe.paid_from = account
        pe.paid_to = ACCOUNT_RECEIVABLE
    pe.paid_amount = flt(amount)
    pe.received_amount = flt(amount)
    pe.mode_of_payment = mode
    pe.reference_no = new_inv_name or ret_name or orig.name
    pe.reference_date = nowdate()
    pe.party_account = ACCOUNT_RECEIVABLE
    pe.party_account_currency = CURRENCY
    if new_inv_name:
        pe.append("references", {
            "reference_doctype": "Sales Invoice",
            "reference_name": new_inv_name,
            "allocated_amount": flt(new_total),
            "outstanding_amount": flt(new_total),
        })
    if ret_name:
        pe.append("references", {
            "reference_doctype": "Sales Invoice",
            "reference_name": ret_name,
            "allocated_amount": -flt(ret_total),
            "outstanding_amount": -flt(ret_total),
        })
    pe.run_method("set_missing_values")
    pe.insert()
    pe.submit()
    return pe.name


def _create_exchange_sale(orig, new_items, data):
    profile = orig.pos_profile or "POS Tienda"
    warehouse = orig.set_warehouse or _warehouse_for_profile(profile)
    customer = orig.customer
    cust = _get_doc("Customer", customer)
    price_list = orig.selling_price_list or (cust.default_price_list if cust.default_price_list in PRICE_LISTS else "Minorista")
    inv = _new_doc("Sales Invoice")
    inv.company = COMPANY
    inv.customer = customer
    inv.posting_date = nowdate()
    inv.posting_time = nowtime()
    inv.set_posting_time = 1
    inv.due_date = nowdate()
    inv.currency = CURRENCY
    inv.conversion_rate = 1
    inv.price_list_currency = CURRENCY
    inv.plc_conversion_rate = 1
    inv.selling_price_list = price_list
    inv.set_warehouse = warehouse
    inv.update_stock = 1
    inv.is_pos = 0
    inv.is_created_using_pos = 0
    inv.ignore_pricing_rule = 1
    inv.tl_delivery_type = "Mostrador"
    if not isinstance(new_items, list):
        frappe.throw("Agregue productos válidos para el cambio.")
    for line in new_items:
        if not isinstance(line, dict) or not line.get("item_code"):
            frappe.throw("Hay una línea de cambio no válida.")
        code = line.get("item_code")
        item, uom, factor = _uom_factor(code, line.get("uom") or "Unidad")
        qty = _positive(line.get("qty"), "La cantidad de %s" % code)
        if _is_admin():
            raw_rate = line.get("rate")
            rate_value = raw_rate if raw_rate not in (None, "") else _item_price_or_fallback(code, price_list, uom, factor)
            rate = _non_negative(rate_value, "El precio de %s" % code)
        else:
            rate = _non_negative(_item_price_or_fallback(code, price_list, uom, factor), "El precio de %s" % code)
        inv.append("items", {
            "item_code": code,
            "item_name": item.item_name,
            "qty": qty,
            "uom": uom,
            "stock_uom": item.stock_uom,
            "conversion_factor": factor,
            "rate": rate,
            "price_list_rate": rate,
            "warehouse": warehouse,
            "cost_center": COST_CENTER,
        })
    if not inv.items:
        frappe.throw("Agregue productos válidos para el cambio.")
    inv.flags.ignore_permissions = True
    inv.run_method("set_missing_values")
    inv.calculate_taxes_and_totals()
    inv.insert()
    inv.submit()
    return {"name": inv.name, "grand_total": flt(inv.grand_total), "outstanding_amount": flt(inv.outstanding_amount)}


# ---------------------------------------------------------------------------
# Cotizaciones
# ---------------------------------------------------------------------------
@frappe.whitelist()
def create_quotation(data):
    _require(ADMIN_ROLES | CAJERO_ROLES)
    data = _as_dict(data)
    profile = _profile_for_request(data)
    warehouse = _warehouse_for_profile(profile)
    customer = data.get("customer") or "MIN-0001"
    if not frappe.db.exists("Customer", customer):
        frappe.throw("Cliente no encontrado.")
    cust = _get_doc("Customer", customer)
    price_list = cust.default_price_list if cust.default_price_list in PRICE_LISTS else "Minorista"
    items = data.get("items") or []
    if not isinstance(items, list) or not items:
        frappe.throw("Agregue productos a la cotización.")
    valid_till = data.get("valid_till") or add_days(nowdate(), 7)
    try:
        valid_till_date = getdate(valid_till)
    except Exception:
        frappe.throw("Fecha de validez no válida.")
    if valid_till_date < getdate(nowdate()):
        frappe.throw("La fecha de validez no puede ser anterior a hoy.")
    quote = _new_doc("Quotation")
    quote.naming_series = "SAL-QTN-.YYYY.-"
    quote.quotation_to = "Customer"
    quote.party_name = customer
    quote.customer_name = cust.customer_name
    quote.company = COMPANY
    quote.transaction_date = nowdate()
    quote.valid_till = valid_till_date
    quote.order_type = "Sales"
    quote.currency = CURRENCY
    quote.conversion_rate = 1
    quote.selling_price_list = price_list
    quote.price_list_currency = CURRENCY
    quote.plc_conversion_rate = 1
    quote.ignore_pricing_rule = 1
    quote.terms = (data.get("notes") or "").strip()
    for line in items:
        if not isinstance(line, dict):
            frappe.throw("Hay una línea de cotización no válida.")
        code = line.get("item_code") or line.get("code")
        if not code:
            continue
        item, uom, factor = _uom_factor(code, line.get("uom") or "Unidad")
        qty = _positive(line.get("qty"), "La cantidad de %s" % code)
        if _is_admin():
            raw_rate = line.get("rate")
            rate_value = raw_rate if raw_rate not in (None, "") else _item_price_or_fallback(code, price_list, uom, factor)
            rate = _non_negative(rate_value, "El precio de %s" % code)
        else:
            rate = _non_negative(_item_price_or_fallback(code, price_list, uom, factor), "El precio de %s" % code)
        quote.append("items", {
            "item_code": code,
            "item_name": item.item_name,
            "qty": qty,
            "uom": uom,
            "stock_uom": item.stock_uom,
            "conversion_factor": factor,
            "rate": rate,
            "price_list_rate": rate,
            "warehouse": warehouse,
        })
    if not quote.items:
        frappe.throw("Agregue productos válidos a la cotización.")
    coupon = data.get("coupon_code") or ""
    discount_pct = _percentage(data.get("discount_percentage") or 0, "El descuento")
    if coupon:
        cpct = _get_coupon_percent(coupon)
        if not cpct:
            frappe.throw("Cupón no válido o vencido: %s" % coupon)
        discount_pct = _percentage(cpct, "El descuento del cupón")
    quote.run_method("set_missing_values")
    if discount_pct > 0:
        quote.additional_discount_percentage = discount_pct
        quote.apply_discount_on = "Grand Total"
    quote.calculate_taxes_and_totals()
    quote.insert()
    quote.submit()
    return {
        "name": quote.name,
        "grand_total": flt(quote.grand_total),
        "valid_till": str(quote.valid_till),
        "customer": customer,
        "customer_name": cust.customer_name,
        "status": quote.status,
    }


@frappe.whitelist()
def get_quotations(limit=30):
    _require(ADMIN_ROLES | CAJERO_ROLES)
    filters = {"company": COMPANY}
    if not (_roles() & {"System Manager", "TorniAlum Admin"}):
        filters["owner"] = frappe.session.user
    rows = frappe.get_all(
        "Quotation",
        filters=filters,
        fields=["name", "party_name", "customer_name", "transaction_date", "valid_till", "grand_total", "status", "docstatus"],
        order_by="creation desc",
        limit_page_length=cint(limit),
    )
    for row in rows:
        row["customer"] = row.party_name
        row["transaction_date"] = str(row.transaction_date) if row.transaction_date else ""
        row["valid_till"] = str(row.valid_till) if row.valid_till else ""
        row["grand_total"] = flt(row.grand_total)
    return rows


# ---------------------------------------------------------------------------
# Reservas / apartados
# ---------------------------------------------------------------------------
@frappe.whitelist()
def get_reservation_form_data():
    _require(ADMIN_ROLES | CAJERO_ROLES)
    return {
        "customers": get_customers(),
        "items": _catalog_rows(include_zero=False),
        "warehouses": WAREHOUSES,
        "payment_modes": _payment_methods(),
    }


@frappe.whitelist()
def create_reservation(data):
    _require(ADMIN_ROLES | CAJERO_ROLES)
    data = _as_dict(data)
    profile = _profile_for_request(data)
    warehouse = _warehouse_for_profile(profile)
    _expire_reservations()
    customer = data.get("customer") or "MIN-0001"
    items = data.get("items") or []
    if not isinstance(items, list) or not items:
        frappe.throw("Agregue productos a la reserva.")
    cust = _get_doc("Customer", customer)
    price_list = cust.default_price_list if cust.default_price_list in PRICE_LISTS else "Minorista"
    pickup_date = data.get("pickup_date") or nowdate()
    deadline = data.get("deadline") or pickup_date
    try:
        pickup_date_value = getdate(pickup_date)
    except Exception:
        frappe.throw("Fecha de retiro no válida.")
    if pickup_date_value < getdate(nowdate()):
        frappe.throw("La fecha de retiro no puede ser anterior a hoy.")
    try:
        deadline_value = getdate(deadline)
    except Exception:
        frappe.throw("Fecha límite no válida.")
    if deadline_value < pickup_date_value:
        frappe.throw("La fecha límite no puede ser anterior a la fecha de retiro.")
    pickup_date = str(pickup_date_value)
    deadline = str(deadline_value)
    advance = _non_negative(data.get("advance"), "El anticipo")
    advance_mode = data.get("advance_mode") or "Efectivo"
    so = _new_doc("Sales Order")
    so.company = COMPANY
    so.customer = customer
    so.transaction_date = nowdate()
    so.delivery_date = pickup_date
    so.currency = CURRENCY
    so.conversion_rate = 1
    so.selling_price_list = price_list
    so.set_warehouse = warehouse
    so.reserve_stock = 1
    so.ignore_pricing_rule = 1
    so.tl_is_reservation = 1
    so.tl_reservation_deadline = deadline
    so.tl_reservation_advance = advance
    so.tl_reservation_notes = data.get("notes") or ""
    so.tl_reservation_status = "Activa"
    so.tl_pos_profile = profile
    total_est = 0.0
    need = defaultdict(float)
    for line in items:
        if not isinstance(line, dict) or not line.get("item_code"):
            frappe.throw("Hay una línea de reserva no válida.")
        code = line.get("item_code")
        item, uom, factor = _uom_factor(code, line.get("uom") or "Unidad")
        qty = _positive(line.get("qty"), "La cantidad de %s" % code)
        if _is_admin():
            raw_rate = line.get("rate")
            rate_value = raw_rate if raw_rate not in (None, "") else _item_price_or_fallback(code, price_list, uom, factor)
            rate = _non_negative(rate_value, "El precio de %s" % code)
        else:
            rate = _non_negative(_item_price_or_fallback(code, price_list, uom, factor), "El precio de %s" % code)
        total_est += qty * rate
        need[code] += qty * factor
        so.append("items", {
            "item_code": code,
            "item_name": item.item_name,
            "qty": qty,
            "uom": uom,
            "stock_uom": item.stock_uom,
            "conversion_factor": factor,
            "rate": rate,
            "warehouse": warehouse,
            "delivery_date": pickup_date,
        })
    if not so.items:
        frappe.throw("Agregue productos válidos a la reserva.")
    if advance > total_est + 0.01:
        frappe.throw("El anticipo no puede superar el total de la reserva.")
    for code, qty_base in need.items():
        bin_row = frappe.db.get_value(
            "Bin", {"item_code": code, "warehouse": warehouse}, ["actual_qty", "reserved_qty"], as_dict=True
        ) or {}
        actual = flt(bin_row.get("actual_qty"))
        reserved = flt(bin_row.get("reserved_qty"))
        available = max(0.0, actual - reserved)
        if qty_base > available + 1e-6:
            frappe.throw(
                "Stock insuficiente para reservar %s en %s. Disponible: %s (físico: %s, reservado: %s)."
                % (code, warehouse, available, actual, reserved)
            )
    so.insert()
    so.submit()
    pe_name = None
    if advance > 0:
        mode = advance_mode if advance_mode in PAYMENT_MODES else "Efectivo"
        account = _mode_account(mode) or ACCOUNT_CASH
        pe = _new_doc("Payment Entry")
        pe.payment_type = "Receive"
        pe.party_type = "Customer"
        pe.party = customer
        pe.company = COMPANY
        pe.posting_date = nowdate()
        pe.posting_time = nowtime()
        pe.paid_from = ACCOUNT_RECEIVABLE
        pe.paid_to = account
        pe.paid_amount = advance
        pe.received_amount = advance
        pe.mode_of_payment = mode
        pe.reference_no = data.get("advance_reference") or so.name
        pe.reference_date = nowdate()
        pe.party_account = ACCOUNT_RECEIVABLE
        pe.party_account_currency = CURRENCY
        pe.append("references", {
            "reference_doctype": "Sales Order",
            "reference_name": so.name,
            "allocated_amount": advance,
        })
        pe.run_method("set_missing_values")
        pe.insert()
        pe.submit()
        pe_name = pe.name
    _notify_inventory_change("reservation")
    return {"name": so.name, "grand_total": flt(so.grand_total), "advance": advance, "payment_entry": pe_name, "status": "Activa"}


@frappe.whitelist()
def get_reservations():
    _require(ADMIN_ROLES | CAJERO_ROLES)
    _expire_reservations()
    rows = []
    today = getdate(nowdate())
    for so in frappe.get_all(
        "Sales Order",
        filters={"company": COMPANY, "tl_is_reservation": 1},
        fields=["name", "customer", "customer_name", "transaction_date", "delivery_date", "grand_total", "advance_paid", "status", "docstatus", "tl_reservation_deadline", "tl_reservation_status", "tl_reservation_advance", "tl_reservation_notes", "tl_pos_profile", "set_warehouse"],
        order_by="creation desc",
    ):
        deadline = getdate(so.tl_reservation_deadline) if so.tl_reservation_deadline else None
        status = so.tl_reservation_status or "Activa"
        adv_amount = flt(so.tl_reservation_advance) or flt(so.advance_paid)
        if status == "Activa" and so.docstatus == 1 and deadline and deadline < today:
            if adv_amount <= 0:
                # auto release / cancel reservation without advance
                try:
                    d = _get_doc("Sales Order", so.name)
                    d.cancel()
                    d.db_set("tl_reservation_status", "Vencida")
                    status = "Vencida"
                    so.status = "Cancelled"
                    so.docstatus = 2
                except Exception:
                    status = "Vencida"
            else:
                status = "Pendiente con anticipo"
        rows.append({
            "name": so.name,
            "customer": so.customer,
            "customer_name": so.customer_name,
            "transaction_date": str(so.transaction_date),
            "pickup_date": str(so.delivery_date) if so.delivery_date else "",
            "deadline": str(so.tl_reservation_deadline) if so.tl_reservation_deadline else "",
            "grand_total": flt(so.grand_total),
            "advance": adv_amount,
            "balance": flt(so.grand_total) - adv_amount,
            "status": status,
            "docstatus": so.docstatus,
            "notes": so.tl_reservation_notes or "",
            "pos_profile": so.tl_pos_profile or ("POS Norte" if so.set_warehouse == "Tienda norte - T" else "POS Tienda"),
            "warehouse": so.set_warehouse,
            "items": frappe.get_all("Sales Order Item", filters={"parent": so.name}, fields=["item_code", "item_name", "qty", "uom", "rate", "warehouse"]),
        })
    return rows


@frappe.whitelist()
def pickup_reservation(data):
    _require(ADMIN_ROLES | CAJERO_ROLES)
    data = _as_dict(data)
    so = _get_doc("Sales Order", data.get("name"))
    if so.docstatus != 1:
        frappe.throw("La reserva no está activa.")
    profile = so.tl_pos_profile or data.get("pos_profile") or _user_profile()
    warehouse = so.set_warehouse or _warehouse_for_profile(profile)
    cust = _get_doc("Customer", so.customer)
    price_list = so.selling_price_list or (cust.default_price_list if cust.default_price_list in PRICE_LISTS else "Minorista")
    inv = _new_doc("Sales Invoice")
    inv.company = COMPANY
    inv.customer = so.customer
    inv.posting_date = nowdate()
    inv.posting_time = nowtime()
    inv.set_posting_time = 1
    inv.due_date = nowdate()
    inv.currency = CURRENCY
    inv.conversion_rate = 1
    inv.price_list_currency = CURRENCY
    inv.plc_conversion_rate = 1
    inv.selling_price_list = price_list
    inv.set_warehouse = warehouse
    inv.update_stock = 1
    inv.is_pos = 0
    inv.is_created_using_pos = 0
    inv.allocate_advances_automatically = 0
    inv.ignore_pricing_rule = 1
    inv.tl_delivery_type = "Mostrador"
    for line in so.items:
        inv.append("items", {
            "item_code": line.item_code,
            "item_name": line.item_name,
            "qty": line.qty,
            "uom": line.uom,
            "stock_uom": line.stock_uom,
            "conversion_factor": line.conversion_factor,
            "rate": line.rate,
            "price_list_rate": line.rate,
            "warehouse": warehouse,
            "cost_center": COST_CENTER,
            "sales_order": so.name,
            "so_detail": line.name,
        })
    inv.run_method("set_missing_values")
    inv.calculate_taxes_and_totals()
    # Apply existing customer advance (unallocated Payment Entry or against SO)
    try:
        inv.set_advances()
    except Exception:
        pass
    inv.calculate_taxes_and_totals()
    inv.insert()
    inv.submit()
    inv.reload()
    # Collect balance with Payment Entry(s)
    outstanding = flt(inv.outstanding_amount)
    payments = data.get("payments") or []
    if not isinstance(payments, list):
        frappe.throw("Los datos de pago no son válidos.")
    total_paid = 0.0
    for p in payments:
        if not isinstance(p, dict):
            frappe.throw("Los datos de pago no son válidos.")
        total_paid += _non_negative(p.get("amount"), "El monto recibido")
    if outstanding > 0.01 and total_paid + 0.01 < outstanding:
        frappe.throw("Debe cobrar el saldo pendiente de la reserva: %.2f" % outstanding)
    if total_paid > outstanding + 0.01:
        frappe.throw("El monto recibido supera el saldo pendiente: %.2f" % outstanding)
    pending = outstanding
    payment_entries = []
    for p in payments:
        amt = _non_negative(p.get("amount"), "El monto recibido")
        if amt <= 0:
            continue
        amt = min(amt, pending)
        if amt <= 0:
            break
        mode = p.get("mode_of_payment") or "Efectivo"
        if mode not in PAYMENT_MODES or mode == "Contra entrega":
            frappe.throw("Método de pago no válido.")
        pe = _new_doc("Payment Entry")
        pe.payment_type = "Receive"
        pe.party_type = "Customer"
        pe.party = so.customer
        pe.company = COMPANY
        pe.posting_date = nowdate()
        pe.posting_time = nowtime()
        pe.paid_from = ACCOUNT_RECEIVABLE
        pe.paid_to = _mode_account(mode) or ACCOUNT_CASH
        pe.paid_amount = amt
        pe.received_amount = amt
        pe.mode_of_payment = mode
        pe.reference_no = p.get("reference_no") or inv.name
        pe.reference_date = nowdate()
        pe.party_account = ACCOUNT_RECEIVABLE
        pe.party_account_currency = CURRENCY
        pe.append("references", {
            "reference_doctype": "Sales Invoice",
            "reference_name": inv.name,
            "allocated_amount": amt,
        })
        pe.run_method("set_missing_values")
        pe.insert()
        pe.submit()
        payment_entries.append(pe.name)
        pending -= amt
    # Mark reservation as retirada; cancel SO to release reservation
    try:
        so.reload()
        if so.docstatus == 1:
            so.cancel()
        so.db_set("tl_reservation_status", "Retirada")
    except Exception:
        frappe.db.set_value("Sales Order", so.name, "tl_reservation_status", "Retirada")
    inv.reload()
    _notify_inventory_change("reservation_pickup")
    return {
        "invoice": inv.name,
        "grand_total": flt(inv.grand_total),
        "paid_amount": flt(inv.paid_amount),
        "outstanding_amount": flt(inv.outstanding_amount),
        "status": inv.status,
        "reservation": so.name,
        "payment_entries": payment_entries,
    }


@frappe.whitelist()
def cancel_reservation(data):
    _require(ADMIN_ROLES)
    data = _as_dict(data)
    so = _get_doc("Sales Order", data.get("name"))
    adv = flt(so.tl_reservation_advance)
    if adv > 0 and not data.get("action"):
        frappe.throw("La reserva tiene anticipo. Indique si desea devolver, conservar o aplicar el anticipo.")
    return _resolve_reservation(so, data.get("action") or "conservar", data.get("mode_of_payment") or "Efectivo")


@frappe.whitelist()
def resolve_reservation_advance(data):
    _require(ADMIN_ROLES)
    data = _as_dict(data)
    so = _get_doc("Sales Order", data.get("name"))
    action = (data.get("action") or "").strip().lower()
    if action not in ("devolver", "conservar", "aplicar"):
        frappe.throw("Acción no válida. Use devolver, conservar o aplicar.")
    return _resolve_reservation(so, action, data.get("mode_of_payment") or "Efectivo")


def _resolve_reservation(so, action, mode):
    adv = flt(so.tl_reservation_advance)
    if mode not in PAYMENT_MODES:
        mode = "Efectivo"
    if so.docstatus == 1:
        so.cancel()
    payment_entry = None
    if action == "devolver":
        if adv > 0:
            pe = _new_doc("Payment Entry")
            pe.payment_type = "Pay"
            pe.party_type = "Customer"
            pe.party = so.customer
            pe.company = COMPANY
            pe.posting_date = nowdate()
            pe.posting_time = nowtime()
            pe.paid_from = _mode_account(mode) or ACCOUNT_CASH
            pe.paid_to = ACCOUNT_RECEIVABLE
            pe.paid_amount = adv
            pe.received_amount = adv
            pe.mode_of_payment = mode
            pe.reference_no = so.name
            pe.reference_date = nowdate()
            pe.party_account = ACCOUNT_RECEIVABLE
            pe.party_account_currency = CURRENCY
            pe.run_method("set_missing_values")
            pe.insert()
            pe.submit()
            payment_entry = pe.name
        status = "Cancelada - anticipo devuelto"
    elif action == "aplicar":
        status = "Cancelada - anticipo disponible"
    else:
        status = "Cancelada - anticipo retenido"
    so.db_set("tl_reservation_status", status)
    _notify_inventory_change("reservation_cancel")
    return {"name": so.name, "status": status, "action": action, "payment_entry": payment_entry}


# ---------------------------------------------------------------------------
# Finanzas / reportes
# ---------------------------------------------------------------------------
def _gl_balance(account):
    val = frappe.db.sql(
        """SELECT COALESCE(SUM(debit) - SUM(credit), 0) FROM `tabGL Entry`
           WHERE account=%s AND company=%s AND IFNULL(is_cancelled,0)=0""",
        (account, COMPANY),
    )
    return flt(val[0][0]) if val else 0


@frappe.whitelist()
def get_finance():
    _require(ADMIN_ROLES)
    accounts = [
        ("Caja General", ACCOUNT_CASH),
        ("Cuenta Corriente", ACCOUNT_BANK),
        ("Tarjetas por Cobrar", ACCOUNT_CARD),
    ]
    balances = [{"label": l, "account": a, "balance": _gl_balance(a)} for l, a in accounts]
    sales_total = frappe.db.sql(
        """SELECT COALESCE(SUM(grand_total),0) FROM `tabSales Invoice`
           WHERE company=%s AND docstatus=1 AND IFNULL(is_return,0)=0""",
        (COMPANY,),
    )[0][0]
    returns_total = frappe.db.sql(
        """SELECT COALESCE(SUM(grand_total),0) FROM `tabSales Invoice`
           WHERE company=%s AND docstatus=1 AND IFNULL(is_return,0)=1""",
        (COMPANY,),
    )[0][0]
    purchases_total = frappe.db.sql(
        """SELECT COALESCE(SUM(grand_total),0) FROM `tabPurchase Invoice`
           WHERE company=%s AND docstatus=1""",
        (COMPANY,),
    )[0][0]
    receivables = frappe.db.sql(
        """SELECT COALESCE(SUM(outstanding_amount),0) FROM `tabSales Invoice`
           WHERE company=%s AND docstatus=1 AND outstanding_amount > 0""",
        (COMPANY,),
    )[0][0]
    payables = frappe.db.sql(
        """SELECT COALESCE(SUM(outstanding_amount),0) FROM `tabPurchase Invoice`
           WHERE company=%s AND docstatus=1 AND outstanding_amount > 0""",
        (COMPANY,),
    )[0][0]
    movements = frappe.get_all(
        "Payment Entry",
        filters={"company": COMPANY, "docstatus": 1},
        fields=["name", "payment_type", "party_type", "party", "paid_amount", "posting_date", "mode_of_payment", "reference_no"],
        order_by="creation desc",
        limit_page_length=30,
    )
    for m in movements:
        m["posting_date"] = str(m["posting_date"])
        m["paid_amount"] = flt(m["paid_amount"])
    inv_val = frappe.db.sql(
        """SELECT COALESCE(SUM(actual_qty * valuation_rate),0) FROM `tabBin`
           WHERE warehouse IN ('Tienda - T', 'Tienda norte - T')""",
    )[0][0]
    return {
        "balances": balances,
        "sales_total": flt(sales_total) - abs(flt(returns_total)),
        "purchases_total": flt(purchases_total),
        "inventory_value": flt(inv_val),
        "receivables": flt(receivables),
        "payables": flt(payables),
        "movements": movements,
    }


@frappe.whitelist()
def get_admin_reports():
    _require(ADMIN_ROLES)
    today = nowdate()
    year_start = today[:4] + "-01-01"
    month_start = today[:7] + "-01"
    sales_today = frappe.db.sql(
        "SELECT COALESCE(SUM(grand_total),0) FROM `tabSales Invoice` WHERE company=%s AND docstatus=1 AND posting_date=%s",
        (COMPANY, today),
    )[0][0]
    sales_month = frappe.db.sql(
        "SELECT COALESCE(SUM(grand_total),0) FROM `tabSales Invoice` WHERE company=%s AND docstatus=1 AND posting_date>=%s",
        (COMPANY, month_start),
    )[0][0]
    sales_year = frappe.db.sql(
        "SELECT COALESCE(SUM(grand_total),0) FROM `tabSales Invoice` WHERE company=%s AND docstatus=1 AND posting_date>=%s",
        (COMPANY, year_start),
    )[0][0]
    by_branch = []
    for wh in WAREHOUSES:
        total = frappe.db.sql(
            "SELECT COALESCE(SUM(grand_total),0) FROM `tabSales Invoice` WHERE company=%s AND docstatus=1 AND posting_date>=%s AND set_warehouse=%s",
            (COMPANY, month_start, wh),
        )[0][0]
        by_branch.append({"warehouse": wh, "total": flt(total)})
    # approx profit = net sales - cost of goods sold (items stock_qty * item standard_rate)
    sales_total = frappe.db.sql(
        "SELECT COALESCE(SUM(grand_total),0) FROM `tabSales Invoice` WHERE company=%s AND docstatus=1",
        (COMPANY,),
    )[0][0]
    cogs = frappe.db.sql(
        """SELECT COALESCE(SUM(sii.stock_qty * IFNULL(i.standard_rate,0)),0)
           FROM `tabSales Invoice Item` sii JOIN `tabSales Invoice` si ON si.name=sii.parent
           JOIN `tabItem` i ON i.name=sii.item_code
           WHERE si.company=%s AND si.docstatus=1""",
        (COMPANY,),
    )[0][0]
    top_products = frappe.db.sql(
        """SELECT sii.item_code, sii.item_name, SUM(sii.stock_qty) qty, SUM(sii.amount) total
           FROM `tabSales Invoice Item` sii JOIN `tabSales Invoice` si ON si.name=sii.parent
           WHERE si.company=%s AND si.docstatus=1 AND IFNULL(si.is_return,0)=0
           GROUP BY sii.item_code, sii.item_name ORDER BY total DESC LIMIT 10""",
        (COMPANY,),
        as_dict=True,
    )
    low_rotation = frappe.db.sql(
        """SELECT i.name item_code, i.item_name,
                  COALESCE((SELECT SUM(sii.stock_qty) FROM `tabSales Invoice Item` sii
                            JOIN `tabSales Invoice` si ON si.name=sii.parent
                            WHERE sii.item_code=i.name AND si.company=%s AND si.docstatus=1
                              AND IFNULL(si.is_return,0)=0 AND si.posting_date>=DATE_SUB(CURDATE(), INTERVAL 60 DAY)),0) qty,
                  COALESCE((SELECT SUM(sii.amount) FROM `tabSales Invoice Item` sii
                            JOIN `tabSales Invoice` si ON si.name=sii.parent
                            WHERE sii.item_code=i.name AND si.company=%s AND si.docstatus=1
                              AND IFNULL(si.is_return,0)=0 AND si.posting_date>=DATE_SUB(CURDATE(), INTERVAL 60 DAY)),0) total
           FROM `tabItem` i
           WHERE i.is_sales_item=1 AND i.disabled=0
           ORDER BY qty ASC, i.item_name ASC LIMIT 10""",
        (COMPANY, COMPANY),
        as_dict=True,
    )
    inventory = get_inventory() if (_roles() & BODEGA_ROLES) else []
    # admin has BODEGA_ROLES via System Manager, so okay
    low_stock = []
    out_stock = []
    for it in inventory:
        if it["status"] == "agotado":
            out_stock.append(it)
        elif it["status"] in ("bajo", "reservado"):
            low_stock.append(it)
    recent_purchases = get_recent_purchases(10)
    cod_pending = frappe.get_all(
        "Sales Invoice",
        filters={"company": COMPANY, "docstatus": 1, "is_return": 0, "tl_is_cod": 1, "outstanding_amount": [">", 0]},
        fields=["name", "customer", "customer_name", "grand_total", "outstanding_amount", "posting_date", "tl_courier", "tl_tracking_no"],
        order_by="creation desc",
        limit_page_length=20,
    )
    for c in cod_pending:
        c["posting_date"] = str(c["posting_date"])
        c["grand_total"] = flt(c["grand_total"])
        c["outstanding_amount"] = flt(c["outstanding_amount"])
    opening_cash = 0.0
    for opening_name in frappe.get_all(
        "POS Opening Entry",
        filters={"company": COMPANY, "status": "Open", "docstatus": 1},
        pluck="name",
    ):
        opening_doc = _get_doc("POS Opening Entry", opening_name)
        for row in opening_doc.get("balance_details") or []:
            if row.mode_of_payment == "Efectivo":
                opening_cash += flt(row.opening_amount)
    cash = _gl_balance(ACCOUNT_CASH) + opening_cash
    bank = _gl_balance(ACCOUNT_BANK) + _gl_balance(ACCOUNT_CARD)
    return {
        "sales_today": flt(sales_today),
        "sales_month": flt(sales_month),
        "sales_year": flt(sales_year),
        "by_branch": by_branch,
        "profit_approx": flt(sales_total) - flt(cogs),
        "sales_total": flt(sales_total),
        "cogs": flt(cogs),
        "top_products": [
            {"code": r.item_code, "name": r.item_name, "qty": flt(r.qty), "total": flt(r.total)} for r in top_products
        ],
        "low_rotation": [
            {"code": r.item_code, "name": r.item_name, "qty": flt(r.qty), "total": flt(r.total)} for r in low_rotation
        ],
        "low_stock": [
            {"code": x["code"], "name": x["name"], "stock": x["stock"], "status": x["status"]} for x in low_stock
        ],
        "out_stock": [
            {"code": x["code"], "name": x["name"], "stock": x["stock"], "status": x["status"]} for x in out_stock
        ],
        "recent_purchases": recent_purchases,
        "cod_pending": cod_pending,
        "cash": flt(cash),
        "bank": flt(bank),
    }


@frappe.whitelist()
def get_cashier_reports():
    _require(ADMIN_ROLES | CAJERO_ROLES)
    user = frappe.session.user
    today = nowdate()
    month_start = today[:7] + "-01"
    rows = frappe.get_all(
        "Sales Invoice",
        filters={"company": COMPANY, "docstatus": 1, "is_created_using_pos": 1, "owner": user},
        fields=["name", "posting_date", "customer_name", "grand_total", "outstanding_amount", "status", "set_warehouse"],
        order_by="creation desc",
        limit_page_length=100,
    )
    today_total = sum(flt(r["grand_total"]) for r in rows if str(r["posting_date"]) == today)
    month_total = sum(flt(r["grand_total"]) for r in rows if str(r["posting_date"]) >= month_start)
    for r in rows:
        r["posting_date"] = str(r["posting_date"])
        r["grand_total"] = flt(r["grand_total"])
        r["outstanding_amount"] = flt(r["outstanding_amount"])
    return {"today_total": today_total, "month_total": month_total, "sales": rows}

/* TorniAlum UI - cliente SPA sobre ERPNext */
(function () {
  const api = (method, args) =>
    new Promise((resolve, reject) => {
      frappe.call({
        method: "frappe.tornialum_api." + method,
        args: args || {},
        callback: (r) => {
          if (r && r.exc) reject(r.exc);
          else resolve(r ? r.message : null);
        },
        error: (err) => reject(err),
      });
    });

  const money = (v) => {
    const n = Number(v || 0);
    return "Q " + n.toLocaleString("es-GT", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  };
  const esc = (v) =>
    String(v === null || v === undefined ? "" : v)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  const today = () => frappe.datetime.now_date();
  const COUPON_PCT = { CUPON10: 10, CUPON15: 15 };

  class TorniAlumApp {
    constructor(wrapper) {
      this.wrapper = wrapper;
      this.container = $(wrapper).find(".layout-main-section");
      this.ctx = null;
      this.tab = null;
      this.cache = {};
      this.pos = {
        profile: null,
        warehouse: null,
        cart: [],
        customer: "MIN-0001",
        search: "",
        delivery_type: "Mostrador",
        courier: "Forza",
        tracking_no: "",
        is_cod: false,
        coupon: "",
        discount_pct: 0,
        notes: "",
        payments: {},
      };
      this.root = $('<div class="ta-root"></div>');
      this.container.html(this.root);
      this.load();
    }

    async load() {
      try {
        this.ctx = await api("get_context");
        this.tabs = this.tabsForRole();
        if (!this.tab || !this.tabs.some((t) => t.id === this.tab)) {
          this.tab = this.ctx.role === "cajero" ? "pos" : this.ctx.role === "bodega" ? "recepciones" : "dashboard";
        }
        this.pos.profile = this.ctx.profile || "POS Tienda";
        this.pos.warehouse = this.ctx.warehouses.find((w) => w === "Tienda - T") || this.ctx.warehouses[0];
        if (this.pos.profile === "POS Norte") this.pos.warehouse = "Tienda norte - T";
        if (this.ctx.role === "bodega") this.pos.warehouse = null;
        this.pos.payments = {};
        (this.ctx.payment_modes || []).forEach((m) => (this.pos.payments[m.name] = 0));
        await this.switchTab(this.tab);
      } catch (e) {
        this.root.html('<div class="ta-card"><h2>TorniAlum</h2><p>' + esc(this.errorText(e)) + "</p></div>");
      }
    }

    errorText(e) {
      if (!e) return "Error desconocido";
      if (typeof e === "string") return e;
      if (e.message) return e.message;
      if (e._error_message) return e._error_message;
      return "Ocurrió un error.";
    }

    tabsForRole() {
      if (this.ctx.role === "admin") {
        return [
          { id: "dashboard", label: "Inicio / Reportes" },
          { id: "pos", label: "POS" },
          { id: "compras", label: "Compras" },
          { id: "recepciones", label: "Recepciones" },
          { id: "inventario", label: "Inventario y Traslados" },
          { id: "productos", label: "Productos" },
          { id: "reservas", label: "Reservas" },
          { id: "finanzas", label: "Finanzas" },
        ];
      }
      if (this.ctx.role === "bodega") {
        return [
          { id: "recepciones", label: "Recepciones" },
          { id: "inventario", label: "Inventario y Traslados" },
        ];
      }
      return [
        { id: "pos", label: "POS" },
        { id: "reservas", label: "Reservas" },
        { id: "mis_ventas", label: "Mis ventas" },
      ];
    }

    toast(msg, type = "") {
      let wrap = $(".ta-toast-wrap");
      if (!wrap.length) wrap = $('<div class="ta-toast-wrap"></div>').appendTo("body");
      const t = $('<div class="ta-toast ' + type + '"></div>').text(msg).appendTo(wrap);
      setTimeout(() => t.fadeOut(300, () => t.remove()), 3800);
    }

    async reloadContext() {
      this.ctx = await api("get_context");
      if (!this.pos.profile || !(this.ctx.profiles || []).includes(this.pos.profile)) {
        this.pos.profile = this.ctx.profile || "POS Tienda";
      }
    }

    async switchTab(tab) {
      this.tab = tab;
      this.root.html('<div class="ta-card"><h2>Cargando…</h2></div>');
      try {
        if (tab === "dashboard") await this.loadDashboard();
        else if (tab === "pos") await this.loadPos();
        else if (tab === "compras") await this.loadCompras();
        else if (tab === "recepciones") await this.loadRecepciones();
        else if (tab === "inventario") await this.loadInventario();
        else if (tab === "productos") await this.loadProductos();
        else if (tab === "reservas") await this.loadReservas();
        else if (tab === "finanzas") await this.loadFinanzas();
        else if (tab === "mis_ventas") await this.loadMisVentas();
        this.render();
      } catch (e) {
        this.root.html('<div class="ta-card"><h2>Error</h2><p>' + esc(this.errorText(e)) + '</p><button class="ta-btn" onclick="tornialum.app.switchTab(\'' + tab + '\')">Reintentar</button></div>');
      }
    }

    // ------------------------------------------------------------------
    // Render base
    // ------------------------------------------------------------------
    render() {
      const tabs = (this.tabs || []).map(
        (t) => '<button class="' + (t.id === this.tab ? "active" : "") + '" onclick="tornialum.app.switchTab(\'' + t.id + '\')">' + esc(t.label) + "</button>"
      ).join("");
      const roleLabel = { admin: "Administrador", bodega: "Bodega", cajero: "Cajero" }[this.ctx.role] || this.ctx.role;
      const open = this.ctx.open_entry;
      const cashStatus = open
        ? '<span class="ta-pill ok">Caja abierta · ' + esc(open.name) + "</span>"
        : '<span class="ta-pill warn">Caja cerrada</span>';
      let topActions = "";
      if (["cajero", "admin"].includes(this.ctx.role) && this.tab === "pos") {
        topActions =
          (open
            ? '<button class="ta-btn secondary sm" onclick="tornialum.app.closeCash()">Cerrar caja</button>'
            : '<button class="ta-btn sm" onclick="tornialum.app.openCash()">Abrir caja</button>') +
          ' <button class="ta-btn secondary sm" onclick="tornialum.app.reload()">Actualizar</button>';
      }
      const html = `
        <div class="ta-app">
          <div class="ta-topbar">
            <div class="ta-brand">
              <img class="ta-logo" src="${esc(this.ctx.logo_url)}" alt="TorniAlum" onerror="this.style.display='none'">
              <div>
                <div class="ta-brand-title">TorniAlum</div>
                <div class="ta-brand-sub">Tornillos, Herrajes y Consumibles · ${esc(this.ctx.company)}</div>
              </div>
            </div>
            <div class="ta-userbox">
              ${topActions}
              ${cashStatus}
              ${this.ctx.role === "admin" ? '<a class="ta-btn secondary sm" href="/desk/stock" target="_blank" style="text-decoration:none">ERPNext avanzado</a>' : ""}
              <div class="ta-user"><strong>${esc(this.ctx.full_name || this.ctx.user)}</strong><br>${esc(roleLabel)}</div>
            </div>
          </div>
          <div class="ta-layout">
            <nav class="ta-nav">${tabs}</nav>
            <main class="ta-main" id="ta-main">${this.contentHtml()}</main>
          </div>
        </div>`;
      this.root.html(html);
      this.afterRender();
    }

    afterRender() {
      if (this.tab === "pos") this.bindPosEvents();
      else if (this.tab === "compras") this.bindComprasEvents();
      else if (this.tab === "inventario") this.bindInventarioEvents();
      else if (this.tab === "productos") this.bindProductosEvents();
      else if (this.tab === "reservas") this.bindReservasEvents();
      else if (this.tab === "recepciones") this.bindRecepcionesEvents();
      else if (this.tab === "dashboard") this.bindDashboardEvents();
      else if (this.tab === "finanzas") this.bindFinanzasEvents();
    }

    contentHtml() {
      switch (this.tab) {
        case "dashboard": return this.dashboardHtml();
        case "pos": return this.posHtml();
        case "compras": return this.comprasHtml();
        case "recepciones": return this.recepcionesHtml();
        case "inventario": return this.inventarioHtml();
        case "productos": return this.productosHtml();
        case "reservas": return this.reservasHtml();
        case "finanzas": return this.finanzasHtml();
        case "mis_ventas": return this.misVentasHtml();
        default: return "";
      }
    }

    // ------------------------------------------------------------------
    // Modal helpers
    // ------------------------------------------------------------------
    showModal(title, bodyHtml, buttons = [], opts = {}) {
      const el = $(
        '<div class="ta-modal-backdrop"><div class="ta-modal ' + (opts.className || "") + '">' +
        '<div class="ta-modal-head"><h3>' + esc(title) + '</h3><button class="ta-modal-close">×</button></div>' +
        '<div class="ta-modal-body">' + bodyHtml + '</div>' +
        '<div class="ta-modal-actions"></div></div></div>'
      );
      const close = () => el.remove();
      el.find(".ta-modal-close").on("click", close);
      el.on("click", (ev) => { if (ev.target === el[0]) close(); });
      (buttons || []).forEach((b) => {
        const btn = $('<button class="ta-btn ' + (b.className || "") + '">' + esc(b.label) + "</button>");
        btn.on("click", async () => {
          if (b.onClick) {
            const res = await b.onClick(el, close);
            if (res !== false && b.close !== false) close();
          } else close();
        });
        el.find(".ta-modal-actions").append(btn);
      });
      if (!buttons || !buttons.length) el.find(".ta-modal-actions").remove();
      $("body").append(el);
      return { el, close };
    }

    formModal(title, bodyHtml, submitLabel, onSubmit, opts = {}) {
      return this.showModal(title, bodyHtml, [
        { label: "Cancelar", className: "secondary" },
        {
          label: submitLabel || "Guardar",
          onClick: async (el, close) => {
            const ok = await onSubmit(el, close);
            return ok === false ? false : true;
          },
        },
      ], opts);
    }

    // ------------------------------------------------------------------
    // Dashboard / Reportes admin
    // ------------------------------------------------------------------
    async loadDashboard() {
      this.cache.reports = await api("get_admin_reports");
    }

    dashboardHtml() {
      const r = this.cache.reports || {};
      const stats = [
        ["Ventas hoy", money(r.sales_today), "del día"],
        ["Ventas mes", money(r.sales_month), "del mes"],
        ["Ventas año", money(r.sales_year), "del año"],
        ["Ganancia aprox.", money(r.profit_approx), "ventas − costo"],
        ["Caja", money(r.cash), "efectivo"],
        ["Bancos", money(r.bank), "banco/tarjetas"],
      ];
      const statHtml = stats.map((s) => `<div class="ta-stat"><div class="lbl">${esc(s[0])}</div><div class="val">${esc(s[1])}</div><div class="sub">${esc(s[2])}</div></div>`).join("");
      const branchRows = (r.by_branch || []).map((b) => `<tr><td>${esc(b.warehouse)}</td><td class="right">${money(b.total)}</td></tr>`).join("") || '<tr><td colspan="2" class="ta-muted">Sin ventas</td></tr>';
      const topRows = (r.top_products || []).map((p) => `<tr><td>${esc(p.name)}</td><td class="right">${p.qty}</td><td class="right">${money(p.total)}</td></tr>`).join("") || '<tr><td colspan="3" class="ta-muted">Sin datos</td></tr>';
      const lowRot = (r.low_rotation || []).map((p) => `<tr><td>${esc(p.name)}</td><td class="right">${p.qty}</td><td class="right">${money(p.total)}</td></tr>`).join("") || '<tr><td colspan="3" class="ta-muted">Sin datos</td></tr>';
      const lowStock = (r.low_stock || []).map((x) => `<tr><td>${esc(x.name)}</td><td>${Object.entries(x.stock || {}).map(([w, q]) => esc(w.replace(" - T", "")) + ": " + q).join(" · ")}</td><td><span class="ta-pill warn">Bajo</span></td></tr>`).join("") || '<tr><td colspan="3" class="ta-muted">Sin productos bajos</td></tr>';
      const outStock = (r.out_stock || []).map((x) => `<tr><td>${esc(x.name)}</td><td>${Object.entries(x.stock || {}).map(([w, q]) => esc(w.replace(" - T", "")) + ": " + q).join(" · ")}</td><td><span class="ta-pill danger">Agotado</span></td></tr>`).join("") || '<tr><td colspan="3" class="ta-muted">Sin productos agotados</td></tr>';
      const purchases = (r.recent_purchases || []).map((p) => `<tr><td>${esc(p.po)}</td><td>${esc(p.supplier)}</td><td class="right">${money(p.total)}</td><td>${esc(p.payment_type || "")}</td><td>${esc(p.status || "")}</td></tr>`).join("") || '<tr><td colspan="5" class="ta-muted">Sin compras</td></tr>';
      const cod = (r.cod_pending || []).map((c) => `<tr><td>${esc(c.name)}</td><td>${esc(c.customer_name || c.customer)}</td><td class="right">${money(c.outstanding_amount)}</td><td>${esc(c.tl_courier || "")} ${esc(c.tl_tracking_no || "")}</td></tr>`).join("") || '<tr><td colspan="4" class="ta-muted">Sin contra entregas pendientes</td></tr>';
      return `
        <div class="ta-card"><h2>Panel del administrador</h2>
          <div class="ta-grid ta-grid-3">${statHtml}</div>
        </div>
        <div class="ta-grid ta-grid-2">
          <div class="ta-card"><h3>Ventas por sucursal (mes)</h3><table class="ta-table"><thead><tr><th>Sucursal</th><th class="right">Total</th></tr></thead><tbody>${branchRows}</tbody></table></div>
          <div class="ta-card"><h3>Productos más vendidos</h3><table class="ta-table"><thead><tr><th>Producto</th><th class="right">Cant.</th><th class="right">Total</th></tr></thead><tbody>${topRows}</tbody></table></div>
          <div class="ta-card"><h3>Productos de baja rotación (60 días)</h3><table class="ta-table"><thead><tr><th>Producto</th><th class="right">Cant.</th><th class="right">Total</th></tr></thead><tbody>${lowRot}</tbody></table></div>
          <div class="ta-card"><h3>Stock bajo</h3><table class="ta-table"><thead><tr><th>Producto</th><th>Stock</th><th>Estado</th></tr></thead><tbody>${lowStock}</tbody></table></div>
          <div class="ta-card"><h3>Stock agotado</h3><table class="ta-table"><thead><tr><th>Producto</th><th>Stock</th><th>Estado</th></tr></thead><tbody>${outStock}</tbody></table></div>
          <div class="ta-card"><h3>Contra entregas pendientes</h3><table class="ta-table"><thead><tr><th>Factura</th><th>Cliente</th><th class="right">Saldo</th><th>Courier / Guía</th></tr></thead><tbody>${cod}</tbody></table></div>
          <div class="ta-card"><h3>Compras recientes</h3><table class="ta-table"><thead><tr><th>Orden</th><th>Proveedor</th><th class="right">Total</th><th>Pago</th><th>Estado</th></tr></thead><tbody>${purchases}</tbody></table></div>
        </div>`;
    }

    bindDashboardEvents() {}

    // ------------------------------------------------------------------
    // POS
    // ------------------------------------------------------------------
    async loadPos() {
      await this.reloadContext();
      const profile = this.pos.profile || this.ctx.profile || "POS Tienda";
      this.pos.profile = profile;
      this.pos.warehouse = profile === "POS Norte" ? "Tienda norte - T" : "Tienda - T";
      const [catalog, customers, recent, cash] = await Promise.all([
        api("get_catalog", { warehouse: this.pos.warehouse, include_zero: 1 }),
        api("get_customers", {}),
        api("get_recent_sales", { limit: 40 }),
        api("get_cash_state", { pos_profile: profile }),
      ]);
      this.cache.posCatalog = catalog;
      this.cache.posCustomers = customers;
      this.cache.recentSales = recent;
      this.ctx.open_entry = cash.open_entry;
      this.ctx.open_balances = cash.balances;
      if (!customers.some((c) => c.name === this.pos.customer)) {
        this.pos.customer = customers.length ? customers[0].name : "MIN-0001";
      }
    }

    currentPriceList() {
      const cust = (this.cache.posCustomers || []).find((c) => c.name === this.pos.customer);
      return cust && cust.default_price_list === "Mayorista" ? "Mayorista" : "Minorista";
    }

    posCatalogFiltered() {
      const q = (this.pos.search || "").toLowerCase();
      const pl = this.currentPriceList();
      return (this.cache.posCatalog || []).filter((it) => {
        if (!q) return true;
        return (it.name + " " + it.code + " " + it.group).toLowerCase().includes(q);
      }).map((it) => {
        const price = (it.prices[pl] || {})[it.stock_uom] || it.cost;
        const stock = Number((it.stock || {})[this.pos.warehouse] || 0);
        return Object.assign({}, it, { display_price: price, display_stock: stock });
      });
    }

    posCartTotals() {
      let subtotal = 0;
      (this.pos.cart || []).forEach((l) => (subtotal += Number(l.qty) * Number(l.rate)));
      let pct = Number(this.pos.discount_pct || 0);
      const coupon = (this.pos.coupon || "").trim().toUpperCase();
      if (coupon && COUPON_PCT[coupon]) pct = COUPON_PCT[coupon];
      const discount = subtotal * pct / 100;
      const total = subtotal - discount;
      let paid = 0;
      if (!this.pos.is_cod) {
        Object.values(this.pos.payments || {}).forEach((v) => (paid += Number(v || 0)));
      }
      return { subtotal, pct, discount, total, paid, balance: total - paid };
    }

    posHtml() {
      const pl = this.currentPriceList();
      const customers = this.cache.posCustomers || [];
      const custOptions = customers.map((c) => `<option value="${esc(c.name)}" ${c.name === this.pos.customer ? "selected" : ""}>${esc(c.name)} · ${esc(c.customer_name)} (${esc(c.customer_group)})</option>`).join("");
      const products = this.posCatalogFiltered();
      const productCards = products.map((p) => {
        const out = p.display_stock <= 0;
        const pres = (p.presentations || []).length;
        return `<div class="ta-product-card" data-code="${esc(p.code)}" ${out ? 'style="opacity:.55"' : ""}>
          <div class="pname">${esc(p.name)}</div>
          <div class="pmeta">${esc(p.code)} · ${esc(p.group)} · ${pres} presentaciones</div>
          <div class="pprice">${money(p.display_price)} <span class="ta-small ta-muted">/ Unidad</span></div>
          <div class="pmeta">Stock: <strong>${p.display_stock}</strong> ${out ? '· <span class="ta-pill danger">Agotado</span>' : ""}</div>
        </div>`;
      }).join("") || '<div class="ta-empty">No hay productos para mostrar.</div>';
      const cartHtml = (this.pos.cart || []).map((l, idx) => `
        <div class="ta-cart-item">
          <div style="flex:1">
            <div class="cname">${esc(l.name)}</div>
            <div class="cmeta">${esc(l.code)} · ${esc(l.uom)} · ${money(l.rate)}</div>
          </div>
          <div class="ta-qty-ctrl">
            <button data-cart-dec="${idx}">−</button><span>${l.qty}</span><button data-cart-inc="${idx}">+</button>
          </div>
          <div style="text-align:right;min-width:82px"><strong>${money(l.qty * l.rate)}</strong><br><button class="ta-btn danger sm" data-cart-remove="${idx}">Quitar</button></div>
        </div>`).join("") || '<div class="ta-empty">Carrito vacío.</div>';
      const totals = this.posCartTotals();
      const paymentsHtml = (this.ctx.payment_modes || []).map((m) => `
        <div class="ta-pay-row">
          <label>${esc(m.name)}</label>
          <input class="ta-input" type="number" min="0" step="0.01" data-pay-mode="${esc(m.name)}" value="${esc(this.pos.payments[m.name] || 0)}" ${this.pos.is_cod ? "disabled" : ""}>
        </div>`).join("");
      const recentHtml = (this.cache.recentSales || []).map((s) => {
        const isCod = Number(s.tl_is_cod || 0) === 1;
        const statusCls = Number(s.outstanding_amount) > 0 ? (isCod ? "warn" : "warn") : "ok";
        const statusLabel = Number(s.outstanding_amount) > 0 ? (isCod ? "Contra entrega pendiente" : "Saldo pendiente") : "Pagada";
        return `<div class="ta-list-item">
          <div style="min-width:160px">
            <strong>${esc(s.name)}</strong><br>
            <span class="ta-small ta-muted">${esc(s.posting_date)} · ${esc(s.customer_name || s.customer)} · ${esc(s.set_warehouse || "")}</span>
          </div>
          <div style="text-align:right">
            <strong>${money(s.grand_total)}</strong><br>
            <span class="ta-pill ${statusCls}">${esc(statusLabel)}</span>
            ${Number(s.outstanding_amount) > 0 ? '<div class="ta-small">Saldo: ' + money(s.outstanding_amount) + "</div>" : ""}
          </div>
          <div class="ta-row" style="justify-content:flex-end">
            ${Number(s.outstanding_amount) > 0 ? `<button class="ta-btn sm" data-pay-invoice="${esc(s.name)}">Pagar saldo</button>` : ""}
            <button class="ta-btn secondary sm" data-print-invoice="${esc(s.name)}">Imprimir</button>
            <button class="ta-btn secondary sm" data-return-invoice="${esc(s.name)}">Devolución</button>
          </div>
        </div>`;
      }).join("") || '<div class="ta-empty">Sin ventas recientes.</div>';
      const profileSelect = this.ctx.role === "admin"
        ? `<select class="ta-select" id="ta-pos-profile" style="width:auto">${(this.ctx.profiles || []).map((p) => `<option ${p === this.pos.profile ? "selected" : ""}>${esc(p)}</option>`).join("")}</select>`
        : `<span class="ta-pos-badge">${esc(this.pos.profile)} · ${esc(this.pos.warehouse)}</span>`;
      return `
        <div class="ta-card">
          <div class="ta-row between">
            <div><h2 style="margin:0">Punto de venta</h2><span class="ta-small ta-muted">${esc(this.pos.profile)} · ${esc(this.pos.warehouse)}</span></div>
            <div class="ta-row">${profileSelect}<button class="ta-btn secondary sm" onclick="tornialum.app.openReservation()">Reservar producto</button></div>
          </div>
        </div>
        <div class="ta-pos-layout">
          <div>
            <div class="ta-card">
              <div class="ta-row between" style="margin-bottom:8px">
                <div style="flex:1"><label class="ta-label">Cliente</label><select class="ta-select" id="ta-pos-customer">${custOptions}</select></div>
                <button class="ta-btn secondary sm" style="margin-top:20px" onclick="tornialum.app.newCustomer()">Nuevo cliente</button>
              </div>
              <div class="ta-field"><label class="ta-label">Buscar producto</label><input class="ta-input" id="ta-pos-search" placeholder="Código, nombre o categoría" value="${esc(this.pos.search)}"></div>
              <div class="ta-product-grid" id="ta-product-grid">${productCards}</div>
            </div>
          </div>
          <div>
            <div class="ta-card">
              <h3>Carrito</h3>
              <div id="ta-cart">${cartHtml}</div>
              <div class="ta-total-box"><span>Total</span><span>${money(totals.total)}</span></div>
              ${totals.discount > 0 ? '<div class="ta-small ta-muted" style="margin-top:4px">Descuento: ' + money(totals.discount) + " (" + totals.pct + "%)</div>" : ""}
              <div class="ta-grid ta-grid-2" style="margin-top:10px">
                <div><label class="ta-label">Cupón</label><input class="ta-input" id="ta-pos-coupon" placeholder="CUPON10 / CUPON15" value="${esc(this.pos.coupon)}"></div>
                <div><label class="ta-label">Descuento %</label><input class="ta-input" type="number" id="ta-pos-discount" min="0" max="100" value="${esc(this.pos.discount_pct || 0)}"></div>
              </div>
              <div class="ta-grid ta-grid-2" style="margin-top:10px">
                <div><label class="ta-label">Tipo de entrega</label><select class="ta-select" id="ta-pos-delivery"><option ${this.pos.delivery_type === "Mostrador" ? "selected" : ""}>Mostrador</option><option ${this.pos.delivery_type === "Envío" ? "selected" : ""}>Envío</option></select></div>
                <div><label class="ta-label">Estado</label><div class="ta-pos-badge" style="margin-top:8px">${this.pos.is_cod ? "Contra entrega" : "Cobro normal"}</div></div>
              </div>
              <div id="ta-delivery-fields" class="${this.pos.delivery_type === "Envío" ? "" : "ta-hidden"}">
                <div class="ta-grid ta-grid-2" style="margin-top:8px">
                  <div><label class="ta-label">Courier</label><select class="ta-select" id="ta-pos-courier"><option ${this.pos.courier === "Forza" ? "selected" : ""}>Forza</option></select></div>
                  <div><label class="ta-label">Número de guía</label><input class="ta-input" id="ta-pos-tracking" value="${esc(this.pos.tracking_no)}"></div>
                </div>
                <label class="ta-row" style="margin-top:8px;font-size:13px"><input type="checkbox" id="ta-pos-cod" ${this.pos.is_cod ? "checked" : ""}> Pago contra entrega</label>
              </div>
              <div class="ta-field" style="margin-top:8px"><label class="ta-label">Referencia de pago / notas</label><input class="ta-input" id="ta-pos-notes" value="${esc(this.pos.notes)}"></div>
              <hr class="ta-section-sep">
              <h3>Pagos</h3>
              ${paymentsHtml}
              <div class="ta-row" style="margin-top:8px">
                <button class="ta-btn secondary sm" id="ta-pay-all">Pagar todo en efectivo</button>
                <span class="ta-small ta-muted">Pagado: <strong>${money(totals.paid)}</strong> · Saldo: <strong>${money(totals.balance)}</strong></span>
              </div>
              <button class="ta-btn block" id="ta-pos-submit" style="margin-top:12px;padding:13px;font-size:15px">Cobrar / Enviar venta</button>
            </div>
            <div class="ta-card">
              <h3>Pedidos recientes</h3>
              ${recentHtml}
            </div>
          </div>
        </div>`;
    }

    bindPosEvents() {
      const app = this;
      const root = this.root;
      root.find("#ta-pos-profile").on("change", async function () {
        app.pos.profile = $(this).val();
        await app.loadPos();
        app.render();
      });
      root.find("#ta-pos-customer").on("change", function () {
        app.pos.customer = $(this).val();
        app.render();
        app.bindPosEvents();
      });
      root.find("#ta-pos-search").on("input", function () {
        app.pos.search = $(this).val();
        app.render();
        app.bindPosEvents();
        root.find("#ta-pos-search").focus();
      });
      root.find(".ta-product-card").on("click", function () {
        const code = $(this).data("code");
        app.openAddProductModal(code);
      });
      root.find("[data-cart-inc]").on("click", function () {
        const i = Number($(this).data("cart-inc"));
        app.pos.cart[i].qty = Number(app.pos.cart[i].qty) + 1;
        app.render();
      });
      root.find("[data-cart-dec]").on("click", function () {
        const i = Number($(this).data("cart-dec"));
        app.pos.cart[i].qty = Number(app.pos.cart[i].qty) - 1;
        if (app.pos.cart[i].qty <= 0) app.pos.cart.splice(i, 1);
        app.render();
      });
      root.find("[data-cart-remove]").on("click", function () {
        const i = Number($(this).data("cart-remove"));
        app.pos.cart.splice(i, 1);
        app.render();
      });
      root.find("#ta-pos-coupon").on("change", function () {
        app.pos.coupon = $(this).val(); app.render();
      });
      root.find("#ta-pos-discount").on("change", function () {
        app.pos.discount_pct = Number($(this).val() || 0); app.render();
      });
      root.find("#ta-pos-delivery").on("change", function () {
        app.pos.delivery_type = $(this).val();
        if (app.pos.delivery_type !== "Envío") { app.pos.is_cod = false; app.pos.tracking_no = ""; }
        app.render();
      });
      root.find("#ta-pos-courier").on("change", function () { app.pos.courier = $(this).val(); });
      root.find("#ta-pos-tracking").on("input", function () { app.pos.tracking_no = $(this).val(); });
      root.find("#ta-pos-cod").on("change", function () {
        app.pos.is_cod = $(this).is(":checked");
        if (app.pos.is_cod) app.pos.payments = {};
        app.render();
      });
      root.find("#ta-pos-notes").on("input", function () { app.pos.notes = $(this).val(); });
      root.find("[data-pay-mode]").on("change", function () {
        const mode = $(this).data("pay-mode");
        app.pos.payments[mode] = Number($(this).val() || 0);
        app.render();
      });
      root.find("#ta-pay-all").on("click", function () {
        const t = app.posCartTotals();
        app.pos.payments = {};
        (app.ctx.payment_modes || []).forEach((m) => (app.pos.payments[m.name] = 0));
        app.pos.payments["Efectivo"] = Number(t.total.toFixed(2));
        app.pos.is_cod = false;
        app.render();
      });
      root.find("#ta-pos-submit").on("click", () => app.submitSale());
      root.find("[data-pay-invoice]").on("click", function () { app.collectBalanceModal($(this).data("pay-invoice")); });
      root.find("[data-print-invoice]").on("click", function () { app.printInvoice($(this).data("print-invoice")); });
      root.find("[data-return-invoice]").on("click", function () { app.returnModal($(this).data("return-invoice")); });
    }

    openAddProductModal(code) {
      const it = (this.cache.posCatalog || []).find((x) => x.code === code);
      if (!it) return;
      const pl = this.currentPriceList();
      const stock = Number((it.stock || {})[this.pos.warehouse] || 0);
      if (stock <= 0) { this.toast("Producto agotado en este almacén.", "error"); return; }
      const pres = it.presentations || [];
      const options = pres.map((p, i) => `<option value="${i}">${esc(p.uom)} · ${money((p.prices[pl] || 0))}</option>`).join("");
      const canEditPrice = this.ctx.role === "admin";
      const body = `
        <p><strong>${esc(it.name)}</strong> <span class="ta-small ta-muted">(${esc(it.code)})</span></p>
        <p class="ta-small">Stock disponible: ${stock} ${esc(it.stock_uom)}</p>
        <div class="ta-field"><label class="ta-label">Presentación</label><select class="ta-select" id="ta-add-uom">${options}</select></div>
        <div class="ta-field"><label class="ta-label">Cantidad</label><input class="ta-input" id="ta-add-qty" type="number" min="1" step="1" value="1"></div>
        <div class="ta-field"><label class="ta-label">Precio (${esc(pl)})</label><input class="ta-input" id="ta-add-rate" type="number" step="0.01" ${canEditPrice ? "" : "readonly"}></div>
        ${canEditPrice ? '<div class="ta-small ta-muted">Como administrador puede modificar el precio de esta línea.</div>' : '<div class="ta-small ta-muted">El precio lo define la lista ' + esc(pl) + ' y solo el administrador puede modificarlo.</div>'}`;
      const updateRate = (el) => {
        const idx = Number(el.find("#ta-add-uom").val());
        const p = pres[idx];
        if (p) el.find("#ta-add-rate").val((p.prices[pl] || 0));
      };
      const m = this.formModal("Agregar producto", body, "Agregar", (el, close) => {
        const idx = Number(el.find("#ta-add-uom").val());
        const p = pres[idx];
        const qty = Number(el.find("#ta-add-qty").val() || 0);
        const rate = Number(el.find("#ta-add-rate").val() || 0);
        if (!p || qty <= 0) { this.toast("Cantidad inválida", "error"); return false; }
        if (qty * p.factor > stock + 1e-6) { this.toast("No hay stock suficiente en " + p.uom, "error"); return false; }
        const existing = this.pos.cart.find((l) => l.code === code && l.uom === p.uom && l.rate === rate);
        if (existing) existing.qty += qty;
        else this.pos.cart.push({ code: it.code, name: it.name, uom: p.uom, factor: p.factor, qty, rate, stock_uom: it.stock_uom });
        this.render();
      });
      m.el.find("#ta-add-uom").on("change", function () { updateRate(m.el); });
      updateRate(m.el);
    }

    async submitSale() {
      if (!this.pos.cart.length) { this.toast("El carrito está vacío", "error"); return; }
      if (!this.ctx.open_entry) { this.toast("Debe abrir la caja antes de vender", "error"); return; }
      const payments = [];
      if (!this.pos.is_cod) {
        (this.ctx.payment_modes || []).forEach((m) => {
          const amt = Number(this.pos.payments[m.name] || 0);
          if (amt > 0) payments.push({ mode_of_payment: m.name, amount: amt, reference_no: this.pos.notes || "" });
        });
      }
      const payload = {
        pos_profile: this.pos.profile,
        customer: this.pos.customer,
        items: this.pos.cart.map((l) => ({ item_code: l.code, uom: l.uom, qty: l.qty, rate: l.rate })),
        payments,
        coupon_code: this.pos.coupon,
        discount_percentage: this.pos.discount_pct,
        delivery_type: this.pos.delivery_type,
        courier: this.pos.courier,
        tracking_no: this.pos.tracking_no,
        is_cod: this.pos.is_cod ? 1 : 0,
        notes: this.pos.notes,
      };
      try {
        const res = await api("pos_sale", { data: payload });
        this.toast("Venta registrada: " + res.name, "ok");
        this.pos.cart = [];
        this.pos.coupon = "";
        this.pos.discount_pct = 0;
        this.pos.notes = "";
        this.pos.delivery_type = "Mostrador";
        this.pos.tracking_no = "";
        this.pos.is_cod = false;
        this.pos.payments = {};
        (this.ctx.payment_modes || []).forEach((m) => (this.pos.payments[m.name] = 0));
        await this.loadPos();
        this.render();
        this.showModal("Venta registrada", `<p>Factura <strong>${esc(res.name)}</strong> por <strong>${money(res.grand_total)}</strong>.</p><p>Pagado: ${money(res.paid_amount)} · Saldo: ${money(res.outstanding_amount)}</p>`, [
          { label: "Imprimir recibo", onClick: () => this.printInvoice(res.name) },
          { label: "Cerrar", className: "secondary" },
        ], { className: "narrow" });
      } catch (e) {
        this.toast(this.errorText(e), "error");
      }
    }

    printInvoice(name) {
      frappe.utils.print("Sales Invoice", name, "Recibo TorniAlum", null, "es");
    }

    async collectBalanceModal(name) {
      const inv = (this.cache.recentSales || []).find((s) => s.name === name);
      const outstanding = inv ? Number(inv.outstanding_amount) : 0;
      const modes = (this.ctx.payment_modes || []).map((m) => `<option>${esc(m.name)}</option>`).join("");
      this.formModal("Cobrar saldo · " + name, `
        <div class="ta-field"><label class="ta-label">Saldo pendiente</label><input class="ta-input" value="${money(outstanding)}" disabled></div>
        <div class="ta-field"><label class="ta-label">Monto a cobrar</label><input class="ta-input" id="ta-collect-amount" type="number" step="0.01" value="${outstanding}"></div>
        <div class="ta-field"><label class="ta-label">Método de pago</label><select class="ta-select" id="ta-collect-mode">${modes}</select></div>
        <div class="ta-field"><label class="ta-label">Referencia</label><input class="ta-input" id="ta-collect-ref" value="${esc(name)}"></div>
      `, "Cobrar", async (el) => {
        const amount = Number(el.find("#ta-collect-amount").val());
        const mode = el.find("#ta-collect-mode").val();
        const ref = el.find("#ta-collect-ref").val();
        try {
          const r = await api("collect_balance", { data: { invoice: name, amount, mode_of_payment: mode, reference: ref } });
          this.toast("Pago registrado. Saldo: " + money(r.outstanding_amount), "ok");
          await this.loadPos();
          this.render();
        } catch (e) { this.toast(this.errorText(e), "error"); return false; }
      }, { className: "narrow" });
    }

    async newCustomer() {
      const body = `
        <div class="ta-field"><label class="ta-label">Nombre del cliente</label><input class="ta-input" id="ta-cust-name"></div>
        <div class="ta-field"><label class="ta-label">Categoría</label><select class="ta-select" id="ta-cust-group"><option>Minorista</option><option>Mayorista</option></select></div>`;
      this.formModal("Nuevo cliente", body, "Crear cliente", async (el) => {
        const name = el.find("#ta-cust-name").val().trim();
        const group = el.find("#ta-cust-group").val();
        if (!name) { this.toast("Escriba el nombre", "error"); return false; }
        try {
          const c = await api("create_customer", { data: { customer_name: name, customer_group: group } });
          this.pos.customer = c.name;
          await this.loadPos();
          this.render();
          this.toast("Cliente creado: " + c.name, "ok");
        } catch (e) { this.toast(this.errorText(e), "error"); return false; }
      }, { className: "narrow" });
    }

    openCash() {
      const modes = this.ctx.payment_modes || [];
      const rows = modes.map((m) => `<div class="ta-pay-row"><label>${esc(m.name)}</label><input class="ta-input" type="number" step="0.01" min="0" data-open-mode="${esc(m.name)}" value="${m.name === "Efectivo" ? 0 : 0}"></div>`).join("");
      this.formModal("Abrir caja", `<p class="ta-small">Ingrese el monto inicial de cada método (normalmente solo efectivo).</p>${rows}`, "Abrir caja", async (el) => {
        const balances = [];
        el.find("[data-open-mode]").each(function () {
          balances.push({ mode_of_payment: $(this).data("open-mode"), amount: Number($(this).val() || 0) });
        });
        try {
          const r = await api("open_cash", { data: { pos_profile: this.pos.profile, balances } });
          this.toast("Caja abierta: " + r.name, "ok");
          await this.reloadContext();
          await this.loadPos();
          this.render();
        } catch (e) { this.toast(this.errorText(e), "error"); return false; }
      }, { className: "narrow" });
    }

    closeCash() {
      const modes = this.ctx.payment_modes || [];
      const rows = modes.map((m) => `<div class="ta-pay-row"><label>${esc(m.name)}</label><input class="ta-input" type="number" step="0.01" min="0" data-close-mode="${esc(m.name)}" value="0"></div>`).join("");
      this.formModal("Cerrar caja", `<p class="ta-small">Ingrese el efectivo/dinero contado por método.</p>${rows}`, "Cerrar caja", async (el) => {
        const counted = {};
        el.find("[data-close-mode]").each(function () { counted[$(this).data("close-mode")] = Number($(this).val() || 0); });
        try {
          const r = await api("close_cash", { data: { pos_profile: this.pos.profile, opening_entry: this.ctx.open_entry ? this.ctx.open_entry.name : null, counted } });
          this.toast("Caja cerrada: " + r.name, "ok");
          await this.reloadContext();
          await this.loadPos();
          this.render();
          const recRows = (r.payment_reconciliation || []).map((x) =>
            `<tr><td>${esc(x.mode_of_payment)}</td><td class="right">${money(x.opening_amount)}</td><td class="right">${money(x.expected_amount)}</td><td class="right">${money(x.closing_amount)}</td><td class="right"><span class="ta-pill ${Math.abs(Number(x.difference)) < 0.01 ? "ok" : "danger"}">${money(x.difference)}</span></td></tr>`
          ).join("");
          this.showModal("Cierre de caja " + r.name,
            `<table class="ta-table"><thead><tr><th>Método</th><th class="right">Apertura</th><th class="right">Esperado</th><th class="right">Contado</th><th class="right">Diferencia</th></tr></thead><tbody>${recRows}</tbody></table>`,
            [{ label: "Cerrar", className: "secondary" }], { className: "wide" });
        } catch (e) { this.toast(this.errorText(e), "error"); return false; }
      }, { className: "narrow" });
    }

    returnModal(invName) {
      const inv = (this.cache.recentSales || []).find((s) => s.name === invName);
      if (!inv) return;
      const items = inv.items || [];
      const rows = items.map((it, i) => `<div class="ta-pay-row"><label>${esc(it.item_name)} (${esc(it.uom)})</label><input class="ta-input" type="number" min="0" step="1" data-ret-idx="${i}" value="0" style="width:90px"></div>`).join("");
      const products = this.cache.posCatalog || [];
      const prodOptions = products.map((p) => `<option value="${esc(p.code)}">${esc(p.name)}</option>`).join("");
      const modes = (this.ctx.payment_modes || []).filter((m) => m.name !== "Contra entrega");
      const modeOptions = modes.map((m) => `<option>${esc(m.name)}</option>`).join("");
      const body = `
        <p class="ta-small">Factura ${esc(inv.name)} · Total ${money(inv.grand_total)}</p>
        <div class="ta-field"><label class="ta-label">Cantidades a devolver</label>${rows}</div>
        <div class="ta-field"><label class="ta-label">Resolución</label><select class="ta-select" id="ta-ret-resolution"><option value="efectivo">Reembolso en efectivo</option><option value="cambio">Cambio por otro producto</option></select></div>
        <div class="ta-field"><label class="ta-label" id="ta-ret-mode-label">Método de reembolso</label><select class="ta-select" id="ta-ret-refund-mode">${modeOptions}</select></div>
        <div id="ta-ret-exchange" class="ta-hidden">
          <hr class="ta-section-sep"><h3>Producto nuevo (cambio)</h3>
          <div class="ta-grid ta-grid-2">
            <div><label class="ta-label">Producto</label><select class="ta-select" id="ta-ret-new-code">${prodOptions}</select></div>
            <div><label class="ta-label">Presentación</label><select class="ta-select" id="ta-ret-new-uom"></select></div>
          </div>
          <div class="ta-grid ta-grid-2" style="margin-top:8px">
            <div><label class="ta-label">Cantidad</label><input class="ta-input" id="ta-ret-new-qty" type="number" min="1" value="1"></div>
            <div><label class="ta-label">Precio</label><input class="ta-input" id="ta-ret-new-rate" type="number" step="0.01" ${this.ctx.role === "admin" ? "" : "readonly"}></div>
          </div>
          <p class="ta-small ta-muted" style="margin-top:6px">Si el producto nuevo cuesta más, se cobra la diferencia con el método seleccionado arriba. Si cuesta menos, se devuelve la diferencia.</p>
        </div>`;
      const m = this.formModal("Devolución", body, "Registrar devolución", async (el) => {
        const retItems = [];
        el.find("[data-ret-idx]").each(function () {
          const q = Number($(this).val() || 0);
          if (q > 0) {
            const it = items[Number($(this).data("ret-idx"))];
            retItems.push({ item_code: it.item_code, qty: q, uom: it.uom });
          }
        });
        if (!retItems.length) { this.toast("Indique al menos un producto", "error"); return false; }
        const resolution = el.find("#ta-ret-resolution").val();
        const mode = el.find("#ta-ret-refund-mode").val() || "Efectivo";
        const payload = { invoice: invName, items: retItems, resolution, refund_mode: mode, difference_mode: mode };
        if (resolution === "cambio") {
          const code = el.find("#ta-ret-new-code").val();
          const uom = el.find("#ta-ret-new-uom").val();
          const qty = Number(el.find("#ta-ret-new-qty").val() || 0);
          const rate = Number(el.find("#ta-ret-new-rate").val() || 0);
          if (!code || !uom || qty <= 0) { this.toast("Indique el producto nuevo del cambio", "error"); return false; }
          payload.new_items = [{ item_code: code, qty, uom, rate }];
        }
        try {
          const r = await api("create_return", { data: payload });
          const dirLabel = r.difference_direction === "cobrar" ? "Se cobró diferencia de " + money(r.difference)
            : r.difference_direction === "devolver" ? "Se devolvió diferencia de " + money(Math.abs(r.difference || 0))
            : "Cambio exacto, sin diferencia";
          this.toast("Devolución registrada · " + dirLabel, "ok");
          await this.loadPos();
          this.render();
          const buttons = [];
          if (r.exchange_invoice) buttons.push({ label: "Imprimir cambio", onClick: () => this.printInvoice(r.exchange_invoice) });
          buttons.push({ label: "Imprimir devolución", onClick: () => this.printInvoice(r.return_invoice) });
          buttons.push({ label: "Cerrar", className: "secondary" });
          this.showModal("Devolución registrada",
            `<p>Devolución <strong>${esc(r.return_invoice)}</strong> por <strong>${money(r.return_total)}</strong>.</p>` +
            (r.exchange_invoice ? `<p>Cambio <strong>${esc(r.exchange_invoice)}</strong> por <strong>${money(r.exchange_total)}</strong>.</p>` : "") +
            `<p>${esc(dirLabel)}.</p>`, buttons, { className: "narrow" });
        } catch (e) { this.toast(this.errorText(e), "error"); return false; }
      }, { className: "" });
      const setRetProduct = () => {
        const item = products.find((x) => x.code === m.el.find("#ta-ret-new-code").val());
        if (!item) return;
        const pl = this.currentPriceList();
        m.el.find("#ta-ret-new-uom").html((item.presentations || []).map((p) => `<option value="${esc(p.uom)}">${esc(p.uom)}</option>`).join(""));
        const p = (item.presentations || [])[0];
        m.el.find("#ta-ret-new-rate").val(p ? (p.prices[pl] || 0) : 0);
      };
      m.el.find("#ta-ret-resolution").on("change", function () {
        const isChange = this.value === "cambio";
        m.el.find("#ta-ret-exchange").toggleClass("ta-hidden", !isChange);
        m.el.find("#ta-ret-mode-label").text(isChange ? "Método para cobrar / devolver diferencia" : "Método de reembolso");
      });
      const app = this;
      m.el.find("#ta-ret-new-code").on("change", setRetProduct);
      m.el.find("#ta-ret-new-uom").on("change", function () {
        const item = products.find((x) => x.code === m.el.find("#ta-ret-new-code").val());
        const p = item ? (item.presentations || []).find((x) => x.uom === $(this).val()) : null;
        if (p) m.el.find("#ta-ret-new-rate").val(p.prices[app.currentPriceList()] || 0);
      });
      setRetProduct();
    }

    // ------------------------------------------------------------------
    // Compras
    // ------------------------------------------------------------------
    async loadCompras() {
      const [data, recent, payables] = await Promise.all([
        api("get_purchase_data"),
        api("get_recent_purchases", { limit: 30 }),
        api("get_payables"),
      ]);
      this.cache.purchaseData = data;
      this.cache.recentPurchases = recent;
      this.cache.payables = payables;
    }

    comprasHtml() {
      const d = this.cache.purchaseData || {};
      const suppliers = (d.suppliers || []).map((s) => `<option value="${esc(s.name)}">${esc(s.supplier_name)}</option>`).join("");
      const warehouses = (d.warehouses || []).map((w) => `<option>${esc(w)}</option>`).join("");
      const modes = (d.payment_modes || []).map((m) => `<option>${esc(m.name)}</option>`).join("");
      const recent = (this.cache.recentPurchases || []).map((p) => `<tr><td>${esc(p.po)}</td><td>${esc(p.supplier)}</td><td class="right">${money(p.total)}</td><td>${esc(p.payment_type || "")}</td><td>${esc(p.pi_status || p.status || "")}</td><td>${esc(p.receive_mode || "")}</td></tr>`).join("") || '<tr><td colspan="6" class="ta-muted">Sin compras</td></tr>';
      const payables = (this.cache.payables || []).map((p) => `<div class="ta-list-item"><div><strong>${esc(p.name)}</strong><br><span class="ta-small ta-muted">${esc(p.supplier_name || p.supplier)} · ${esc(p.posting_date)}</span></div><div style="text-align:right"><strong>${money(p.outstanding_amount)}</strong><br><button class="ta-btn sm" data-pay-purchase="${esc(p.name)}">Pagar</button></div></div>`).join("") || '<div class="ta-empty">Sin cuentas por pagar</div>';
      return `
        <div class="ta-card"><h2>Compra rápida</h2>
          <div class="ta-grid ta-grid-3">
            <div class="ta-field"><label class="ta-label">Proveedor</label><select class="ta-select" id="ta-pur-supplier">${suppliers}</select></div>
            <div class="ta-field"><label class="ta-label">Almacén destino</label><select class="ta-select" id="ta-pur-warehouse">${warehouses}</select></div>
            <div class="ta-field"><label class="ta-label">Recepción</label><select class="ta-select" id="ta-pur-receive"><option value="Bodega">Bodega confirma</option><option value="Inmediato">Recibir ahora</option></select></div>
            <div class="ta-field"><label class="ta-label">Tipo de pago</label><select class="ta-select" id="ta-pur-paytype"><option>Contado</option><option>Crédito</option></select></div>
            <div class="ta-field"><label class="ta-label">Método de pago</label><select class="ta-select" id="ta-pur-paymode">${modes}</select></div>
            <div class="ta-field"><label class="ta-label">Referencia</label><input class="ta-input" id="ta-pur-ref"></div>
          </div>
          <h3>Productos</h3>
          <div id="ta-pur-lines"></div>
          <button class="ta-btn secondary sm" id="ta-pur-add-line">+ Agregar producto</button>
          <div class="ta-row between" style="margin-top:10px"><span class="ta-muted">Total: <strong id="ta-pur-total">Q 0.00</strong></span><button class="ta-btn" id="ta-pur-submit">Registrar compra</button></div>
          <div class="ta-field" style="margin-top:10px"><label class="ta-label">Observaciones</label><input class="ta-input" id="ta-pur-notes"></div>
        </div>
        <div class="ta-grid ta-grid-2">
          <div class="ta-card"><h2>Compras recientes</h2><table class="ta-table"><thead><tr><th>Orden</th><th>Proveedor</th><th class="right">Total</th><th>Pago</th><th>Estado</th><th>Recepción</th></tr></thead><tbody>${recent}</tbody></table></div>
          <div class="ta-card"><h2>Cuentas por pagar</h2>${payables}</div>
        </div>`;
    }

    purchaseLineHtml() {
      const items = (this.cache.purchaseData || {}).items || [];
      const options = items.map((it) => `<option value="${esc(it.code)}">${esc(it.name)} (${esc(it.code)})</option>`).join("");
      const uomOptions = `<option value="">Presentación</option>`;
      return `<div class="ta-line-row" data-pur-line>
        <div><label class="ta-label">Producto</label><select class="ta-select ta-pur-item">${options}</select></div>
        <div><label class="ta-label">Presentación</label><select class="ta-select ta-pur-uom"></select></div>
        <div><label class="ta-label">Cantidad</label><input class="ta-input ta-pur-qty" type="number" min="1" value="1"></div>
        <div><label class="ta-label">Costo unitario</label><input class="ta-input ta-pur-cost" type="number" min="0" step="0.01"></div>
        <div><button class="ta-btn danger sm ta-pur-remove">×</button></div>
      </div>`;
    }

    bindComprasEvents() {
      const app = this;
      const items = (this.cache.purchaseData || {}).items || [];
      const refreshUoms = (row) => {
        const item = items.find((x) => x.code === row.find(".ta-pur-item").val());
        if (!item) return;
        const sel = row.find(".ta-pur-uom");
        sel.html((item.presentations || []).map((p) => `<option value="${esc(p.uom)}" data-factor="${p.factor}">${esc(p.uom)}</option>`).join(""));
        const p = (item.presentations || [])[0];
        row.find(".ta-pur-cost").val((Number(item.cost || 0) * Number(p ? p.factor : 1)).toFixed(2));
        app.updatePurchaseTotal();
      };
      const bindRow = (row) => {
        row.find(".ta-pur-item").on("change", () => refreshUoms(row));
        row.find(".ta-pur-uom").on("change", () => {
          const item = items.find((x) => x.code === row.find(".ta-pur-item").val());
          const opt = row.find(".ta-pur-uom option:selected");
          row.find(".ta-pur-cost").val((Number((item || {}).cost || 0) * Number(opt.data("factor") || 1)).toFixed(2));
          app.updatePurchaseTotal();
        });
        row.find(".ta-pur-qty, .ta-pur-cost").on("input", () => app.updatePurchaseTotal());
        row.find(".ta-pur-remove").on("click", () => { row.remove(); app.updatePurchaseTotal(); });
      };
      const addLine = () => {
        const row = $(this.purchaseLineHtml()).appendTo(this.root.find("#ta-pur-lines"));
        bindRow(row); refreshUoms(row);
      };
      this.root.find("#ta-pur-add-line").on("click", addLine);
      addLine();
      this.root.find("[data-pay-purchase]").on("click", function () { app.payPurchaseModal($(this).data("pay-purchase")); });
      this.root.find("#ta-pur-submit").on("click", async () => {
        const lines = [];
        this.root.find("[data-pur-line]").each(function () {
          const row = $(this);
          const code = row.find(".ta-pur-item").val();
          const uom = row.find(".ta-pur-uom").val();
          const qty = Number(row.find(".ta-pur-qty").val() || 0);
          const cost = Number(row.find(".ta-pur-cost").val() || 0);
          if (code && qty > 0) lines.push({ item_code: code, uom, qty, cost });
        });
        if (!lines.length) { this.toast("Agregue productos", "error"); return; }
        try {
          const res = await api("create_purchase", {
            data: {
              supplier: this.root.find("#ta-pur-supplier").val(),
              warehouse: this.root.find("#ta-pur-warehouse").val(),
              receive_mode: this.root.find("#ta-pur-receive").val(),
              payment_type: this.root.find("#ta-pur-paytype").val(),
              payment_mode: this.root.find("#ta-pur-paymode").val(),
              payment_reference: this.root.find("#ta-pur-ref").val(),
              notes: this.root.find("#ta-pur-notes").val(),
              items: lines,
            },
          });
          this.toast("Compra registrada: " + res.po, "ok");
          await this.loadCompras();
          this.render();
        } catch (e) { this.toast(this.errorText(e), "error"); }
      });
    }

    updatePurchaseTotal() {
      let total = 0;
      this.root.find("[data-pur-line]").each(function () {
        const row = $(this);
        total += Number(row.find(".ta-pur-qty").val() || 0) * Number(row.find(".ta-pur-cost").val() || 0);
      });
      this.root.find("#ta-pur-total").text(money(total));
    }

    payPurchaseModal(invoice) {
      const pi = (this.cache.payables || []).find((p) => p.name === invoice);
      const modes = (this.ctx.payment_modes || []).map((m) => `<option>${esc(m.name)}</option>`).join("");
      this.formModal("Pagar factura de compra · " + invoice, `
        <div class="ta-field"><label class="ta-label">Saldo</label><input class="ta-input" value="${money(pi ? pi.outstanding_amount : 0)}" disabled></div>
        <div class="ta-field"><label class="ta-label">Monto</label><input class="ta-input" id="ta-pay-pi-amount" type="number" step="0.01" value="${pi ? pi.outstanding_amount : 0}"></div>
        <div class="ta-field"><label class="ta-label">Método</label><select class="ta-select" id="ta-pay-pi-mode">${modes}</select></div>
        <div class="ta-field"><label class="ta-label">Referencia</label><input class="ta-input" id="ta-pay-pi-ref" value="${esc(invoice)}"></div>`,
        "Pagar", async (el) => {
          try {
            await api("pay_purchase_invoice", { data: {
              invoice, amount: Number(el.find("#ta-pay-pi-amount").val()),
              mode_of_payment: el.find("#ta-pay-pi-mode").val(), reference: el.find("#ta-pay-pi-ref").val(),
            }});
            this.toast("Pago registrado", "ok");
            await this.loadCompras(); this.render();
          } catch (e) { this.toast(this.errorText(e), "error"); return false; }
        }, { className: "narrow" });
    }

    // ------------------------------------------------------------------
    // Recepciones
    // ------------------------------------------------------------------
    async loadRecepciones() {
      this.cache.pendingReceipts = await api("get_pending_receipts");
    }

    recepcionesHtml() {
      const rows = (this.cache.pendingReceipts || []).map((r) => `
        <div class="ta-list-item">
          <div><strong>${esc(r.name)}</strong> · ${esc(r.po || "")}<br><span class="ta-small ta-muted">${esc(r.supplier_name)} · ${esc(r.posting_date)} · ${esc(r.warehouse)}</span><div class="ta-small">${(r.items || []).map((i) => esc(i.item_name) + " × " + i.qty + " " + esc(i.uom)).join(" · ")}</div></div>
          <div style="text-align:right"><strong>${money(r.total)}</strong><br><span class="ta-pill blue">${esc(r.payment_type)}</span><br><button class="ta-btn sm" style="margin-top:5px" data-receive-pr="${esc(r.name)}">Recibir</button></div>
        </div>`).join("") || '<div class="ta-empty">No hay recepciones pendientes.</div>';
      return `<div class="ta-card"><h2>Recepciones pendientes</h2><p class="ta-small ta-muted">Al recibir, el inventario entra inmediatamente al almacén.</p>${rows}</div>`;
    }

    bindRecepcionesEvents() {
      this.root.find("[data-receive-pr]").on("click", async function () {
        const btn = $(this); btn.prop("disabled", true);
        try {
          const r = await api("receive_purchase", { pr_name: btn.data("receive-pr") });
          tornialum.app.toast("Recepción procesada: " + r.pr, "ok");
          await tornialum.app.loadRecepciones();
          tornialum.app.render();
        } catch (e) { btn.prop("disabled", false); tornialum.app.toast(tornialum.app.errorText(e), "error"); }
      });
    }

    // ------------------------------------------------------------------
    // Inventario / Traslados
    // ------------------------------------------------------------------
    async loadInventario() {
      const [inv, transfers, catalog] = await Promise.all([
        api("get_inventory"),
        api("get_transfers", { limit: 30 }),
        api("get_catalog", { include_zero: 1 }),
      ]);
      this.cache.inventory = inv;
      this.cache.transfers = transfers;
      this.cache.posCatalog = catalog;
    }

    inventarioHtml() {
      const rows = (this.cache.inventory || []).map((it) => {
        const stockCells = (it.warehouses || []).map((w) => `<td class="right">${w.qty} <span class="ta-small ta-muted">/ min ${w.min || 0}</span></td>`).join("");
        const pill = it.status === "agotado" ? "danger" : it.status === "bajo" ? "warn" : "ok";
        const label = it.status === "agotado" ? "Agotado" : it.status === "bajo" ? "Bajo" : "OK";
        return `<tr><td>${esc(it.name)}<br><span class="ta-small ta-muted">${esc(it.code)} · ${esc(it.group)}</span></td>${stockCells}<td class="right"><strong>${it.total_stock}</strong></td><td><span class="ta-pill ${pill}">${label}</span></td></tr>`;
      }).join("") || '<tr><td colspan="6" class="ta-muted">Sin productos</td></tr>';
      const transfers = (this.cache.transfers || []).map((t) => `<tr><td>${esc(t.name)}</td><td>${esc(t.from_warehouse)} → ${esc(t.to_warehouse)}</td><td>${esc(t.posting_date)}</td><td>${(t.items || []).map((i) => esc(i.item_name) + " × " + i.qty).join(", ")}</td></tr>`).join("") || '<tr><td colspan="4" class="ta-muted">Sin traslados</td></tr>';
      const items = (this.cache.posCatalog && this.cache.posCatalog.length ? this.cache.posCatalog : (this.cache.purchaseData || {}).items || []);
      const productOpts = items.map((i) => `<option value="${esc(i.code)}">${esc(i.name)}</option>`).join("");
      const whOpts = (this.ctx.warehouses || []).map((w) => `<option>${esc(w)}</option>`).join("");
      return `
        <div class="ta-card"><h2>Inventario</h2>
          <table class="ta-table"><thead><tr><th>Producto</th>${(this.ctx.warehouses || []).map((w) => `<th class="right">${esc(w.replace(" - T", ""))}</th>`).join("")}<th class="right">Total</th><th>Estado</th></tr></thead><tbody>${rows}</tbody></table>
        </div>
        <div class="ta-card"><h2>Traslado entre sucursales</h2>
          <div class="ta-grid ta-grid-2">
            <div class="ta-field"><label class="ta-label">Origen</label><select class="ta-select" id="ta-tr-from">${whOpts}</select></div>
            <div class="ta-field"><label class="ta-label">Destino</label><select class="ta-select" id="ta-tr-to">${whOpts}</select></div>
          </div>
          <div id="ta-tr-lines"></div>
          <button class="ta-btn secondary sm" id="ta-tr-add">+ Agregar producto</button>
          <div class="ta-field" style="margin-top:8px"><label class="ta-label">Notas</label><input class="ta-input" id="ta-tr-notes"></div>
          <button class="ta-btn" id="ta-tr-submit">Registrar traslado</button>
        </div>
        <div class="ta-card"><h2>Traslados recientes</h2><table class="ta-table"><thead><tr><th>Documento</th><th>Movimiento</th><th>Fecha</th><th>Productos</th></tr></thead><tbody>${transfers}</tbody></table></div>`;
    }

    transferLineHtml() {
      const items = (this.cache.posCatalog && this.cache.posCatalog.length ? this.cache.posCatalog : (this.cache.purchaseData || {}).items || []);
      return `<div class="ta-line-row transfer" data-tr-line>
        <div><label class="ta-label">Producto</label><select class="ta-select ta-tr-item">${items.map((i) => `<option value="${esc(i.code)}">${esc(i.name)}</option>`).join("")}</select></div>
        <div><label class="ta-label">Presentación</label><select class="ta-select ta-tr-uom"></select></div>
        <div><label class="ta-label">Cantidad</label><input class="ta-input ta-tr-qty" type="number" min="1" value="1"></div>
        <div><button class="ta-btn danger sm ta-tr-remove">×</button></div>
      </div>`;
    }

    bindInventarioEvents() {
      const app = this;
      const items = (this.cache.posCatalog && this.cache.posCatalog.length ? this.cache.posCatalog : (this.cache.purchaseData || {}).items || []);
      const refreshUoms = (row) => {
        const it = items.find((x) => x.code === row.find(".ta-tr-item").val());
        row.find(".ta-tr-uom").html(((it || {}).presentations || []).map((p) => `<option value="${esc(p.uom)}">${esc(p.uom)}</option>`).join(""));
      };
      const addLine = () => {
        const row = $(this.transferLineHtml()).appendTo(this.root.find("#ta-tr-lines"));
        row.find(".ta-tr-item").on("change", () => refreshUoms(row));
        row.find(".ta-tr-remove").on("click", () => row.remove());
        refreshUoms(row);
      };
      this.root.find("#ta-tr-add").on("click", addLine);
      addLine();
      this.root.find("#ta-tr-submit").on("click", async () => {
        const lines = [];
        this.root.find("[data-tr-line]").each(function () {
          const row = $(this);
          if (row.find(".ta-tr-item").val()) lines.push({ item_code: row.find(".ta-tr-item").val(), uom: row.find(".ta-tr-uom").val(), qty: Number(row.find(".ta-tr-qty").val() || 0) });
        });
        try {
          const r = await api("transfer_stock", { data: {
            from_warehouse: this.root.find("#ta-tr-from").val(), to_warehouse: this.root.find("#ta-tr-to").val(),
            items: lines,
          }});
          this.toast("Traslado registrado: " + r.name, "ok");
          await this.loadInventario(); this.render();
        } catch (e) { this.toast(this.errorText(e), "error"); }
      });
    }

    // ------------------------------------------------------------------
    // Productos
    // ------------------------------------------------------------------
    async loadProductos() {
      const [catalog, groups, uoms] = await Promise.all([api("get_catalog", { include_zero: 1 }), api("get_groups"), api("get_uoms")]);
      this.cache.productCatalog = catalog;
      this.cache.groups = groups;
      this.cache.uoms = uoms;
    }

    productosHtml() {
      const rows = (this.cache.productCatalog || []).map((p) => {
        const pres = (p.presentations || []).map((x) => esc(x.uom)).join(", ");
        return `<tr><td><strong>${esc(p.code)}</strong></td><td>${esc(p.name)}</td><td>${esc(p.group)}</td><td class="right">${money(p.cost)}</td><td>${pres}</td><td class="right">${p.total_stock}</td><td><button class="ta-btn secondary sm" data-edit-product="${esc(p.code)}">Editar</button></td></tr>`;
      }).join("") || '<tr><td colspan="7" class="ta-muted">Sin productos</td></tr>';
      return `<div class="ta-card"><div class="ta-row between"><h2>Productos</h2><button class="ta-btn" id="ta-new-product">+ Nuevo producto</button></div>
        <table class="ta-table"><thead><tr><th>Código</th><th>Producto</th><th>Grupo</th><th class="right">Costo</th><th>Presentaciones</th><th class="right">Stock total</th><th></th></tr></thead><tbody>${rows}</tbody></table></div>`;
    }

    bindProductosEvents() {
      this.root.find("#ta-new-product").on("click", () => this.productModal(null));
      this.root.find("[data-edit-product]").on("click", function () { tornialum.app.productModal($(this).data("edit-product")); });
    }

    productModal(code) {
      const existing = (this.cache.productCatalog || []).find((p) => p.code === code);
      const groups = (this.cache.groups || ["Herrajes", "Cerraduras y Chapas", "Tornillería", "Aluminios y Metales"]);
      const groupOpts = groups.map((g) => `<option ${existing && existing.group === g ? "selected" : ""}>${esc(g)}</option>`).join("");
      const uomList = ["Unidad", "Media docena", "Docena", "Medio ciento", "Ciento"];
      const factors = { Unidad: 1, "Media docena": 6, Docena: 12, "Medio ciento": 50, Ciento: 100 };
      const presMap = {};
      (existing ? existing.presentations || [] : [{ uom: "Unidad", prices: {} }]).forEach((p) => (presMap[p.uom] = p));
      const head = `
        <div class="ta-prod-head">
          <div></div>
          <div>Presentación</div>
          <div>Cantidad de unidades</div>
          <div>Precio Minorista (Q)</div>
          <div>Precio Mayorista (Q)</div>
        </div>`;
      const uomRows = uomList.map((u) => {
        const p = presMap[u];
        const checked = p ? "checked" : "";
        const pr = (p && p.prices) || {};
        const factorVal = p && p.factor ? p.factor : factors[u];
        const isBase = u === "Unidad";
        return `<div class="ta-prod-row" data-prod-row="${esc(u)}">
          <input type="checkbox" data-prod-uom="${esc(u)}" ${checked} title="Activar presentación">
          <label class="ta-prod-uom-label">${esc(u)}</label>
          <input class="ta-input" type="number" min="1" step="1" data-prod-factor="${esc(u)}" value="${factorVal}" title="Unidades que incluye esta presentación" ${isBase ? "readonly" : ""}>
          <div class="ta-money-input"><span>Q</span><input class="ta-input" type="number" min="0" step="0.01" placeholder="0.00" data-prod-min="${esc(u)}" value="${pr.Minorista ?? ""}" aria-label="Precio Minorista ${esc(u)}"></div>
          <div class="ta-money-input"><span>Q</span><input class="ta-input" type="number" min="0" step="0.01" placeholder="0.00" data-prod-may="${esc(u)}" value="${pr.Mayorista ?? ""}" aria-label="Precio Mayorista ${esc(u)}"></div>
        </div>`;
      }).join("");
      const body = `
        <div class="ta-grid ta-grid-3">
          <div class="ta-field"><label class="ta-label">Código</label><input class="ta-input" id="ta-prod-code" value="${esc(existing ? existing.code : "")}" ${existing ? "disabled" : ""}></div>
          <div class="ta-field"><label class="ta-label">Nombre</label><input class="ta-input" id="ta-prod-name" value="${esc(existing ? existing.name : "")}"></div>
          <div class="ta-field"><label class="ta-label">Grupo</label><select class="ta-select" id="ta-prod-group">${groupOpts}</select></div>
          <div class="ta-field"><label class="ta-label">Costo actual (Q)</label><div class="ta-money-input"><span>Q</span><input class="ta-input" id="ta-prod-cost" type="number" min="0" step="0.01" value="${existing ? existing.cost : 0}"></div></div>
          <div class="ta-field"><label class="ta-label">Stock mínimo Tienda (unidades)</label><input class="ta-input" id="ta-prod-min-t" type="number" min="0" step="1" value="${existing && existing.reorder ? ((existing.reorder["Tienda - T"] || {}).min || 0) : 0}"></div>
          <div class="ta-field"><label class="ta-label">Stock mínimo Norte (unidades)</label><input class="ta-input" id="ta-prod-min-n" type="number" min="0" step="1" value="${existing && existing.reorder ? ((existing.reorder["Tienda norte - T"] || {}).min || 0) : 0}"></div>
        </div>
        <h3 style="margin-top:6px">Presentaciones y precios</h3>
        <div class="ta-small ta-muted" style="margin-bottom:8px">Marque las presentaciones disponibles. Indique cuántas unidades incluye cada presentación y su precio en Quetzales (Q) para Minorista y Mayorista.</div>
        <div style="overflow-x:auto">
          <div class="ta-prod-table">
            ${head}
            ${uomRows}
          </div>
        </div>`;
      this.formModal(existing ? "Editar producto" : "Nuevo producto", body, "Guardar producto", async (el) => {
        const presentations = [];
        el.find("[data-prod-uom]").each(function () {
          const uom = $(this).data("prod-uom");
          if (!$(this).is(":checked")) return;
          const factor = Number(el.find(`[data-prod-factor="${uom}"]`).val() || factors[uom] || 1);
          const min = Number(el.find(`[data-prod-min="${uom}"]`).val() || 0);
          const may = Number(el.find(`[data-prod-may="${uom}"]`).val() || 0);
          presentations.push({ uom, factor, prices: { Minorista: min, Mayorista: may } });
        });
        if (!presentations.length) { this.toast("Seleccione al menos una presentación", "error"); return false; }
        try {
          await api("save_product", { data: {
            code: el.find("#ta-prod-code").val().trim(), name: el.find("#ta-prod-name").val().trim(),
            group: el.find("#ta-prod-group").val(), cost: Number(el.find("#ta-prod-cost").val() || 0),
            min_tienda: Number(el.find("#ta-prod-min-t").val() || 0), min_norte: Number(el.find("#ta-prod-min-n").val() || 0),
            presentations,
          }});
          this.toast("Producto guardado", "ok");
          await this.loadProductos(); this.render();
        } catch (e) { this.toast(this.errorText(e), "error"); return false; }
      }, { className: "wide" });
    }

    // ------------------------------------------------------------------
    // Reservas
    // ------------------------------------------------------------------
    async loadReservas() {
      const [rows, data] = await Promise.all([api("get_reservations"), api("get_reservation_form_data")]);
      this.cache.reservations = rows;
      this.cache.reservationData = data;
      if (!this.cache.posCatalog) this.cache.posCatalog = data.items || [];
      if (!this.cache.posCustomers) this.cache.posCustomers = data.customers || [];
    }

    reservasHtml() {
      const isAdmin = this.ctx.role === "admin";
      const rows = (this.cache.reservations || []).map((r) => {
        const status = r.status || "Activa";
        const active = r.docstatus === 1 && (status === "Activa" || status === "Pendiente con anticipo");
        const pill = status === "Activa" ? "blue" : status.indexOf("Pendiente") >= 0 ? "warn" : status === "Retirada" ? "ok" : status === "Cancelada" ? "danger" : status.indexOf("Cancelada") === 0 ? "warn" : "danger";
        const hasAdvance = Number(r.advance || 0) > 0;
        return `<div class="ta-list-item">
          <div style="min-width:180px"><strong>${esc(r.name)}</strong><br><span class="ta-small ta-muted">${esc(r.customer_name || r.customer)} · Retiro: ${esc(r.pickup_date)} · Límite: ${esc(r.deadline)}</span><div class="ta-small">${(r.items || []).map((i) => esc(i.item_name) + " × " + i.qty + " " + esc(i.uom)).join(" · ")}</div></div>
          <div style="text-align:right"><strong>${money(r.grand_total)}</strong><br><span class="ta-small">Anticipo: ${money(r.advance)} · Saldo: ${money(r.balance)}</span><br><span class="ta-pill ${pill}">${esc(status)}</span></div>
          <div class="ta-row" style="justify-content:flex-end">
            ${active ? `<button class="ta-btn sm" data-pickup-res="${esc(r.name)}">Retirar</button>` : ""}
            ${active && !hasAdvance ? `<button class="ta-btn danger sm" data-cancel-res="${esc(r.name)}">Cancelar</button>` : ""}
            ${isAdmin && active && hasAdvance ? `<button class="ta-btn secondary sm" data-res-action="devolver" data-res-name="${esc(r.name)}">Devolver anticipo</button>
              <button class="ta-btn secondary sm" data-res-action="aplicar" data-res-name="${esc(r.name)}">Aplicar</button>
              <button class="ta-btn secondary sm" data-res-action="conservar" data-res-name="${esc(r.name)}">Conservar</button>` : ""}
            <button class="ta-btn secondary sm" data-print-res="${esc(r.name)}">Constancia</button>
          </div>
        </div>`;
      }).join("") || '<div class="ta-empty">No hay reservas.</div>';
      return `<div class="ta-card"><div class="ta-row between"><h2>Reservas / Apartados</h2><button class="ta-btn" onclick="tornialum.app.openReservation()">+ Nueva reserva</button></div>
        <p class="ta-small ta-muted">Las reservas sin anticipo vencen en la fecha límite y liberan stock. Las que tienen anticipo no vencen automáticamente: quedan pendientes hasta que el administrador decida devolver, conservar o aplicar el anticipo.</p>${rows}</div>`;
    }

    bindReservasEvents() {
      const app = this;
      this.root.find("[data-pickup-res]").on("click", function () { app.pickupReservationModal($(this).data("pickup-res")); });
      this.root.find("[data-cancel-res]").on("click", function () {
        const name = $(this).data("cancel-res");
        frappe.confirm("¿Cancelar la reserva " + name + "?", async () => {
          try { await api("cancel_reservation", { data: { name } }); app.toast("Reserva cancelada", "ok"); await app.loadReservas(); app.render(); }
          catch (e) { app.toast(app.errorText(e), "error"); }
        });
      });
      this.root.find("[data-res-action]").on("click", function () {
        const name = $(this).data("res-name");
        const action = $(this).data("res-action");
        if (action === "devolver") {
          const modes = (app.ctx.payment_modes || []).filter((m) => m.name !== "Contra entrega").map((m) => `<option>${esc(m.name)}</option>`).join("");
          app.formModal("Devolver anticipo · " + name, `
            <p class="ta-small">La reserva se cancela, se libera el stock y se devuelve el anticipo.</p>
            <div class="ta-field"><label class="ta-label">Método de devolución</label><select class="ta-select" id="ta-resolve-mode">${modes}</select></div>`,
            "Devolver anticipo", async (el) => {
              try {
                await api("resolve_reservation_advance", { data: { name, action: "devolver", mode_of_payment: el.find("#ta-resolve-mode").val() } });
                app.toast("Anticipo devuelto", "ok");
                await app.loadReservas(); app.render();
              } catch (e) { app.toast(app.errorText(e), "error"); return false; }
            }, { className: "narrow" });
        } else {
          const label = action === "aplicar" ? "aplicar el anticipo a una venta futura" : "conservar el anticipo";
          frappe.confirm("¿Desea " + label + " y cancelar la reserva " + name + "?", async () => {
            try {
              await api("resolve_reservation_advance", { data: { name, action } });
              app.toast("Reserva actualizada", "ok");
              await app.loadReservas(); app.render();
            } catch (e) { app.toast(app.errorText(e), "error"); }
          });
        }
      });
      this.root.find("[data-print-res]").on("click", function () { frappe.utils.print("Sales Order", $(this).data("print-res"), "Constancia Reserva TorniAlum", null, "es"); });
    }

    openReservation() {
      const customers = this.cache.posCustomers || [];
      const items = (this.cache.posCatalog || []).filter((i) => Object.values(i.stock || {}).some((q) => Number(q) > 0));
      const custOpts = customers.map((c) => `<option value="${esc(c.name)}">${esc(c.name)} · ${esc(c.customer_name)}</option>`).join("");
      const itemOpts = items.map((i) => `<option value="${esc(i.code)}">${esc(i.name)}</option>`).join("");
      const body = `
        <div class="ta-grid ta-grid-2">
          <div class="ta-field"><label class="ta-label">Cliente</label><select class="ta-select" id="ta-res-customer">${custOpts}</select></div>
          <div class="ta-field"><label class="ta-label">Producto</label><select class="ta-select" id="ta-res-item">${itemOpts}</select></div>
          <div class="ta-field"><label class="ta-label">Presentación</label><select class="ta-select" id="ta-res-uom"></select></div>
          <div class="ta-field"><label class="ta-label">Cantidad</label><input class="ta-input" id="ta-res-qty" type="number" min="1" value="1"></div>
          <div class="ta-field"><label class="ta-label">Precio</label><input class="ta-input" id="ta-res-rate" type="number" step="0.01" ${this.ctx.role === "admin" ? "" : "readonly"}></div>
          <div class="ta-field"><label class="ta-label">Fecha de retiro</label><input class="ta-input" id="ta-res-pickup" type="date" value="${today()}"></div>
          <div class="ta-field"><label class="ta-label">Fecha límite</label><input class="ta-input" id="ta-res-deadline" type="date" value="${today()}"></div>
          <div class="ta-field"><label class="ta-label">Anticipo (opcional)</label><input class="ta-input" id="ta-res-advance" type="number" min="0" step="0.01" value="0"></div>
          <div class="ta-field"><label class="ta-label">Método anticipo</label><select class="ta-select" id="ta-res-advmode"><option>Efectivo</option><option>Transferencia</option></select></div>
        </div>
        <div class="ta-field"><label class="ta-label">Notas</label><input class="ta-input" id="ta-res-notes"></div>`;
      const cust = customers.find((c) => c.name === (this.pos.customer || "")) || customers[0];
      const pl = cust && cust.default_price_list === "Mayorista" ? "Mayorista" : "Minorista";
      const m = this.formModal("Nueva reserva", body, "Crear reserva", async (el) => {
        const item = items.find((x) => x.code === el.find("#ta-res-item").val());
        const uom = el.find("#ta-res-uom").val();
        const qty = Number(el.find("#ta-res-qty").val() || 0);
        const rate = Number(el.find("#ta-res-rate").val() || 0);
        if (!item || !uom || qty <= 0) { this.toast("Datos incompletos", "error"); return false; }
        try {
          const r = await api("create_reservation", { data: {
            pos_profile: this.pos.profile || this.ctx.profile,
            customer: el.find("#ta-res-customer").val(),
            items: [{ item_code: item.code, uom, qty, rate }],
            pickup_date: el.find("#ta-res-pickup").val(),
            deadline: el.find("#ta-res-deadline").val(),
            advance: Number(el.find("#ta-res-advance").val() || 0),
            advance_mode: el.find("#ta-res-advmode").val(),
            notes: el.find("#ta-res-notes").val(),
          }});
          this.toast("Reserva creada: " + r.name, "ok");
          if (this.tab === "reservas") { await this.loadReservas(); this.render(); } else { await this.loadPos(); this.render(); }
          frappe.utils.print("Sales Order", r.name, "Constancia Reserva TorniAlum", null, "es");
        } catch (e) { this.toast(this.errorText(e), "error"); return false; }
      }, { className: "wide" });
      const setUom = () => {
        const item = items.find((x) => x.code === m.el.find("#ta-res-item").val());
        if (!item) return;
        m.el.find("#ta-res-uom").html((item.presentations || []).map((p) => `<option value="${esc(p.uom)}">${esc(p.uom)}</option>`).join(""));
        const p = (item.presentations || [])[0];
        m.el.find("#ta-res-rate").val(p ? (p.prices[pl] || 0) : 0);
      };
      m.el.find("#ta-res-item").on("change", setUom);
      m.el.find("#ta-res-uom").on("change", function () {
        const item = items.find((x) => x.code === m.el.find("#ta-res-item").val());
        const p = (item.presentations || []).find((x) => x.uom === $(this).val());
        if (p) m.el.find("#ta-res-rate").val(p.prices[pl] || 0);
      });
      setUom();
    }

    pickupReservationModal(name) {
      const r = (this.cache.reservations || []).find((x) => x.name === name);
      const modes = (this.ctx.payment_modes || []).map((m) => `<option>${esc(m.name)}</option>`).join("");
      this.formModal("Retirar reserva · " + name, `
        <p>Saldo pendiente: <strong>${money(r ? r.balance : 0)}</strong></p>
        <div class="ta-field"><label class="ta-label">Método de pago del saldo</label><select class="ta-select" id="ta-pickup-mode">${modes}</select></div>
        <div class="ta-field"><label class="ta-label">Monto recibido (saldo)</label><input class="ta-input" id="ta-pickup-amount" type="number" step="0.01" value="${r ? r.balance : 0}"></div>`,
        "Entregar", async (el) => {
          try {
            const amount = Number(el.find("#ta-pickup-amount").val() || 0);
            const mode = el.find("#ta-pickup-mode").val();
            const payments = amount > 0 ? [{ mode_of_payment: mode, amount }] : [];
            const res = await api("pickup_reservation", { data: { name, pos_profile: r.pos_profile || this.ctx.profile, payments } });
            this.toast("Reserva entregada. Factura: " + res.invoice, "ok");
            await this.loadReservas(); this.render();
            this.printInvoice(res.invoice);
          } catch (e) { this.toast(this.errorText(e), "error"); return false; }
        }, { className: "narrow" });
    }

    // ------------------------------------------------------------------
    // Finanzas
    // ------------------------------------------------------------------
    async loadFinanzas() {
      this.cache.finance = await api("get_finance");
    }

    finanzasHtml() {
      const f = this.cache.finance || {};
      const balances = (f.balances || []).map((b) => `<div class="ta-stat"><div class="lbl">${esc(b.label)}</div><div class="val">${money(b.balance)}</div></div>`).join("");
      const moves = (f.movements || []).map((m) => `<tr><td>${esc(m.posting_date)}</td><td>${esc(m.name)}</td><td>${esc(m.payment_type)}</td><td>${esc(m.party_type || "")} ${esc(m.party || "")}</td><td>${esc(m.mode_of_payment || "")}</td><td class="right">${money(m.paid_amount)}</td></tr>`).join("") || '<tr><td colspan="6" class="ta-muted">Sin movimientos</td></tr>';
      return `
        <div class="ta-card"><h2>Finanzas simples</h2>
          <div class="ta-grid ta-grid-4">${balances}
            <div class="ta-stat"><div class="lbl">Ventas netas</div><div class="val">${money(f.sales_total)}</div></div>
            <div class="ta-stat"><div class="lbl">Compras</div><div class="val">${money(f.purchases_total)}</div></div>
            <div class="ta-stat"><div class="lbl">Inventario (costo)</div><div class="val">${money(f.inventory_value)}</div></div>
            <div class="ta-stat"><div class="lbl">Por cobrar</div><div class="val">${money(f.receivables)}</div></div>
            <div class="ta-stat"><div class="lbl">Por pagar</div><div class="val">${money(f.payables)}</div></div>
          </div>
        </div>
        <div class="ta-card"><h2>Movimientos recientes</h2><table class="ta-table"><thead><tr><th>Fecha</th><th>Documento</th><th>Tipo</th><th>Persona</th><th>Método</th><th class="right">Monto</th></tr></thead><tbody>${moves}</tbody></table></div>`;
    }

    bindFinanzasEvents() {}

    // ------------------------------------------------------------------
    // Mis ventas (cajero)
    // ------------------------------------------------------------------
    async loadMisVentas() {
      this.cache.mySales = await api("get_cashier_reports");
    }

    misVentasHtml() {
      const d = this.cache.mySales || {};
      const rows = (d.sales || []).map((s) => `<tr><td>${esc(s.name)}</td><td>${esc(s.posting_date)}</td><td>${esc(s.customer_name || "")}</td><td class="right">${money(s.grand_total)}</td><td class="right">${money(s.outstanding_amount)}</td><td>${esc(s.status || "")}</td></tr>`).join("") || '<tr><td colspan="6" class="ta-muted">Sin ventas</td></tr>';
      return `<div class="ta-card"><h2>Mis ventas</h2>
        <div class="ta-grid ta-grid-2">
          <div class="ta-stat"><div class="lbl">Ventas de hoy</div><div class="val">${money(d.today_total)}</div></div>
          <div class="ta-stat"><div class="lbl">Ventas del mes</div><div class="val">${money(d.month_total)}</div></div>
        </div></div>
        <div class="ta-card"><table class="ta-table"><thead><tr><th>Factura</th><th>Fecha</th><th>Cliente</th><th class="right">Total</th><th class="right">Saldo</th><th>Estado</th></tr></thead><tbody>${rows}</tbody></table></div>`;
    }

    bindMisVentasEvents() {}
  }

  frappe.provide("tornialum");
  window.tornialum = tornialum;

  frappe.pages["tornialum"] = frappe.pages["tornialum"] || {};
  frappe.pages["tornialum"].on_page_load = function (wrapper) {
    frappe.ui.make_app_page({
      parent: wrapper,
      title: "TorniAlum",
      single_column: true,
      hide_sidebar: true,
    });
    tornialum.app = new TorniAlumApp(wrapper);
  };
  frappe.pages["tornialum"].refresh = function (wrapper) {
    if (tornialum.app) {
      tornialum.app.load();
    }
  };
})();

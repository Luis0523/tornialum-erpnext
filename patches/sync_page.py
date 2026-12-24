import frappe
frappe.init(site='frontend', sites_path='/home/frappe/frappe-bench/sites')
frappe.connect()
frappe.set_user('Administrator')
frappe.flags.ignore_permissions = True
frappe.conf.developer_mode = 1
page = frappe.get_doc('Page', 'tornialum')
page.script = open('/home/frappe/frappe-bench/apps/erpnext/erpnext/selling/page/tornialum/tornialum.js').read()
page.style = open('/home/frappe/frappe-bench/apps/erpnext/erpnext/selling/page/tornialum/tornialum.css').read()
page.flags.ignore_permissions = True
page.flags.do_not_update_json = True
page.save()
frappe.db.commit()
frappe.clear_cache()
print('page sync ok, script len', len(page.script), 'style len', len(page.style))
frappe.destroy()

# Copyright (c) 2026, ERPNext RD
# License: GNU General Public License v3. See license.txt

from frappe.model.document import Document

from erpnext_rd.navegacion import limpiar_menu


class ConfiguracionDGII(Document):
	def on_update(self):
		if self.has_value_changed("menu_todas_declaraciones"):
			limpiar_menu()

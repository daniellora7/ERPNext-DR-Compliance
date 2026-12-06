# Copyright (c) 2026, ERPNext RD
# License: GNU General Public License v3. See license.txt

import frappe
from frappe.model.document import Document

DOCTYPE = "Proceso Compra DGCP"


class ProcesoCompraDGCP(Document):
	pass


def on_doctype_update():
	"""Índices de las consultas de la app (en los sitios existentes los crea el patch v0_7.indices)."""
	frappe.db.add_index(DOCTYPE, ["estado_proceso", "fecha_fin_recepcion_ofertas"])

"""Índices de procesos de la DGCP y de la captura de compras en los sitios que ya existían (en los nuevos
los crea on_doctype_update de cada DocType)."""

from erpnext_rd.captura_compras.doctype.captura_compra import captura_compra
from erpnext_rd.licitaciones.doctype.empresa_proceso_dgcp import empresa_proceso_dgcp
from erpnext_rd.licitaciones.doctype.proceso_compra_dgcp import proceso_compra_dgcp


def execute():
	for modulo in (proceso_compra_dgcp, empresa_proceso_dgcp, captura_compra):
		modulo.on_doctype_update()

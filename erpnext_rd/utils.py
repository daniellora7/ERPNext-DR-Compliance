"""Funciones pequeñas que usan varios módulos de la app."""

import re
import unicodedata

import frappe
from frappe import _
from frappe.utils import getdate


def sin_tildes(texto: str | None) -> str:
	"""Minúsculas sin tildes, para comparar palabras."""
	normal = unicodedata.normalize("NFD", texto or "")
	return "".join(c for c in normal if unicodedata.category(c) != "Mn").lower()


def es_si(valor) -> int:
	"""1 si el valor es «Sí» o «Si» (APIs de la DGCP), 0 en otro caso."""
	return 1 if str(valor or "").strip().lower() in ("si", "sí") else 0


def fecha_dma(texto: str | None):
	"""dd-mm-aaaa (o con /) -> fecha. None si no es una fecha."""
	if not texto:
		return None
	try:
		dia, mes, anio = re.split(r"[-/]", texto.strip())
		return getdate(f"{anio}-{mes}-{dia}")
	except ValueError:
		return None


def archivo_subido(file_url: str):
	"""El archivo que el usuario de la sesión acaba de subir: suyo y sin adjuntar a otro documento.

	Los métodos que reciben un `file_url` del navegador lo usan para no leer archivos privados ajenos."""
	if not isinstance(file_url, str) or not file_url:
		frappe.throw(_("No se encontró el archivo subido."))
	nombre = frappe.db.get_value(
		"File",
		{"file_url": file_url, "owner": frappe.session.user, "attached_to_name": ("is", "not set")},
	)
	if not nombre:
		frappe.throw(_("No se encontró el archivo subido."), frappe.PermissionError)
	return frappe.get_doc("File", nombre)


def url_web(valor: str | None) -> str | None:
	"""La URL si es http o https; None en otro caso. Las URLs de APIs externas van a enlaces de la
	interfaz: un «javascript:» correría código en la sesión del usuario."""
	valor = (valor or "").strip()
	return valor if valor.lower().startswith(("https://", "http://")) else None

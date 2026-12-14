"""Columnas oficiales de los formatos 606/607/608/609 y generación del archivo TXT para la OFV.

TXT: primera línea `<formato>|<RNC>|<AAAAMM>|<cantidad de registros>`, luego un registro por
línea con los campos separados por "|", montos con punto decimal y 2 decimales, fechas
AAAAMMDD y campos sin dato vacíos. Nombre: DGII_F_<formato>_<RNC>_<AAAAMM>.TXT.
"""

import base64

import frappe
from frappe import _
from frappe.utils import cint, escape_html, flt

from erpnext_rd.dgii_fiscal.ncf import es_empresa_rd
from erpnext_rd.dgii_reportes import datos

# clave, etiqueta, tipo (Data = texto, Currency = monto)
COLUMNAS = {
	"606": [
		("rnc_cedula", "RNC o Cédula", "Data"),
		("tipo_id", "Tipo Id", "Data"),
		("tipo_bienes_servicios", "Tipo Bienes y Servicios", "Data"),
		("ncf", "NCF", "Data"),
		("ncf_modificado", "NCF o Documento Modificado", "Data"),
		("fecha_comprobante", "Fecha Comprobante", "Data"),
		("fecha_pago", "Fecha Pago", "Data"),
		("monto_servicios", "Monto Facturado en Servicios", "Currency"),
		("monto_bienes", "Monto Facturado en Bienes", "Currency"),
		("total_monto_facturado", "Total Monto Facturado", "Currency"),
		("itbis_facturado", "ITBIS Facturado", "Currency"),
		("itbis_retenido", "ITBIS Retenido", "Currency"),
		("itbis_proporcionalidad", "ITBIS sujeto a Proporcionalidad (Art. 349)", "Currency"),
		("itbis_costo", "ITBIS llevado al Costo", "Currency"),
		("itbis_adelantar", "ITBIS por Adelantar", "Currency"),
		("itbis_percibido", "ITBIS percibido en compras", "Currency"),
		("tipo_retencion_isr", "Tipo de Retención en ISR", "Data"),
		("monto_retencion_renta", "Monto Retención Renta", "Currency"),
		("isr_percibido", "ISR Percibido en compras", "Currency"),
		("isc", "Impuesto Selectivo al Consumo", "Currency"),
		("otros_impuestos", "Otros Impuestos/Tasas", "Currency"),
		("propina_legal", "Monto Propina Legal", "Currency"),
		("forma_pago", "Forma de Pago", "Data"),
	],
	"607": [
		("rnc_cedula", "RNC/Cédula o Pasaporte", "Data"),
		("tipo_id", "Tipo Identificación", "Data"),
		("ncf", "Número Comprobante Fiscal", "Data"),
		("ncf_modificado", "Número Comprobante Fiscal Modificado", "Data"),
		("tipo_ingreso", "Tipo de Ingreso", "Data"),
		("fecha_comprobante", "Fecha Comprobante", "Data"),
		("fecha_retencion", "Fecha de Retención", "Data"),
		("monto_facturado", "Monto Facturado", "Currency"),
		("itbis_facturado", "ITBIS Facturado", "Currency"),
		("itbis_retenido_terceros", "ITBIS Retenido por Terceros", "Currency"),
		("itbis_percibido", "ITBIS Percibido", "Currency"),
		("retencion_renta_terceros", "Retención Renta por Terceros", "Currency"),
		("isr_percibido", "ISR Percibido", "Currency"),
		("isc", "Impuesto Selectivo al Consumo", "Currency"),
		("otros_impuestos", "Otros Impuestos/Tasas", "Currency"),
		("propina_legal", "Monto Propina Legal", "Currency"),
		("efectivo", "Efectivo", "Currency"),
		("cheque_transferencia", "Cheque/Transferencia/Depósito", "Currency"),
		("tarjeta", "Tarjeta Débito/Crédito", "Currency"),
		("venta_credito", "Venta a Crédito", "Currency"),
		("bonos", "Bonos o Certificados de Regalo", "Currency"),
		("permuta", "Permuta", "Currency"),
		("otras_formas", "Otras Formas de Ventas", "Currency"),
	],
	"608": [
		("ncf", "Número de Comprobante Fiscal", "Data"),
		("fecha_comprobante", "Fecha de Comprobante", "Data"),
		("tipo_anulacion", "Tipo de Anulación", "Data"),
	],
	"609": [
		("razon_social", "Razón Social", "Data"),
		("tipo_id_tributaria", "Tipo ID Tributaria", "Data"),
		("id_tributaria", "ID Tributaria", "Data"),
		("pais_destino", "País de Destino", "Data"),
		("tipo_servicio", "Tipo de Servicio Adquirido", "Data"),
		("detalle_servicio", "Detalle del Servicio Adquirido", "Data"),
		("parte_relacionada", "Parte Relacionada", "Data"),
		("numero_documento", "Número de Documento", "Data"),
		("fecha_documento", "Fecha de Documento", "Data"),
		("monto_facturado", "Monto Facturado", "Currency"),
		("fecha_retencion_isr", "Fecha de Retención ISR", "Data"),
		("renta_presunta", "Renta Presunta", "Currency"),
		("isr_retenido", "ISR Retenido", "Currency"),
	],
}

GENERADORES = {
	"606": datos.datos_606,
	"607": datos.datos_607,
	"608": datos.datos_608,
	"609": datos.datos_609,
}

ROLES = ("Accounts Manager", "Accounts User", "System Manager")


def obtener(formato: str, company: str, anio, mes) -> list[dict]:
	if formato not in GENERADORES:
		frappe.throw(_("Formato desconocido: {0}").format(formato))
	if not (company and cint(anio) and 1 <= cint(mes) <= 12):
		frappe.throw(_("Indique empresa, año y mes"))
	if not es_empresa_rd(company):
		frappe.throw(_("Los formatos DGII solo aplican a empresas de República Dominicana"))
	filas = GENERADORES[formato](company, cint(anio), cint(mes))
	marcar_duplicados(formato, filas)
	return filas


# Clave que la DGII no acepta repetida en un mismo envío
CLAVE_UNICA = {
	"606": ("rnc_cedula", "ncf"),
	"607": ("ncf",),
	"608": ("ncf",),
}


def marcar_duplicados(formato: str, filas: list[dict]):
	"""Agrega un aviso a los registros cuyo NCF se repite en el período (el validador de la DGII los
	rechaza). Un comprobante informado de nuevo por retención reemplaza al del mes original, así que
	solo cuenta dentro del mismo envío."""
	campos = CLAVE_UNICA.get(formato)
	if not campos:
		return
	vistos = {}
	for fila in filas:
		if formato == "607" and not fila.get("_en_txt", True):
			continue
		clave = tuple(fila.get(c) for c in campos)
		if not clave[-1]:
			continue
		vistos.setdefault(clave, []).append(fila)
	for repetidas in vistos.values():
		if len(repetidas) < 2:
			continue
		documentos = ", ".join(f["_documento"] for f in repetidas)
		for fila in repetidas:
			aviso = _("NCF duplicado en el período ({0})").format(documentos)
			fila["_avisos"] = "; ".join(a for a in (fila.get("_avisos"), aviso) if a)


def _valor(valor, tipo: str) -> str:
	if tipo == "Currency":
		return "" if valor is None else f"{abs(flt(valor)):.2f}"
	return str(valor or "").replace("|", " ").strip()


def _registros(formato: str, company: str, anio, mes) -> tuple[list[dict], list[dict], str, str]:
	"""(todas las filas, filas que van en el envío, RNC de la empresa, período AAAAMM)."""
	todas = obtener(formato, company, anio, mes)
	filas = [f for f in todas if f["_en_txt"]] if formato == "607" else todas
	if not filas:
		frappe.throw(
			_(
				"No hay registros para el {0} de este período. Si no tuvo operaciones, preséntelo "
				"como declaración en cero en la Oficina Virtual (Declaraciones Juradas → Declaraciones en Cero)."
			).format(formato),
			title=_("Sin registros"),
		)

	rnc = datos.rnc_empresa(company)
	if not rnc:
		frappe.throw(_("La empresa {0} no tiene RNC (ID Fiscal)").format(company))

	return todas, filas, rnc, f"{cint(anio):04d}{cint(mes):02d}"


def generar_txt(formato: str, company: str, anio, mes) -> tuple[str, str]:
	"""Devuelve (nombre de archivo, contenido) del TXT para la Oficina Virtual."""
	_todas, filas, rnc, periodo = _registros(formato, company, anio, mes)
	columnas = COLUMNAS[formato]
	lineas = [f"{formato}|{rnc}|{periodo}|{len(filas)}"]
	for fila in filas:
		lineas.append("|".join(_valor(fila.get(clave), tipo) for clave, _etiqueta, tipo in columnas))

	return f"DGII_F_{formato}_{rnc}_{periodo}.TXT", "\r\n".join(lineas) + "\r\n"


# Totales del «Resumen General de Facturas de Consumo» de la OFV (607)
CAMPOS_CONSUMO = (
	("monto_facturado", "Monto facturado"),
	("itbis_facturado", "ITBIS facturado"),
	("isc", "Impuesto selectivo"),
	("otros_impuestos", "Otros impuestos"),
	("propina_legal", "Propina legal"),
	("efectivo", "Efectivo"),
	("cheque_transferencia", "Cheque / transferencia / depósito"),
	("tarjeta", "Tarjeta débito / crédito"),
	("venta_credito", "Venta a crédito"),
	("bonos", "Bonos o certificados de regalo"),
	("permuta", "Permuta"),
	("otras_formas", "Otras formas de venta"),
)

TITULOS = {
	"606": "Compras de Bienes y Servicios",
	"607": "Ventas de Bienes y Servicios",
	"608": "Comprobantes Anulados",
	"609": "Pagos al Exterior",
}
FILA_ENCABEZADO = 8  # fila de los títulos de columna; el detalle empieza debajo


def generar_excel(formato: str, company: str, anio, mes) -> tuple[str, bytes]:
	"""Devuelve (nombre de archivo, contenido) de un Excel para revisar e imprimir el formato.

	Lleva los mismos registros y valores que el TXT, con las columnas en el orden de la herramienta
	de envío de la DGII (se pueden copiar en bloque y pegar en ella). Después van el documento del
	ERP y las observaciones, que no forman parte del formato."""
	from io import BytesIO

	from openpyxl import Workbook

	todas, filas, rnc, periodo = _registros(formato, company, anio, mes)
	libro = Workbook()
	hoja = libro.active
	hoja.title = _("Formato {0}").format(formato)
	_hoja_formato(hoja, formato, company, rnc, periodo, filas)
	if formato == "607":
		_hoja_consumo(libro.create_sheet(_("Resumen de consumo")), datos.resumen_consumo(todas))

	salida = BytesIO()
	libro.save(salida)
	return f"DGII_F_{formato}_{rnc}_{periodo}.xlsx", salida.getvalue()


def _hoja_formato(hoja, formato: str, company: str, rnc: str, periodo: str, filas: list[dict]):
	from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
	from openpyxl.utils import get_column_letter

	columnas = COLUMNAS[formato]
	gris = Font(color="666666", italic=True)
	negrita = Font(bold=True)

	hoja["A1"] = _("Formato de Envío {0}: {1}").format(formato, _(TITULOS[formato]))
	hoja["A1"].font = Font(bold=True, size=14)
	hoja["A2"] = company
	encabezado = ((_("RNC o Cédula"), rnc), (_("Período"), periodo), (_("Cantidad de registros"), len(filas)))
	for i, (etiqueta, valor) in enumerate(encabezado, start=3):
		hoja.cell(i, 1, etiqueta).font = negrita
		hoja.cell(i, 2, valor).alignment = Alignment(horizontal="left")
	hoja["A6"] = _(
		"Mismos datos que el TXT del ERP, en el orden de columnas de la herramienta de envío de la DGII. "
		"Si un dato está mal, corríjalo en la factura y vuelva a descargar: así el formato coincide con la contabilidad."
	)
	hoja["A6"].font = gris

	titulos = [_(etiqueta) for _clave, etiqueta, _tipo in columnas] + [
		_("Documento en el ERP"),
		_("Observaciones"),
	]
	fondo = PatternFill("solid", fgColor="E8E8E8")
	linea = Border(bottom=Side(style="thin", color="999999"))
	for c, titulo in enumerate(titulos, start=1):
		celda = hoja.cell(FILA_ENCABEZADO, c, titulo)
		celda.font = negrita
		celda.fill = fondo
		celda.border = linea
		celda.alignment = Alignment(wrap_text=True, vertical="center")
		hoja.column_dimensions[get_column_letter(c)].width = 18
	hoja.column_dimensions["A"].width = 22  # también lleva las etiquetas del encabezado
	hoja.column_dimensions[get_column_letter(len(titulos) - 1)].width = 24
	hoja.column_dimensions[get_column_letter(len(titulos))].width = 70
	hoja.row_dimensions[FILA_ENCABEZADO].height = 48

	aviso = PatternFill("solid", fgColor="FFF1D6")
	for r, fila in enumerate(filas, start=FILA_ENCABEZADO + 1):
		for c, (clave, _etiqueta, tipo) in enumerate(columnas, start=1):
			valor = fila.get(clave)
			if tipo == "Currency":
				celda = hoja.cell(r, c, None if valor is None else abs(flt(valor, 2)))
				celda.number_format = "#,##0.00"
			else:
				# Texto: conserva los ceros a la izquierda de códigos, RNC y fechas AAAAMMDD
				celda = hoja.cell(r, c, _valor(valor, tipo) or None)
				celda.number_format = "@"
		hoja.cell(r, len(columnas) + 1, fila.get("_documento"))
		if fila.get("_avisos"):
			celda = hoja.cell(r, len(columnas) + 2, fila["_avisos"])
			celda.fill = aviso

	montos = [c for c, (_clave, _etiqueta, tipo) in enumerate(columnas, start=1) if tipo == "Currency"]
	if montos:
		r = FILA_ENCABEZADO + len(filas) + 1
		hoja.cell(r, 1, _("Totales")).font = negrita
		for c in montos:
			letra = get_column_letter(c)
			celda = hoja.cell(r, c, f"=SUM({letra}{FILA_ENCABEZADO + 1}:{letra}{r - 1})")
			celda.font = negrita
			celda.number_format = "#,##0.00"
			celda.border = Border(top=Side(style="thin", color="999999"))

	hoja.freeze_panes = hoja.cell(FILA_ENCABEZADO + 1, 1)
	hoja.print_title_rows = f"{FILA_ENCABEZADO}:{FILA_ENCABEZADO}"
	hoja.page_setup.orientation = "landscape"
	hoja.page_setup.paperSize = hoja.PAPERSIZE_LETTER
	hoja.page_setup.fitToWidth = 1
	hoja.page_setup.fitToHeight = 0
	hoja.sheet_properties.pageSetUpPr.fitToPage = True
	hoja.oddFooter.center.text = _("Página &P de &N")


def _hoja_consumo(hoja, resumen: dict):
	"""Totales de las facturas de consumo que no van en el TXT (se digitan en la OFV)."""
	from openpyxl.styles import Font

	hoja["A1"] = _("Resumen General de Facturas de Consumo (F.C.) para la Oficina Virtual")
	hoja["A1"].font = Font(bold=True, size=14)
	hoja["A2"] = _(
		"Las facturas de consumo menores a RD$250,000 no van en el TXT: digite estos totales al enviar el 607."
	)
	hoja["A2"].font = Font(color="666666", italic=True)
	hoja.append([])
	hoja.append([_("Cantidad de facturas de consumo"), cint(resumen["cantidad"])])
	for clave, etiqueta in CAMPOS_CONSUMO:
		hoja.append([_(etiqueta), flt(resumen[clave], 2)])
		hoja.cell(hoja.max_row, 2).number_format = "#,##0.00"
	hoja.column_dimensions["A"].width = 40
	hoja.column_dimensions["B"].width = 18


GENERAR = {"txt": generar_txt, "xlsx": generar_excel}
NOMBRE_ARCHIVO = {"txt": "TXT", "xlsx": "Excel"}


@frappe.whitelist()
def descargar_txt(formato: str, company: str, anio: int, mes: int):
	frappe.only_for(ROLES)
	frappe.has_permission("Company", doc=company, throw=True)
	nombre, contenido = generar_txt(formato, company, anio, mes)
	frappe.response["filename"] = nombre
	frappe.response["filecontent"] = contenido.encode("utf-8")
	frappe.response["type"] = "download"


# Unos 4 ms por factura (EVALUACION-2026-11): por encima de esto el TXT se genera en la cola
# `long` para no tener un worker web ocupado más de unos 8 segundos.
FACTURAS_EN_LINEA = 2000
DOCTYPES_DEL_FORMATO = {
	"606": ("Purchase Invoice",),
	"607": ("Sales Invoice", "POS Invoice"),
	"609": ("Purchase Invoice",),
}


def facturas_del_periodo(formato: str, company: str, anio, mes) -> int:
	"""El 608 no abre las facturas: siempre es rápido."""
	desde, hasta = datos.rango(cint(anio), cint(mes))
	filtros = {"company": company, "docstatus": 1, "posting_date": ("between", (desde, hasta))}
	return sum(frappe.db.count(doctype, filtros) for doctype in DOCTYPES_DEL_FORMATO.get(formato, ()))


@frappe.whitelist(methods=["POST"])
def preparar_archivo(formato: str, company: str, anio: int, mes: int, tipo: str = "txt") -> dict:
	"""Con pocas facturas devuelve el archivo (`nombre` y `contenido`; el Excel, en base64). Con
	muchas, encola la generación y avisa al usuario cuando el archivo está listo."""
	frappe.only_for(ROLES)
	frappe.has_permission("Company", doc=company, throw=True)
	if formato not in GENERADORES:
		frappe.throw(_("Formato desconocido: {0}").format(formato))
	if tipo not in GENERAR:
		frappe.throw(_("Tipo de archivo desconocido: {0}").format(tipo))
	if facturas_del_periodo(formato, company, anio, mes) <= FACTURAS_EN_LINEA:
		nombre, contenido = GENERAR[tipo](formato, company, anio, mes)
		if isinstance(contenido, bytes):
			contenido = base64.b64encode(contenido).decode()
		return {"en_cola": False, "nombre": nombre, "contenido": contenido}

	frappe.enqueue(
		"erpnext_rd.dgii_reportes.formatos.generar_en_cola",
		queue="long",
		timeout=1500,
		job_id=f"{tipo}-dgii-{formato}-{company}-{cint(anio)}-{cint(mes)}",
		deduplicate=True,
		formato=formato,
		company=company,
		anio=cint(anio),
		mes=cint(mes),
		usuario=frappe.session.user,
		tipo=tipo,
	)
	return {"en_cola": True}


@frappe.whitelist(methods=["POST"])
def preparar_txt(formato: str, company: str, anio: int, mes: int) -> dict:
	"""Compatibilidad: usar `preparar_archivo`."""
	return preparar_archivo(formato, company, anio, mes, "txt")


def generar_en_cola(formato: str, company: str, anio: int, mes: int, usuario: str, tipo: str = "txt"):
	"""Guarda el archivo como privado de la empresa (reemplaza el del mismo período) y lo avisa
	con una notificación y un mensaje en pantalla."""
	try:
		nombre, contenido = GENERAR[tipo](formato, company, anio, mes)
	except frappe.ValidationError as e:
		_avisar(usuario, _("No se generó el {0} del {1}").format(NOMBRE_ARCHIVO[tipo], formato), str(e))
		return

	for anterior in archivos_generados(company, nombre):
		frappe.delete_doc("File", anterior, ignore_permissions=True)
	archivo = frappe.get_doc(
		{
			"doctype": "File",
			"file_name": nombre,
			"content": contenido,
			"is_private": 1,
			"attached_to_doctype": "Company",
			"attached_to_name": company,
		}
	).insert(ignore_permissions=True)

	# El nombre guardado puede llevar sufijo; el del atributo es el oficial de la DGII.
	enlace = '<a href="{0}" download="{1}">{1}</a>'.format(escape_html(archivo.file_url), escape_html(nombre))
	_avisar(
		usuario,
		_("{0} del {1} listo").format(NOMBRE_ARCHIVO[tipo], formato),
		_("Descargue {0}. También queda en los adjuntos de la empresa {1}.").format(
			enlace, escape_html(company)
		),
		archivo.name,
	)


def generar_txt_en_cola(formato: str, company: str, anio: int, mes: int, usuario: str):
	"""Compatibilidad con trabajos ya encolados: usar `generar_en_cola`."""
	generar_en_cola(formato, company, anio, mes, usuario, "txt")


def archivos_generados(company: str, nombre: str) -> list[str]:
	"""Frappe le agrega un sufijo al nombre si ya hay un archivo igual en el disco (otra empresa
	con el mismo RNC y período, o uno huérfano), por eso se busca por el comienzo del nombre."""
	base, extension = nombre.rsplit(".", 1)
	return frappe.get_all(
		"File",
		filters={
			"attached_to_doctype": "Company",
			"attached_to_name": company,
			"file_name": ("like", f"{base}%.{extension}"),
		},
		pluck="name",
	)


def _avisar(usuario: str, asunto: str, mensaje: str, archivo: str | None = None):
	frappe.get_doc(
		{
			"doctype": "Notification Log",
			"for_user": usuario,
			"type": "Alert",
			"subject": asunto,
			"email_content": mensaje,
			"document_type": "File" if archivo else None,
			"document_name": archivo,
		}
	).insert(ignore_permissions=True)
	frappe.publish_realtime("msgprint", {"title": asunto, "message": mensaje}, user=usuario)


# ---------------------------------------------------------------------------
# Apoyo a los Script Reports
# ---------------------------------------------------------------------------


def columnas_reporte(formato: str) -> list[dict]:
	columnas = [
		{
			"fieldname": "_documento",
			"label": _("Documento"),
			"fieldtype": "Dynamic Link",
			"options": "_doctype",
			"width": 170,
		},
	]
	for clave, etiqueta, tipo in COLUMNAS[formato]:
		columnas.append(
			{
				"fieldname": clave,
				"label": _(etiqueta),
				"fieldtype": tipo,
				"width": 130 if tipo == "Currency" else 120,
			}
		)
	if formato == "607":
		columnas.append({"fieldname": "_en_txt", "label": _("En TXT"), "fieldtype": "Check", "width": 70})
	columnas.append({"fieldname": "_avisos", "label": _("Observaciones"), "fieldtype": "Data", "width": 320})
	columnas.append(
		{"fieldname": "_doctype", "label": _("Tipo de documento"), "fieldtype": "Data", "hidden": 1}
	)
	return columnas


def ejecutar_reporte(formato: str, filters: dict | None):
	filters = frappe._dict(filters or {})
	if not (filters.company and filters.anio and filters.mes):
		return columnas_reporte(formato), []

	filas = obtener(formato, filters.company, filters.anio, filters.mes)
	en_txt = [f for f in filas if f.get("_en_txt", True)]
	con_avisos = sum(1 for f in filas if f.get("_avisos"))

	resumen = [
		{"label": _("Registros en el TXT"), "value": len(en_txt), "datatype": "Int", "indicator": "Blue"},
		{
			"label": _("Registros con observaciones"),
			"value": con_avisos,
			"datatype": "Int",
			"indicator": "Orange" if con_avisos else "Green",
		},
	]
	mensaje = None

	if formato == "606":
		resumen += [
			_total("Total facturado", en_txt, "total_monto_facturado"),
			_total("ITBIS facturado", en_txt, "itbis_facturado"),
			_total("ITBIS retenido", en_txt, "itbis_retenido"),
			_total("ISR retenido", en_txt, "monto_retencion_renta"),
		]
	elif formato == "607":
		resumen += [
			_total("Monto facturado (TXT)", en_txt, "monto_facturado"),
			_total("ITBIS facturado (TXT)", en_txt, "itbis_facturado"),
		]
		mensaje = _mensaje_consumo(datos.resumen_consumo(filas))
	elif formato == "609":
		resumen += [
			_total("Monto pagado al exterior", en_txt, "monto_facturado"),
			_total("ISR retenido", en_txt, "isr_retenido"),
		]

	return columnas_reporte(formato), filas, mensaje, None, resumen


def _total(etiqueta: str, filas: list[dict], clave: str) -> dict:
	return {
		"label": _(etiqueta),
		"value": sum(flt(f.get(clave)) for f in filas),
		"datatype": "Currency",
		"indicator": "Blue",
	}


def _mensaje_consumo(resumen: dict) -> str:
	if not resumen["cantidad"]:
		return _("No hay facturas de consumo menores a RD$250,000 en el período (resumen de la OFV en cero).")
	filas = [(_("Cantidad de facturas de consumo"), f"{resumen['cantidad']}")]
	filas += [(_(etiqueta), resumen[clave]) for clave, etiqueta in CAMPOS_CONSUMO]

	# Colores con los tokens de frappe-ui que usa el escritorio v16 (se adaptan al modo oscuro)
	def celda(i: int) -> str:
		return "padding:6px 12px" + (";border-top:1px solid var(--outline-gray-1)" if i else "")

	celdas = "".join(
		f"<tr><td style='{celda(i)};color:var(--ink-gray-6)'>{etiqueta}</td>"
		f"<td style='{celda(i)};text-align:right;color:var(--ink-gray-8);font-variant-numeric:tabular-nums'>"
		f"{valor if isinstance(valor, str) else frappe.format(valor, 'Currency')}</td></tr>"
		for i, (etiqueta, valor) in enumerate(filas)
	)
	return (
		f"<div style='font-weight:600;color:var(--ink-gray-8)'>"
		f"{_('Resumen General de Facturas de Consumo (F.C.) para la Oficina Virtual')}</div>"
		f"<p style='color:var(--ink-gray-5);margin:4px 0 10px'>"
		f"{_('Las facturas de consumo menores a RD$250,000 no van en el TXT: digite estos totales en el módulo de resumen al enviar el 607.')}</p>"
		"<table style='width:100%;max-width:520px;border:1px solid var(--outline-gray-2);"
		f"border-radius:8px;border-collapse:separate;border-spacing:0;overflow:hidden'>{celdas}</table>"
	)

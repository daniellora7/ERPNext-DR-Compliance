"""Buscar licitaciones (Fase 10.7): consulta los procesos de la DGCP en el momento, sin perfil de proveedor.

No guarda nada: los resultados vienen de la API y quedan en caché 30 minutos (la DGCP actualiza sus
datos 4 veces al día). «Seguir» guarda un proceso como *Proceso Compra DGCP* de una empresa: desde ahí
entra en la sincronización, las alertas de cierre y se puede crear la oferta.

La API falla siempre en algunos días (registros dañados en la DGCP, ver `api_dgcp.procesos_entre`).
Si un día falla con el filtro de estado, se pide sin él y el estado se filtra aquí; los días que siguen
fallando se muestran en la pantalla.
"""

import hashlib
import json
import re
from datetime import timedelta

import frappe
from frappe import _
from frappe.utils import cint, getdate, now_datetime, today

from erpnext_rd.licitaciones import api_dgcp, procesos
from erpnext_rd.licitaciones.alertas import sin_tildes

DOCTYPE = procesos.DOCTYPE
ROLES = ("Sales Manager", "Sales User", "System Manager")
ROLES_SEGUIR = ("Sales Manager", "System Manager")
PUBLICADO = "Proceso publicado"
# Los abiertos: publicados en los últimos 60 días (las licitaciones públicas reciben ofertas ~30 a 45 días)
DIAS_ABIERTOS = 60
# Todos los estados: hasta 30 días hacia atrás (unas 9,000 filas)
PERIODOS = (7, 15, 30)
MAXIMO_RESULTADOS = 200
CACHE_SEGUNDOS = 30 * 60
FAMILIA_UNSPSC = re.compile(r"^\d{4}0000$")
CAMPOS = (
	"codigo_proceso",
	"titulo",
	"descripcion",
	"unidad_compra",
	"codigo_unidad_compra",
	"modalidad",
	"objeto_proceso",
	"estado_proceso",
	"monto_estimado",
	"divisa",
	"dirigido_mipymes",
	"fecha_publicacion",
	"fecha_fin_recepcion_ofertas",
	"url",
)


def _en_cache(clave: str, calcular):
	"""Valor en Redis por 30 minutos, compartido por todos los usuarios del sitio."""
	clave = "erpnext_rd:buscar_licitaciones:" + hashlib.sha1(clave.encode()).hexdigest()
	valor = frappe.cache.get_value(clave)
	if valor is None:
		valor = calcular()
		frappe.cache.set_value(clave, valor, expires_in_sec=CACHE_SEGUNDOS)
	return valor


def _resumir(fila: dict) -> dict:
	resumen = {campo: fila.get(campo) for campo in CAMPOS}
	for campo in ("fecha_publicacion", "fecha_fin_recepcion_ofertas"):
		fecha = procesos.fecha_local(fila.get(campo))
		resumen[campo] = fecha.isoformat(sep=" ") if fecha else None
	resumen["dirigido_mipymes"] = procesos._si(fila.get("dirigido_mipymes"))
	return resumen


def procesos_api(abiertos: bool, dias: int, unidad: int | None) -> dict:
	"""{"filas": procesos resumidos, "fallidos": días que la API no entregó}, en caché 30 minutos."""
	hoy = getdate(today())
	desde = hoy - timedelta(days=DIAS_ABIERTOS if abiertos else dias)
	filtros = {"unidad_compra": unidad} if unidad else {}

	def calcular():
		if abiertos:
			filas, fallidos = api_dgcp.procesos_entre(desde, hoy, estado=PUBLICADO, **filtros)
			# Con el filtro de estado fallan más días: esos se piden sin él
			for dia in list(fallidos):
				otras, siguen = api_dgcp.procesos_entre(dia, dia, **filtros)
				if not siguen:
					fallidos.remove(dia)
					filas += [f for f in otras if f.get("estado_proceso") == PUBLICADO]
		else:
			filas, fallidos = api_dgcp.procesos_entre(desde, hoy, **filtros)
		resumen = {f["codigo_proceso"]: _resumir(f) for f in filas if f.get("codigo_proceso")}
		return {"filas": list(resumen.values()), "fallidos": [d.isoformat() for d in sorted(fallidos)]}

	return _en_cache(json.dumps([str(hoy), abiertos, dias, unidad]), calcular)


def codigos_de_familia(familia: str, dias: int) -> set[str]:
	corte = now_datetime() - timedelta(days=dias)
	clave = json.dumps(["familia", familia, today(), dias])
	return set(_en_cache(clave, lambda: sorted(procesos.codigos_por_familia(familia, corte))))


def filtrar(
	filas: list[dict],
	texto: str | None = None,
	modalidad: str | None = None,
	codigos: set[str] | None = None,
	abiertos: bool = False,
	ahora=None,
) -> list[dict]:
	"""Filtros que la API no hace: palabras (todas, sin tildes ni mayúsculas), modalidad, familia y que
	todavía reciban ofertas."""
	palabras = sin_tildes(texto).split()
	ahora = str(ahora or now_datetime())
	resultado = []
	for f in filas:
		if codigos is not None and f["codigo_proceso"] not in codigos:
			continue
		if modalidad and f.get("modalidad") != modalidad:
			continue
		if abiertos and f.get("fecha_fin_recepcion_ofertas") and f["fecha_fin_recepcion_ofertas"] < ahora:
			continue
		if palabras:
			contenido = sin_tildes(f"{f.get('titulo')} {f.get('descripcion')} {f.get('unidad_compra')}")
			if not all(p in contenido for p in palabras):
				continue
		resultado.append(f)
	if abiertos:
		resultado.sort(key=lambda f: f.get("fecha_fin_recepcion_ofertas") or "9999")
	else:
		resultado.sort(key=lambda f: f.get("fecha_publicacion") or "", reverse=True)
	return resultado


@frappe.whitelist()
def contexto() -> dict:
	"""Empresas, familias de sus perfiles e instituciones para los filtros de la pantalla."""
	frappe.only_for(ROLES)
	empresas = frappe.get_list(
		"Company", filters={"country": "Dominican Republic"}, fields=["name", "company_name"], order_by="name"
	)
	nombres = [e.name for e in empresas]
	predeterminada = frappe.defaults.get_user_default("Company")
	familias = frappe.get_all(
		"Rubro Proveedor Estado",
		filters={"parenttype": "Perfil Proveedor Estado", "parent": ("in", nombres or [""])},
		fields=["parent", "familia_unspsc", "descripcion"],
		order_by="familia_unspsc",
	)
	return {
		"empresas": empresas,
		"empresa": predeterminada if predeterminada in nombres else (nombres[0] if nombres else None),
		"familias": familias,
		"instituciones": instituciones(),
		"periodos": PERIODOS,
		"puede_seguir": bool(set(ROLES_SEGUIR) & set(frappe.get_roles())),
	}


def instituciones() -> list[dict]:
	"""Las instituciones activas de la DGCP (unas 770), en caché un día. Vacío si la API no responde."""

	def calcular():
		filas = api_dgcp.todas("unidades_compra")
		return sorted(
			(
				{"codigo": f["codigo_unidad_compra"], "nombre": f["unidad_compra"]}
				for f in filas
				if f.get("codigo_unidad_compra") and (f.get("estado") or "").upper() == "ACTIVA"
			),
			key=lambda f: sin_tildes(f["nombre"]),
		)

	clave = "erpnext_rd:buscar_licitaciones:instituciones"
	valor = frappe.cache.get_value(clave)
	if valor is None:
		try:
			valor = calcular()
		except (api_dgcp.ErrorAPIDGCP, OSError, ValueError):
			return []
		frappe.cache.set_value(clave, valor, expires_in_sec=24 * 3600)
	return valor


@frappe.whitelist()
def buscar(
	texto: str | None = None,
	familia: str | None = None,
	unidad_compra: int | None = None,
	modalidad: str | None = None,
	abiertos: int = 1,
	dias: int = 15,
) -> dict:
	"""Procesos de la DGCP con los filtros de la pantalla. Máximo 200 en la respuesta."""
	frappe.only_for(ROLES)
	abiertos = bool(cint(abiertos))
	dias = cint(dias) if cint(dias) in PERIODOS else PERIODOS[1]
	if familia and not FAMILIA_UNSPSC.match(familia):
		frappe.throw(_("La familia UNSPSC tiene 8 dígitos y termina en 0000, por ejemplo 24110000."))
	try:
		consulta = procesos_api(abiertos, dias, cint(unidad_compra) or None)
		filas = consulta["filas"]
		codigos = codigos_de_familia(familia, DIAS_ABIERTOS if abiertos else dias) if familia else None
	except (api_dgcp.ErrorAPIDGCP, OSError, ValueError) as e:
		frappe.throw(_("No se pudo consultar la API de la DGCP: {0}").format(str(e)))
	encontrados = filtrar(filas, texto, modalidad, codigos, abiertos)
	mostrados = encontrados[:MAXIMO_RESULTADOS]
	guardados = frappe.get_all(
		DOCTYPE, filters={"name": ("in", [f["codigo_proceso"] for f in mostrados] or [""])}, pluck="name"
	)
	return {
		"total": len(encontrados),
		"procesos": mostrados,
		"guardados": guardados,
		"dias_sin_datos": consulta["fallidos"],
		"modalidades": sorted({f["modalidad"] for f in filas if f.get("modalidad")}),
	}


@frappe.whitelist(methods=["POST"])
def seguir(codigo: str, company: str) -> str:
	"""Guarda el proceso para la empresa: entra en la sincronización y se le puede crear la oferta."""
	frappe.only_for(ROLES_SEGUIR)
	if not isinstance(codigo, str) or not codigo.strip():
		frappe.throw(_("Falta el código del proceso."))
	frappe.has_permission("Company", doc=company, throw=True)
	codigo = codigo.strip()
	try:
		fila = next(iter(api_dgcp.consultar("procesos", proceso=codigo)), None)
		if not fila:
			frappe.throw(_("La DGCP no tiene el proceso {0}.").format(codigo))
		nuevo = not frappe.db.exists(DOCTYPE, codigo)
		articulos = api_dgcp.todas("procesos/articulos", proceso=codigo) if nuevo else None
	except (api_dgcp.ErrorAPIDGCP, OSError, ValueError) as e:
		frappe.throw(_("No se pudo consultar la API de la DGCP: {0}").format(str(e)))
	doc, _nuevo = procesos.guardar(fila, articulos, {company: set()})
	return doc.name

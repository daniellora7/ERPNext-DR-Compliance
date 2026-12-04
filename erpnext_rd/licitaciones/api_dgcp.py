"""Cliente de la API de datos abiertos de la DGCP (Dirección General de Contrataciones Públicas).

Solo lectura y sin token. Límite: 60 consultas por minuto (cabeceras `x-ratelimit-*`). Los datos se
actualizan 4 veces al día (00:00, 07:00, 14:00 y 21:00, hora RD). Detalle en docs/PLAN.md, Fase 10.1.

Respuesta: {"hasError", "payload": {"content": [...] | null, "message"}, "page", "limit", "pages"}.
"""

import time
from datetime import date, timedelta

import requests

URL_API = "https://datosabiertos.dgcp.gob.do/api-dgcp/v1"
TIMEOUT = 60
REINTENTOS = 3
# Espera máxima cuando se agota el límite por minuto
ESPERA_MAXIMA = 65
LIMITE_PAGINA = 1000
# /procesos por rangos de fechas: con rangos largos la API falla más a menudo
VENTANA_DIAS = 5
ENCABEZADOS = {"User-Agent": "ERPNext-RD", "Accept": "application/json"}


class ErrorAPIDGCP(Exception):
	pass


def _espera(respuesta) -> int:
	try:
		segundos = int(respuesta.headers.get("x-ratelimit-reset") or ESPERA_MAXIMA)
	except ValueError:
		segundos = ESPERA_MAXIMA
	return max(1, min(segundos, ESPERA_MAXIMA))


def consultar(ruta: str, **parametros) -> list[dict]:
	"""Una página de `ruta` (por ejemplo "proveedores"). Sin resultados, devuelve []."""
	for _intento in range(REINTENTOS):
		respuesta = requests.get(f"{URL_API}/{ruta}", params=parametros, timeout=TIMEOUT, headers=ENCABEZADOS)
		if respuesta.status_code == 429:
			time.sleep(_espera(respuesta))
			continue
		datos = respuesta.json() if respuesta.content else {}
		payload = datos.get("payload") or {}
		if respuesta.status_code >= 400 or datos.get("hasError"):
			raise ErrorAPIDGCP(payload.get("message") or f"HTTP {respuesta.status_code}")
		# Última consulta del minuto: esperar antes de la siguiente
		if respuesta.headers.get("x-ratelimit-remaining") == "0":
			time.sleep(_espera(respuesta))
		return payload.get("content") or []
	raise ErrorAPIDGCP("La API de la DGCP no respondió: límite de consultas agotado")


def todas(ruta: str, limite: int = LIMITE_PAGINA, maximo_paginas: int = 50, **parametros) -> list[dict]:
	"""Todas las páginas de `ruta`, hasta `maximo_paginas`."""
	filas = []
	for pagina in range(1, maximo_paginas + 1):
		contenido = consultar(ruta, page=pagina, limit=limite, **parametros)
		filas += contenido
		if len(contenido) < limite:
			break
	return filas


def proveedor(numero_documento: str) -> dict | None:
	"""El proveedor del RPE con ese RNC o cédula (solo dígitos), o None si no está inscrito."""
	filas = consultar("proveedores", numero_documento=numero_documento)
	return filas[0] if filas else None


def rubros(rpe: int | str) -> list[dict]:
	"""Familias UNSPSC registradas del proveedor: [{"familia_unspsc", "descripcion"}]."""
	return todas("proveedores/rubro", rpe=rpe)


def ventanas(desde: date, hasta: date, dias: int = VENTANA_DIAS) -> list[tuple[date, date]]:
	"""Rangos [inicio, fin) de `dias` días entre `desde` y `hasta` (incluido), del más reciente al más viejo."""
	fin = hasta + timedelta(days=1)
	rangos = []
	while fin > desde:
		inicio = max(desde, fin - timedelta(days=dias))
		rangos.append((inicio, fin))
		fin = inicio
	return rangos


def procesos_entre(desde: date, hasta: date, **filtros) -> tuple[list[dict], list[date]]:
	"""Procesos publicados entre `desde` y `hasta` (incluidos) y los días que la API no entregó.

	La API responde siempre con error en algunos días (visto el 2026-12-04: el 5 y el 6 de noviembre de
	2026, aun pedidos día por día): un registro dañado hace fallar todo el rango que lo incluye. La
	ventana que falla se pide día por día y los días que siguen fallando se devuelven aparte."""
	filas, fallidos = [], []
	for inicio, fin in ventanas(desde, hasta):
		try:
			filas += todas("procesos", startdate=inicio.isoformat(), enddate=fin.isoformat(), **filtros)
			continue
		except ErrorAPIDGCP:
			pass
		dia = inicio
		while dia < fin:
			siguiente = dia + timedelta(days=1)
			try:
				filas += todas(
					"procesos", startdate=dia.isoformat(), enddate=siguiente.isoformat(), **filtros
				)
			except ErrorAPIDGCP:
				fallidos.append(dia)
			dia = siguiente
	return filas, fallidos

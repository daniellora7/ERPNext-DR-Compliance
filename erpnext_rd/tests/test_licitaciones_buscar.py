"""Buscar licitaciones (Fase 10.7): consulta en el momento, filtros y «Seguir», sin perfil de proveedor.

Sin red: la API de la DGCP se simula con la estructura de sus respuestas (probada el 2026-12-04).
"""

from datetime import date, timedelta
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import get_datetime

from erpnext_rd.licitaciones import api_dgcp, buscar, procesos, proveedor
from erpnext_rd.tests.test_licitaciones import EMPRESA, crear_empresa
from erpnext_rd.tests.test_licitaciones_procesos import AHORA, articulo, fila_proceso

PUBLICADO, CERRADO, VENCIDO = "_T-BUS-2026-0001", "_T-BUS-2026-0002", "_T-BUS-2026-0003"


class ApiBusqueda:
	"""Con el filtro de estado falla (como la API real en algunos rangos): la búsqueda debe pedir sin él."""

	def __init__(self, falla_con_estado=False):
		self.consultas = []
		self.falla_con_estado = falla_con_estado
		self.filas = [
			fila_proceso(PUBLICADO, AHORA - timedelta(days=2), titulo="Adquisición de fundas plásticas"),
			fila_proceso(
				CERRADO,
				AHORA - timedelta(days=3),
				titulo="Compra de botellas plásticas",
				estado_proceso="Proceso adjudicado y celebrado",
			),
			# Publicado, pero ya no recibe ofertas
			fila_proceso(VENCIDO, AHORA - timedelta(days=20), titulo="Fundas para basura"),
		]

	def __call__(self, ruta: str, **p) -> list[dict]:
		self.consultas.append((ruta, p))
		if ruta == "procesos" and p.get("proceso"):
			return [f for f in self.filas if f["codigo_proceso"] == p["proceso"]]
		if ruta == "procesos" and p.get("page", 1) == 1:
			if p.get("estado") and self.falla_con_estado:
				raise api_dgcp.ErrorAPIDGCP("Ha ocurrido un error al completar la consulta...")
			# Solo la ventana más reciente trae filas: las demás vienen vacías
			if p["enddate"] != (AHORA.date() + timedelta(days=1)).isoformat():
				return []
			return [f for f in self.filas if not p.get("estado") or f["estado_proceso"] == p["estado"]]
		if ruta == "procesos/articulos" and p.get("familia") == "24110000" and p.get("page") == 1:
			return [articulo(PUBLICADO, AHORA - timedelta(days=2))]
		if ruta == "procesos/articulos" and p.get("proceso"):
			return [articulo(p["proceso"], AHORA)]
		return []


class TestBuscarLicitaciones(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		crear_empresa()

	def setUp(self):
		frappe.db.savepoint("buscar_licitaciones")
		self.cache = {}
		self.parches = [
			patch("frappe.utils.data.get_system_timezone", return_value="America/Santo_Domingo"),
			patch.object(buscar, "today", return_value=str(AHORA.date())),
			patch.object(buscar, "now_datetime", return_value=AHORA),
			patch.object(procesos, "now_datetime", return_value=AHORA),
			patch.object(buscar, "_en_cache", side_effect=lambda clave, calcular, **_: calcular()),
		]
		for p in self.parches:
			p.start()

	def tearDown(self):
		for p in self.parches:
			p.stop()
		frappe.db.rollback(save_point="buscar_licitaciones")

	def _buscar(self, api=None, **filtros):
		api = api or ApiBusqueda()
		with patch.object(api_dgcp, "consultar", side_effect=api):
			return buscar.buscar(**filtros), api

	def test_ventanas_de_5_dias(self):
		self.assertEqual(
			api_dgcp.ventanas(date(2026, 11, 24), date(2026, 12, 4)),
			[
				(date(2026, 11, 30), date(2026, 12, 5)),
				(date(2026, 11, 25), date(2026, 11, 30)),
				(date(2026, 11, 24), date(2026, 11, 25)),
			],
		)

	def test_un_dia_danado_no_detiene_la_consulta(self):
		"""La API falla siempre en los rangos que incluyen un registro dañado (el 5 de noviembre aquí)."""
		danado = date(2026, 11, 5)

		def api(ruta, startdate, enddate, **p):
			if date.fromisoformat(startdate) <= danado < date.fromisoformat(enddate):
				raise api_dgcp.ErrorAPIDGCP("Ha ocurrido un error al completar la consulta...")
			return [{"codigo_proceso": startdate}] if p["page"] == 1 else []

		with patch.object(api_dgcp, "consultar", side_effect=api):
			filas, fallidos = api_dgcp.procesos_entre(date(2026, 11, 3), date(2026, 11, 7))
		self.assertEqual(fallidos, [danado])
		# La ventana falla entera: se piden los días uno a uno y solo falta el dañado
		self.assertEqual(
			sorted(f["codigo_proceso"] for f in filas),
			["2026-11-03", "2026-11-04", "2026-11-06", "2026-11-07"],
		)

	def test_abiertos_solo_los_que_reciben_ofertas(self):
		r, api = self._buscar()
		self.assertEqual([p["codigo_proceso"] for p in r["procesos"]], [PUBLICADO])
		self.assertEqual(r["total"], 1)
		# 60 días en ventanas de 5, con el filtro de estado de la API
		ventanas = [p for ruta, p in api.consultas if ruta == "procesos"]
		self.assertEqual(len(ventanas), 13)
		self.assertTrue(all(p["estado"] == buscar.PUBLICADO for p in ventanas))
		# La fecha llega en hora local, como texto
		self.assertEqual(r["procesos"][0]["fecha_publicacion"], str(AHORA - timedelta(days=2)))

	def test_si_la_api_falla_con_el_estado_filtra_aqui(self):
		r, api = self._buscar(ApiBusqueda(falla_con_estado=True))
		self.assertEqual([p["codigo_proceso"] for p in r["procesos"]], [PUBLICADO])
		self.assertEqual(r["dias_sin_datos"], [])
		self.assertTrue([p for ruta, p in api.consultas if ruta == "procesos" and "estado" not in p])

	def test_todas_con_palabras_sin_tildes(self):
		r, _api = self._buscar(abiertos=0, dias=7, texto="PLASTICAS")
		self.assertEqual({p["codigo_proceso"] for p in r["procesos"]}, {PUBLICADO, CERRADO})
		# Todas las palabras
		r, _api = self._buscar(abiertos=0, dias=7, texto="botellas plásticas")
		self.assertEqual([p["codigo_proceso"] for p in r["procesos"]], [CERRADO])
		# Del más reciente al más viejo
		r, _api = self._buscar(abiertos=0, dias=7)
		self.assertEqual([p["codigo_proceso"] for p in r["procesos"]], [PUBLICADO, CERRADO, VENCIDO])

	def test_familia_e_institucion(self):
		r, api = self._buscar(abiertos=0, dias=7, familia="24110000", unidad_compra=171)
		self.assertEqual([p["codigo_proceso"] for p in r["procesos"]], [PUBLICADO])
		self.assertTrue(all(p.get("unidad_compra") == 171 for ruta, p in api.consultas if ruta == "procesos"))
		with self.assertRaises(frappe.ValidationError):
			self._buscar(familia="2411")

	def test_periodo_fuera_de_las_opciones(self):
		_r, api = self._buscar(abiertos=0, dias=365)
		inicio = min(p["startdate"] for ruta, p in api.consultas if ruta == "procesos")
		self.assertEqual(inicio, str(AHORA.date() - timedelta(days=15)))

	def test_seguir_guarda_el_proceso_para_la_empresa(self):
		frappe.db.delete(proveedor.DOCTYPE, {"company": EMPRESA})
		api = ApiBusqueda()
		with patch.object(api_dgcp, "consultar", side_effect=api):
			nombre = buscar.seguir(PUBLICADO, EMPRESA)
		doc = frappe.get_doc(procesos.DOCTYPE, nombre)
		self.assertEqual([e.company for e in doc.empresas], [EMPRESA])
		self.assertFalse(doc.empresas[0].familias)
		self.assertEqual(len(doc.articulos), 1)
		self.assertEqual(get_datetime(doc.fecha_publicacion), AHORA - timedelta(days=2))

		r, _api = self._buscar()
		self.assertEqual(r["guardados"], [PUBLICADO])

		# Sin perfiles, la sincronización igual actualiza el proceso seguido mientras esté abierto
		with patch.object(procesos.frappe, "enqueue") as enqueue:
			procesos.encolar()
		enqueue.assert_called_once()

	def test_seguir_un_proceso_que_no_existe(self):
		with (
			patch.object(api_dgcp, "consultar", side_effect=ApiBusqueda()),
			self.assertRaises(frappe.ValidationError),
		):
			buscar.seguir("_T-NO-EXISTE", EMPRESA)

	def test_solo_enlaces_web(self):
		"""Las URLs de la API van a enlaces: «javascript:» no pasa."""
		fila = fila_proceso(PUBLICADO, AHORA, url="javascript:alert(1)")
		self.assertIsNone(buscar._resumir(fila)["url"])
		fila["url"] = "https://comunidad.comprasdominicana.gob.do/proceso"
		self.assertEqual(buscar._resumir(fila)["url"], fila["url"])

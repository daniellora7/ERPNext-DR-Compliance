from datetime import date
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from erpnext_rd.rd_compliance import recordatorios
from erpnext_rd.tests.utils import config_temporal

EMPRESA = "_Test Empresa RD"


def vencimientos(company, anio, mes):
	return {o["obligacion"]: str(o["vence"]) for o in recordatorios.obligaciones(company, anio, mes)}


class TestRecordatorios(IntegrationTestCase):
	def setUp(self):
		config_temporal(
			self,
			"Configuracion DGII",
			{
				"recordatorios_activos": 1,
				"recordatorios_dias": 3,
				"recordatorios_destinatarios": "contabilidad@example.com, gerencia@example.com",
			},
		)
		frappe.clear_document_cache("Configuracion DGII", "Configuracion DGII")

	def tearDown(self):
		frappe.db.rollback()
		frappe.clear_document_cache("Configuracion DGII", "Configuracion DGII")

	def test_vencimientos_corridos_a_dia_habil(self):
		# Período septiembre 2026: el 10/10 es sábado, el 15/10 jueves y el 20/10 martes
		fechas = vencimientos(EMPRESA, 2026, 9)
		self.assertEqual(fechas["IR-17 (retenciones de ISR) de septiembre 2026"], "2026-10-12")
		self.assertEqual(fechas["Formatos 606, 607, 608 y 609 de septiembre 2026"], "2026-10-15")
		self.assertEqual(fechas["IT-1 (ITBIS) de septiembre 2026"], "2026-10-20")

	def test_avisa_dias_antes_y_el_mismo_dia(self):
		with patch.object(recordatorios, "_con_nomina", return_value=False):
			antes = recordatorios.pendientes(EMPRESA, date(2026, 10, 12), 3)
			mismo_dia = recordatorios.pendientes(EMPRESA, date(2026, 10, 15), 3)
			nada = recordatorios.pendientes(EMPRESA, date(2026, 10, 13), 3)
		self.assertEqual(
			[(o["obligacion"], o["faltan"]) for o in antes],
			[
				("IR-17 (retenciones de ISR) de septiembre 2026", 0),
				("Formatos 606, 607, 608 y 609 de septiembre 2026", 3),
			],
		)
		self.assertEqual([o["faltan"] for o in mismo_dia], [0])
		self.assertEqual(nada, [])

	def test_ir2_120_dias_despues_del_cierre(self):
		from erpnext_rd.dgii_reportes import ir2

		# Cierre al 31/12 (año fiscal de ERPNext o, sin él, el calendario): vence el 30/4
		self.assertIn(
			("IR-2 (ISR de la empresa) del ejercicio cerrado el 31/12/2026", "2027-04-30"),
			vencimientos(EMPRESA, 2026, 12).items(),
		)
		self.assertFalse([o for o in vencimientos(EMPRESA, 2026, 11) if o.startswith("IR-2")])

		# Año fiscal cerrado al 30 de junio (sin empresas: aplica a todas): vence el 28/10
		frappe.get_doc(
			{
				"doctype": "Fiscal Year",
				"year": "_Test RD 2030-2031",
				"year_start_date": "2030-07-01",
				"year_end_date": "2031-06-30",
			}
		).insert()
		self.assertEqual(str(ir2.cierre_fiscal(EMPRESA, 2031, 6)), "2031-06-30")
		self.assertIsNone(ir2.cierre_fiscal(EMPRESA, 2030, 12))
		self.assertEqual(
			vencimientos(EMPRESA, 2031, 6)["IR-2 (ISR de la empresa) del ejercicio cerrado el 30/06/2031"],
			"2031-10-28",
		)
		with patch.object(recordatorios, "_con_nomina", return_value=False):
			avisos = recordatorios.pendientes(EMPRESA, date(2031, 10, 25), 3)
		self.assertIn(
			"IR-2 (ISR de la empresa) del ejercicio cerrado el 30/06/2031", [o["obligacion"] for o in avisos]
		)

	def test_nomina_tss_e_ir3(self):
		with patch.object(recordatorios, "_con_nomina", return_value=True):
			fechas = vencimientos(EMPRESA, 2026, 9)
		# Tercer día hábil de octubre 2026 (1, 2 y 5: el 3 y el 4 son fin de semana)
		self.assertEqual(fechas["Pago de la TSS de septiembre 2026"], "2026-10-05")
		self.assertEqual(fechas["IR-3 (retenciones a asalariados) de septiembre 2026"], "2026-10-12")

	def test_un_correo_por_empresa_con_avisos(self):
		with (
			patch.object(recordatorios, "empresas_rd", return_value=[EMPRESA]),
			patch.object(recordatorios, "_con_nomina", return_value=False),
			patch.object(recordatorios, "secuencias_con_aviso", return_value=[]),
			patch.object(recordatorios, "certificado_por_vencer", return_value=None),
			patch.object(frappe, "sendmail") as sendmail,
		):
			self.assertEqual(recordatorios.enviar_recordatorios(date(2026, 10, 12)), 1)
			self.assertEqual(recordatorios.enviar_recordatorios(date(2026, 10, 13)), 0)
		kwargs = sendmail.call_args.kwargs
		self.assertEqual(kwargs["recipients"], ["contabilidad@example.com", "gerencia@example.com"])
		self.assertIn("IR-17", kwargs["message"])
		self.assertIn("Vence hoy", kwargs["message"])

	def test_desactivados_no_envian(self):
		config_temporal(self, "Configuracion DGII", "recordatorios_activos", 0)
		frappe.clear_document_cache("Configuracion DGII", "Configuracion DGII")
		with patch.object(frappe, "sendmail") as sendmail:
			self.assertEqual(recordatorios.enviar_recordatorios(date(2026, 10, 12)), 0)
		sendmail.assert_not_called()

	def test_secuencias_los_lunes(self):
		secuencia = {"tipo_comprobante": "B01", "name": "B01-1", "estado": "por_agotarse", "disponibles": 5}
		with (
			patch.object(recordatorios, "empresas_rd", return_value=[EMPRESA]),
			patch.object(recordatorios, "_con_nomina", return_value=False),
			patch.object(recordatorios, "secuencias_con_aviso", return_value=[secuencia]),
			patch.object(recordatorios, "certificado_por_vencer", return_value=None),
			patch.object(frappe, "sendmail") as sendmail,
		):
			# Martes 13/10 sin vencimientos: no se envía; lunes 19/10: sí
			self.assertEqual(recordatorios.enviar_recordatorios(date(2026, 10, 13)), 0)
			self.assertEqual(recordatorios.enviar_recordatorios(date(2026, 10, 19)), 1)
		self.assertIn("por agotarse", sendmail.call_args.kwargs["message"])

	def test_certificado_por_vencer(self):
		emisor = frappe._dict(habilitado=1, vigente_hasta=date(2026, 11, 10), titular="ANA PEREZ")
		with patch.object(frappe.db, "get_value", return_value=emisor):
			self.assertIsNone(recordatorios.certificado_por_vencer(EMPRESA, date(2026, 10, 1)))
			self.assertEqual(recordatorios.certificado_por_vencer(EMPRESA, date(2026, 11, 3))["faltan"], 7)
			self.assertEqual(recordatorios.certificado_por_vencer(EMPRESA, date(2026, 11, 12))["faltan"], -2)
			emisor.habilitado = 0
			self.assertIsNone(recordatorios.certificado_por_vencer(EMPRESA, date(2026, 11, 3)))

	def test_certificado_los_lunes_y_a_diario_la_ultima_semana(self):
		def certificado(company, hoy):
			faltan = (date(2026, 11, 10) - hoy).days
			return {"titular": "ANA PEREZ", "vence": date(2026, 11, 10), "faltan": faltan}

		with (
			patch.object(recordatorios, "empresas_rd", return_value=[EMPRESA]),
			patch.object(recordatorios, "_con_nomina", return_value=False),
			patch.object(recordatorios, "pendientes", return_value=[]),
			patch.object(recordatorios, "secuencias_con_aviso", return_value=[]),
			patch.object(recordatorios.regimenes, "carnets_por_vencer", return_value=[]),
			patch.object(recordatorios, "certificado_por_vencer", side_effect=certificado),
			patch.object(frappe, "sendmail") as sendmail,
		):
			# Martes 27/10, a 14 días: no; lunes 2/11: sí; martes 3/11, a 7 días: sí
			self.assertEqual(recordatorios.enviar_recordatorios(date(2026, 10, 27)), 0)
			self.assertEqual(recordatorios.enviar_recordatorios(date(2026, 11, 2)), 1)
			self.assertEqual(recordatorios.enviar_recordatorios(date(2026, 11, 3)), 1)
		self.assertIn("ANA PEREZ", sendmail.call_args.kwargs["message"])
		self.assertIn("en 7 días", sendmail.call_args.kwargs["message"])

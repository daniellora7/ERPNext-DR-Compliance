"""e-CF «En proceso» de antes de la consulta con espera progresiva: sin `proximo_intento` la tarea ya no
los consultaría. Se programan para la próxima corrida, con el contador en cero."""

import frappe
from frappe.utils import now_datetime


def execute():
	envio = frappe.qb.DocType("Envio ECF")
	(
		frappe.qb.update(envio)
		.set(envio.proximo_intento, now_datetime())
		.set(envio.intentos, 0)
		.where(envio.estado == "En proceso")
		.where(envio.track_id.isnotnull())
		.where(envio.track_id != "")
		.where(envio.proximo_intento.isnull())
	).run()

// Formato de envío 607 DGII. Período mensual; el botón descarga el TXT para la Oficina Virtual.
{% include "erpnext_rd/public/js/formato_dgii.js" %}

frappe.query_reports["Formato 607 DGII"] = erpnext_rd.formato_dgii("607");

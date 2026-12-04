// Reportes «Formato 606/607/608/609 DGII»: los mismos filtros, avisos y botón de descarga del TXT.
// Cada reporte lo incluye con la directiva include de Jinja (Frappe la resuelve al servir el reporte).
frappe.provide("erpnext_rd");

erpnext_rd.formato_dgii = (formato) => {
	const mes_anterior = frappe.datetime.str_to_obj(frappe.datetime.add_months(frappe.datetime.get_today(), -1));
	return {
		filters: [
			{
				fieldname: "company",
				label: __("Empresa"),
				fieldtype: "Link",
				options: "Company",
				reqd: 1,
				default: frappe.defaults.get_user_default("Company"),
			},
			{
				fieldname: "anio",
				label: __("Año"),
				fieldtype: "Int",
				reqd: 1,
				default: mes_anterior.getFullYear(),
			},
			{
				fieldname: "mes",
				label: __("Mes"),
				fieldtype: "Select",
				reqd: 1,
				options: ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12"],
				default: String(mes_anterior.getMonth() + 1),
			},
		],

		formatter(value, row, column, data, default_formatter) {
			value = default_formatter(value, row, column, data);
			if (column.fieldname === "_avisos" && data && data._avisos) {
				value = `<span style="color: var(--ink-amber-8)">${value}</span>`;
			}
			return value;
		},

		onload(report) {
			report.page.add_inner_button(__("Descargar TXT DGII"), () => {
				const f = report.get_values();
				if (!f) return;
				const args = { formato, company: f.company, anio: f.anio, mes: f.mes };
				// Con muchas facturas el TXT se genera en segundo plano y llega como notificación.
				frappe.call({ method: "erpnext_rd.dgii_reportes.formatos.preparar_txt", args }).then(({ message }) => {
					if (message.en_cola) {
						frappe.show_alert({
							message: __(
								"El período tiene muchas facturas: el TXT se genera en segundo plano y le avisaremos al terminar."
							),
							indicator: "blue",
						});
						return;
					}
					const blob = new Blob([message.contenido], { type: "text/plain;charset=utf-8" });
					const enlace = Object.assign(document.createElement("a"), {
						href: URL.createObjectURL(blob),
						download: message.nombre,
					});
					enlace.click();
					URL.revokeObjectURL(enlace.href);
				});
			});
		},
	};
};

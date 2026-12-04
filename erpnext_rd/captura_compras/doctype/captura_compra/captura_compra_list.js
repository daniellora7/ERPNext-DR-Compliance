// Copyright (c) 2026, ERPNext RD
// License: GNU General Public License v3. See license.txt

// El escáner (PWA para el celular) se abre desde la lista: el sidebar ya no lo repite.
frappe.listview_settings["Captura Compra"] = {
	onload(listview) {
		listview.page.add_inner_button(__("Escanear"), () => {
			window.open("/rd-compliance/escanear", "_blank", "noopener");
		});
	},
};

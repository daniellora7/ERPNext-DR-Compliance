// Copyright (c) 2026, ERPNext RD
// License: GNU General Public License v3. See license.txt

// El escáner (PWA para el celular) se abre desde la lista: el sidebar ya no lo repite.
// Va en azul, al lado de «Agregar», para que se vea primero (también en el celular).
const COLOR_ESCANEAR = {
	"--bt-solid-bg": "var(--surface-blue-7)",
	"--bt-solid-bg-hover": "var(--surface-blue-8)",
	"--bt-solid-bg-active": "var(--surface-blue-9)",
	"--bt-solid-fg": "var(--ink-blue-1)",
	"--bt-focus": "var(--focus-outline-blue)",
};

frappe.listview_settings["Captura Compra"] = {
	onload(listview) {
		const acciones = listview.page.page_actions;
		if (acciones.find(".rd-escanear").length) return;

		frappe.ui
			.button({
				label: __("Escanear"),
				icon: "scan-qr-code",
				variant: "solid",
				css_class: "rd-escanear",
				onclick: () => window.open("/rd-compliance/escanear", "_blank", "noopener"),
			})
			.css(COLOR_ESCANEAR)
			.insertBefore(acciones.find(".primary-action-group"));
	},
};

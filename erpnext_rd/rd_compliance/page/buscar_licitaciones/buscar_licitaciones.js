// Buscar licitaciones dentro del escritorio (/desk/buscar-licitaciones): la pantalla /rd-compliance/licitaciones de la app
// frappe-ui en un iframe, igual que el Panel de cumplimiento (ver panel_cumplimiento.js).
frappe.pages["buscar-licitaciones"].on_page_load = (wrapper) => {
	frappe.ui.make_app_page({ parent: wrapper, title: __("Buscar licitaciones"), single_column: true });

	// La pantalla trae su propio encabezado (título y empresa). En el móvil se deja el del
	// escritorio, que tiene el botón del menú.
	$(wrapper).append(
		"<style>@media (min-width: 768px) { #page-buscar-licitaciones .page-head { display: none; } }</style>"
	);

	const iframe = document.createElement("iframe");
	iframe.src = "/rd-compliance/licitaciones";
	iframe.title = __("Buscar licitaciones");
	iframe.style.cssText = "display:block;width:100%;border:0;";
	$(wrapper).find(".layout-main-section").empty().append(iframe);

	// Ocupa el alto visible del escritorio debajo de la barra superior
	const ajustar = () => {
		const arriba = iframe.getBoundingClientRect().top + window.scrollY;
		iframe.style.height = `${Math.max(window.innerHeight - arriba, 400)}px`;
	};
	$(window).on("resize", frappe.utils.debounce(ajustar, 100));
	wrapper.ajustar_panel = ajustar;
};

frappe.pages["buscar-licitaciones"].on_page_show = (wrapper) => {
	wrapper.ajustar_panel?.();
};

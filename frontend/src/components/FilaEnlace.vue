<!-- Fila de un List que se abre con un clic y además tiene botones u otros enlaces. Un enlace no puede
     contener botones, así que la fila es estática y un enlace estirado (absolute inset-0) la cubre; los
     controles van después con la clase `relative`, que los pone encima (ver «Clickable rows with buttons»
     en la documentación de List de frappe-ui). -->
<template>
	<!-- data-interactive: el CSS de List oculta los divisores de la fila con el mouse encima solo en las
	     filas interactivas, y esta es estática para poder llevar botones -->
	<ListRow
		class="py-2.5"
		:class="href && 'active:bg-surface-gray-2 sm:rounded-[10px] sm:hover:bg-surface-gray-1'"
		:data-interactive="href ? '' : undefined"
	>
		<a
			v-if="href"
			:href="href"
			:target="externo ? '_blank' : undefined"
			:rel="externo ? 'noopener' : undefined"
			:aria-label="etiqueta"
			class="absolute inset-0 focus-visible:focus-ring sm:rounded-[10px]"
		/>
		<slot />
	</ListRow>
</template>

<script setup>
import { ListRow } from "frappe-ui/list"

defineProps({
	// Sin enlace la fila queda estática (p. ej. un proceso de la DGCP sin URL)
	href: String,
	etiqueta: String,
	externo: Boolean,
})
</script>

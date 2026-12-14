<!-- Lista en tarjeta: el List de frappe-ui (filas, divisores y resaltado de las filas con enlace) dentro
     del borde de las tarjetas del panel. El texto queda a 16px del borde: 4px de la tarjeta y 12px de la fila.
     Sin filas, la lista no ocupa espacio: el encabezado o el pie dicen que está vacía. -->
<template>
	<div class="rounded-6 border border-outline-gray-2 bg-surface-base">
		<slot name="encabezado" />
		<List class="list-gap-4 list-row-px-3 p-1 [&:not(:has([data-slot=list-row]))]:hidden" :columns="columnas">
			<slot />
		</List>
		<slot name="pie" />
	</div>
</template>

<script setup>
import { List } from "frappe-ui/list"

defineProps({
	// Una columna por defecto: cada fila acomoda su contenido con flex
	columnas: { type: [Array, Object], default: () => ["minmax(0,1fr)"] },
})
</script>

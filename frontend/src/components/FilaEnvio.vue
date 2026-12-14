<!-- Un envío de e-CF en una Lista: e-NCF, estado y documento, con detalle (slot) y acción opcionales.
     La fila abre el Envio ECF; el enlace al documento y la acción quedan encima con `relative`. -->
<template>
	<FilaEnlace :href="rutaDocumento('Envio ECF', envio.name)" :etiqueta="envio.encf || envio.name">
		<div class="flex min-w-0 flex-col gap-1">
			<div class="flex flex-wrap items-baseline gap-x-3 gap-y-1">
				<span class="text-base-medium text-ink-gray-8">{{ envio.encf || envio.name }}</span>
				<Badge variant="subtle" :theme="TEMA[envio.estado] || 'gray'" :label="__(envio.estado)" />
				<Badge v-if="envio.es_rfce" variant="outline" theme="gray" label="RFCE" />
				<a
					v-if="envio.documento"
					:href="rutaDocumento(envio.tipo_documento, envio.documento)"
					class="relative text-sm text-ink-gray-5 hover:underline"
				>
					{{ envio.documento }}
				</a>
				<span class="text-sm text-ink-gray-5">{{ formatoFechaHora(envio.fecha_firma || envio.creation) }}</span>
			</div>
			<slot />
		</div>
		<div v-if="$slots.accion" class="relative shrink-0">
			<slot name="accion" />
		</div>
	</FilaEnlace>
</template>

<script setup>
import { Badge } from "frappe-ui"

import FilaEnlace from "@/components/FilaEnlace.vue"
import { __ } from "@/translation"
import { formatoFechaHora, rutaDocumento } from "@/utils"

defineProps({ envio: { type: Object, required: true } })

// Tema del estado de un envío (los nombres son los del registro Envio ECF)
const TEMA = {
	Aceptado: "green",
	"Aceptado condicional": "amber",
	Rechazado: "red",
	Error: "red",
	Contingencia: "amber",
	"En proceso": "blue",
	Firmado: "gray",
}
</script>

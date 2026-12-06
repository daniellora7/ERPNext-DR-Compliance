<!-- Sección del panel: título con el total, explicación y su contenido (por lo general una Lista) -->
<template>
	<section>
		<h2 class="mb-1 text-lg-semibold text-ink-gray-8">
			{{ titulo }}<template v-if="total != null"> · {{ total }}</template>
		</h2>
		<p v-if="descripcion" class="mb-3 text-p-sm text-ink-gray-5">{{ descripcion }}</p>
		<slot />
	</section>
</template>

<script setup>
defineProps({
	titulo: { type: String, required: true },
	total: { type: Number, default: null },
	descripcion: String,
})
</script>

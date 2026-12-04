<!-- Buscar licitaciones (Fase 10.7): procesos de la DGCP consultados en el momento, sin perfil de
     proveedor. «Seguir» guarda el proceso para la empresa (sincronización, alertas y oferta). -->
<template>
	<PageHeader>
		<PageHeaderTitle :title="__('Buscar licitaciones')" class="max-sm:hidden" />
		<div v-if="ctx.data" class="flex items-center gap-2 max-sm:w-full">
			<Select
				v-if="ctx.data.empresas.length > 1 && ctx.data.puede_seguir"
				v-model="empresa"
				class="w-56 max-sm:min-w-0 max-sm:flex-1"
				:options="ctx.data.empresas.map((e) => ({ label: e.company_name, value: e.name }))"
			/>
			<Button
				icon="lucide-refresh-cw"
				:tooltip="__('Actualizar')"
				:loading="resultados.loading"
				@click="resultados.reload()"
			/>
		</div>
	</PageHeader>

	<div class="mx-auto w-full max-w-6xl space-y-6 px-5 py-6">
		<Alert v-if="ctx.error" theme="red" :title="__('No se pudo abrir la búsqueda')" :description="ctx.error.message" />

		<section v-if="ctx.data" class="space-y-3">
			<div class="flex flex-wrap items-end gap-3">
				<FormControl
					v-model="texto"
					class="min-w-64 flex-1"
					type="search"
					:label="__('Palabras')"
					:placeholder="__('Por ejemplo: fundas plásticas')"
				/>
				<TabButtons v-model="vista" :options="opcionesVista" />
				<Select v-if="vista === 'todas'" v-model="dias" class="w-40" :options="opcionesDias" />
			</div>
			<div class="flex flex-wrap items-end gap-3">
				<Combobox
					v-model="institucion"
					class="min-w-64 flex-1"
					:options="opcionesInstitucion"
					:label="__('Institución')"
					:placeholder="__('Todas las instituciones')"
					:empty-text="__('Ninguna institución con ese nombre')"
				/>
				<Select v-model="modalidad" class="w-64" :label="__('Modalidad')" :options="opcionesModalidad" />
				<Select v-model="familia" class="w-72" :label="__('Rubro (familia UNSPSC)')" :options="opcionesFamilia" />
			</div>
			<p class="text-p-sm text-ink-gray-5">
				{{
					__(
						"Datos abiertos de la DGCP, que los actualiza 4 veces al día. La fuente oficial es el Portal Transaccional: cada proceso tiene su enlace.",
					)
				}}
			</p>
		</section>

		<Alert
			v-if="resultados.error"
			theme="red"
			:title="__('No se pudo consultar la DGCP')"
			:description="resultados.error.message"
		/>

		<Alert
			v-if="r?.dias_sin_datos?.length"
			theme="amber"
			:title="__('La DGCP no entregó los procesos de algunos días')"
			:description="
				__('Su API falla con estas fechas: {0}. Los procesos de esos días se pueden buscar en el Portal Transaccional.', [
					r.dias_sin_datos.map(formatoFecha).join(', '),
				])
			"
		/>

		<div v-if="resultados.loading && !r" class="space-y-2">
			<Skeleton v-for="i in 5" :key="i" class="h-20 rounded-6" />
		</div>

		<section v-else-if="r">
			<h2 class="mb-3 text-lg-semibold text-ink-gray-8">
				{{ titulo }}
				<span v-if="r.total > r.procesos.length" class="text-base text-ink-gray-5">
					· {{ __("se muestran los primeros {0}: agregue palabras o filtros", [r.procesos.length]) }}
				</span>
			</h2>

			<div
				v-if="!r.procesos.length"
				class="flex flex-col items-center gap-2 rounded-6 border border-outline-gray-2 bg-surface-base px-4 py-10 text-center"
			>
				<span class="lucide-search-x size-6 text-ink-gray-5" aria-hidden="true" />
				<p class="text-base-medium text-ink-gray-8">{{ __("Ningún proceso con esos filtros") }}</p>
				<p class="text-p-sm text-ink-gray-5">{{ __("Pruebe con menos palabras, otra institución o «Todas».") }}</p>
			</div>

			<div v-else class="divide-y divide-outline-gray-1 rounded-6 border border-outline-gray-2 bg-surface-base">
				<div
					v-for="p in r.procesos"
					:key="p.codigo_proceso"
					class="flex flex-wrap items-start gap-x-4 gap-y-2 px-4 py-3"
				>
					<div class="flex min-w-0 flex-1 flex-col gap-1">
						<div class="flex flex-wrap items-baseline gap-x-3 gap-y-1">
							<a
								:href="p.url || undefined"
								target="_blank"
								rel="noopener"
								class="text-base-medium text-ink-gray-8 hover:underline"
							>
								{{ p.titulo || p.codigo_proceso }}
							</a>
							<Badge v-if="p.dirigido_mipymes" variant="subtle" theme="blue" :label="__('MIPYME')" />
							<Badge
								v-if="vista === 'todas'"
								variant="subtle"
								:theme="p.estado_proceso === 'Proceso publicado' ? 'green' : 'gray'"
								:label="__(p.estado_proceso || '')"
							/>
						</div>
						<p class="text-sm text-ink-gray-6">
							{{ p.unidad_compra }} · {{ p.modalidad }} · {{ p.codigo_proceso }}
						</p>
						<p class="text-sm text-ink-gray-5">
							{{ __("Publicado el {0}", [formatoFecha(p.fecha_publicacion)]) }}
							<template v-if="p.fecha_fin_recepcion_ofertas">
								·
								<span :class="claseCierre(p)">{{ textoCierre(p) }}</span>
							</template>
						</p>
					</div>
					<div class="flex shrink-0 flex-col items-end gap-2">
						<span v-if="Number(p.monto_estimado)" class="text-base-medium tabular-nums text-ink-gray-8">
							{{ formatoMonedaDe(p.monto_estimado, p.divisa) }}
						</span>
						<Button
							v-if="guardados.has(p.codigo_proceso)"
							variant="subtle"
							icon-left="lucide-external-link"
							:label="__('Abrir')"
							@click="abrir(p.codigo_proceso)"
						/>
						<Button
							v-else-if="ctx.data.puede_seguir && empresa"
							icon-left="lucide-bookmark-plus"
							:label="__('Seguir')"
							:loading="siguiendo === p.codigo_proceso"
							@click="seguir(p)"
						/>
					</div>
				</div>
			</div>
		</section>
	</div>
</template>

<script setup>
import { computed, ref, watch } from "vue"
import {
	Alert,
	Badge,
	Button,
	Combobox,
	FormControl,
	PageHeader,
	PageHeaderTitle,
	Select,
	Skeleton,
	TabButtons,
	toast,
	useCall,
} from "frappe-ui"

import { __ } from "@/translation"
import { diasHasta, embebido, formatoFecha, formatoFechaHora, formatoMonedaDe, formatoNumero, rutaDocumento } from "@/utils"

const API = "/api/v2/method/erpnext_rd.licitaciones.buscar"
const TODAS = "__todas__"

const empresa = ref(null)
const texto = ref("")
const textoBuscado = ref("")
const vista = ref("abiertas")
const dias = ref(15)
const institucion = ref(0)
const modalidad = ref(TODAS)
const familia = ref(TODAS)
const siguiendo = ref(null)
const nuevosGuardados = ref([])

const opcionesVista = [
	{ label: __("Reciben ofertas"), value: "abiertas" },
	{ label: __("Todas"), value: "todas" },
]

const ctx = useCall({
	url: `${API}.contexto`,
	onSuccess(d) {
		empresa.value = d.empresa
		dias.value = d.periodos.includes(15) ? 15 : d.periodos[0]
	},
})

const opcionesDias = computed(() =>
	(ctx.data?.periodos || []).map((d) => ({ label: __("Últimos {0} días", [d]), value: d })),
)
const opcionesInstitucion = computed(() => [
	{ label: __("Todas las instituciones"), value: 0 },
	...(ctx.data?.instituciones || []).map((i) => ({ label: i.nombre, value: i.codigo })),
])
const opcionesFamilia = computed(() => {
	const vistas = new Map()
	for (const f of ctx.data?.familias || []) {
		if (!vistas.has(f.familia_unspsc)) {
			vistas.set(f.familia_unspsc, { label: `${f.familia_unspsc} · ${f.descripcion || ""}`, value: f.familia_unspsc })
		}
	}
	return [{ label: __("Todos los rubros"), value: TODAS }, ...vistas.values()]
})
const opcionesModalidad = computed(() => [
	{ label: __("Todas las modalidades"), value: TODAS },
	...(resultados.data?.modalidades || []).map((m) => ({ label: m, value: m })),
])

const resultados = useCall({
	url: `${API}.buscar`,
	params: () => ({
		texto: textoBuscado.value || undefined,
		familia: familia.value === TODAS ? undefined : familia.value,
		unidad_compra: institucion.value || undefined,
		modalidad: modalidad.value === TODAS ? undefined : modalidad.value,
		abiertos: vista.value === "abiertas" ? 1 : 0,
		dias: dias.value,
	}),
	immediate: false,
})

const r = computed(() => resultados.data)
const guardados = computed(() => new Set([...(r.value?.guardados || []), ...nuevosGuardados.value]))
const titulo = computed(() => {
	const total = formatoNumero(r.value.total)
	return vista.value === "abiertas"
		? __("{0} procesos reciben ofertas", [total])
		: __("{0} procesos de los últimos {1} días", [total, dias.value])
})

// Las palabras se buscan al dejar de escribir; los demás filtros, al cambiar
let espera = null
watch(texto, (valor) => {
	clearTimeout(espera)
	espera = setTimeout(() => (textoBuscado.value = valor.trim()), 400)
})
watch([textoBuscado, vista, dias, institucion, modalidad, familia], () => {
	if (ctx.data) resultados.reload()
})
watch(
	() => ctx.data,
	(d) => d && resultados.reload(),
)

function textoCierre(p) {
	const faltan = diasHasta(p.fecha_fin_recepcion_ofertas)
	const cuando = formatoFechaHora(p.fecha_fin_recepcion_ofertas)
	if (vista.value === "todas" && faltan < 0) return __("Cerró el {0}", [cuando])
	if (faltan === 0) return __("Cierra hoy, {0}", [cuando])
	if (faltan === 1) return __("Cierra mañana, {0}", [cuando])
	return __("Cierra el {0}", [cuando])
}

function claseCierre(p) {
	const faltan = diasHasta(p.fecha_fin_recepcion_ofertas)
	if (faltan === null || faltan < 0) return ""
	return faltan <= 3 ? "text-ink-amber-8" : ""
}

function abrir(codigo) {
	if (embebido) window.top.frappe.set_route("Form", "Proceso Compra DGCP", codigo)
	else window.open(rutaDocumento("Proceso Compra DGCP", codigo), "_blank", "noopener")
}

const llamadaSeguir = useCall({ url: `${API}.seguir`, method: "POST", immediate: false })

async function seguir(p) {
	siguiendo.value = p.codigo_proceso
	try {
		await llamadaSeguir.submit({ codigo: p.codigo_proceso, company: empresa.value })
		nuevosGuardados.value = [...nuevosGuardados.value, p.codigo_proceso]
		toast.success(__("Se sigue el proceso {0}: está en «Procesos de compra»", [p.codigo_proceso]))
	} catch (error) {
		toast.error(error.message || __("No se pudo seguir el proceso"))
	} finally {
		siguiendo.value = null
	}
}
</script>

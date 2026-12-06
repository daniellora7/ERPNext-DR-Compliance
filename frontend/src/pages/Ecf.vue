<template>
	<PageHeader>
		<PageHeaderTitle :title="__('Monitor de e-CF')" class="max-sm:hidden" />
		<div v-if="ctx.data?.empresas?.length" class="flex items-center gap-2 max-sm:w-full">
			<Select
				v-if="ctx.data.empresas.length > 1"
				v-model="empresa"
				class="w-56 max-sm:min-w-0 max-sm:flex-1"
				:options="ctx.data.empresas.map((e) => ({ label: e.company_name, value: e.name }))"
			/>
			<Select v-model="dias" class="w-40 max-sm:min-w-0 max-sm:flex-1" :options="opcionesDias" />
			<Button
				icon="lucide-refresh-cw"
				:tooltip="__('Actualizar')"
				:loading="datos.loading"
				@click="datos.reload()"
			/>
		</div>
	</PageHeader>

	<div class="mx-auto w-full max-w-6xl space-y-8 px-5 py-6">
		<Alert
			v-if="ctx.error || datos.error"
			theme="red"
			:title="__('No se pudo cargar el monitor')"
			:description="(ctx.error || datos.error)?.message"
		/>

		<div v-if="!r && datos.loading" class="grid gap-4 [grid-template-columns:repeat(auto-fill,minmax(10rem,1fr))]">
			<Skeleton v-for="i in 6" :key="i" class="h-24 rounded-6" />
		</div>

		<template v-if="r">
			<section v-if="alertas.length" class="space-y-2">
				<Alert
					v-for="a in alertas"
					:key="a.title"
					:theme="a.theme"
					:title="a.title"
					:description="a.description"
					:primary-action="a.accion"
				/>
			</section>

			<section>
				<h2 class="mb-3 text-lg-semibold text-ink-gray-8">
					{{ __("Envíos de los últimos {0} días", [r.dias]) }}
					<span class="text-base text-ink-gray-5">· {{ __("Ambiente {0}", [r.ambiente]) }}</span>
				</h2>
				<div class="grid gap-3 [grid-template-columns:repeat(auto-fill,minmax(10rem,1fr))]">
					<a
						v-for="c in cifras"
						:key="c.estado"
						:href="rutaEnvios({ estado: c.estado, company: empresa })"
						class="rounded-6 border border-outline-gray-2 bg-surface-base px-4 py-3 transition-colors hover:bg-surface-gray-1"
					>
						<div class="text-sm text-ink-gray-5">{{ c.label }}</div>
						<div class="mt-1 text-2xl-semibold tabular-nums" :class="c.valor ? c.clase : 'text-ink-gray-8'">
							{{ formatoNumero(c.valor) }}
						</div>
					</a>
				</div>
			</section>

			<Seccion
				v-if="r.contingencia.length"
				:titulo="__('En contingencia')"
				:descripcion="
					__(
						'La DGII no respondió. Los e-CF ya firmados se reenvían solos, cada vez más espaciado; puede reenviarlos ahora. Sin conexión, hay {0} horas para enviarlos.',
						[r.horas_contingencia],
					)
				"
				:total="r.contingencia.length"
			>
				<Lista :columnas="CON_ACCION">
					<FilaEnvio v-for="fila in r.contingencia" :key="fila.name" :envio="fila">
						<span class="text-sm" :class="fila.vencido ? 'text-ink-red-6' : 'text-ink-gray-5'">
							{{ __("Intentos: {0}", [fila.intentos || 0]) }}
							<template v-if="fila.proximo_intento">
								· {{ __("próximo {0}", [formatoFechaHora(fila.proximo_intento)]) }}
							</template>
							<template v-if="fila.vence">
								·
								{{
									fila.vencido
										? __("plazo vencido el {0}", [formatoFechaHora(fila.vence)])
										: __("enviar antes del {0}", [formatoFechaHora(fila.vence)])
								}}
							</template>
						</span>
						<template v-if="r.puede_actuar" #accion>
							<Button
								size="sm"
								:label="__('Reenviar')"
								:loading="enCurso === fila.name"
								@click="reenviar(fila)"
							/>
						</template>
					</FilaEnvio>
				</Lista>
			</Seccion>

			<Seccion
				v-if="r.con_problemas.length"
				:titulo="__('Rechazados, con error o aceptados con condiciones')"
				:descripcion="
					__(
						'Un e-CF rechazado no tiene validez fiscal: corrija la factura y emita un comprobante nuevo. Los aceptados con condiciones son válidos, pero revise el mensaje de la DGII.',
					)
				"
				:total="r.con_problemas.length"
			>
				<Lista :columnas="CON_ACCION">
					<FilaEnvio v-for="fila in r.con_problemas" :key="fila.name" :envio="fila">
						<p v-if="fila.mensajes" class="line-clamp-2 text-p-sm text-ink-gray-6">{{ fila.mensajes }}</p>
						<template v-if="r.puede_actuar && fila.estado === 'Error'" #accion>
							<Button
								size="sm"
								:label="__('Reenviar')"
								:loading="enCurso === fila.name"
								@click="reenviar(fila)"
							/>
						</template>
					</FilaEnvio>
				</Lista>
			</Seccion>

			<Seccion
				v-if="r.entregas.fallidas.length"
				:titulo="__('Entregas al comprador fallidas')"
				:descripcion="
					__(
						'El comprador es receptor electrónico y no acusó recibo. Se reintenta solo hasta {0} veces.',
						[r.entregas.maximo_intentos],
					)
				"
				:total="r.entregas.fallidas.length"
			>
				<Lista :columnas="CON_ACCION">
					<FilaEnvio v-for="fila in r.entregas.fallidas" :key="fila.name" :envio="fila">
						<span class="text-sm text-ink-amber-8">
							{{ __(fila.estado_comprador) }} · {{ __("Intentos: {0}", [fila.intentos_comprador || 0]) }}
						</span>
						<template v-if="r.puede_actuar" #accion>
							<Button
								size="sm"
								:label="__('Entregar')"
								:loading="enCurso === fila.name"
								@click="entregar(fila)"
							/>
						</template>
					</FilaEnvio>
				</Lista>
			</Seccion>

			<Seccion
				v-if="r.sin_emitir.length"
				:titulo="__('Facturas sin e-CF')"
				:descripcion="
					__(
						'Facturas aprobadas con comprobante electrónico que aún no tienen e-CF. Emítalo desde la factura con «e-CF › Emitir».',
					)
				"
				:total="r.sin_emitir.length"
			>
				<Lista>
					<ListRow v-for="fila in r.sin_emitir" :key="fila.name" :href="rutaDocumento(fila.doctype, fila.name)" class="py-2.5">
						<div class="flex flex-wrap items-baseline gap-x-3 gap-y-1">
							<span class="text-base-medium text-ink-gray-8">{{ fila.rd_ncf || fila.name }}</span>
							<Badge variant="outline" theme="gray" :label="fila.rd_tipo_comprobante" />
							<span class="text-sm text-ink-gray-5">{{ formatoFecha(fila.posting_date) }}</span>
							<span class="text-sm tabular-nums text-ink-gray-6">{{ formatoMoneda(fila.grand_total) }}</span>
						</div>
					</ListRow>
				</Lista>
			</Seccion>

			<Seccion
				v-if="r.reemplazos.length"
				:titulo="__('Comprobantes de contingencia sin e-CF de reemplazo')"
				:descripcion="
					__(
						'Facturas de la serie B emitidas en contingencia. Después de declarar la salida en la Oficina Virtual, envíe a la DGII el e-CF que reemplaza cada una desde la factura con «e-CF › Emitir e-CF de reemplazo».',
					)
				"
				:total="r.reemplazos.length"
			>
				<Lista>
					<ListRow v-for="fila in r.reemplazos" :key="fila.name" :href="rutaDocumento(fila.doctype, fila.name)" class="py-2.5">
						<div class="flex flex-wrap items-baseline gap-x-3 gap-y-1">
							<span class="text-base-medium text-ink-gray-8">{{ fila.rd_ncf || fila.name }}</span>
							<Badge variant="outline" theme="gray" :label="fila.rd_tipo_comprobante" />
							<span class="text-sm text-ink-gray-5">{{ formatoFecha(fila.posting_date) }}</span>
							<span class="text-sm tabular-nums text-ink-gray-6">{{ formatoMoneda(fila.grand_total) }}</span>
							<span v-if="fila.rd_plazo_reemplazo" class="text-sm" :class="vencida(fila.rd_plazo_reemplazo) ? 'text-ink-red-6' : 'text-ink-amber-8'">
								{{ __("Plazo: {0}", [formatoFecha(fila.rd_plazo_reemplazo)]) }}
							</span>
						</div>
					</ListRow>
				</Lista>
			</Seccion>

			<Seccion
				v-if="recibidosPendientes.length"
				:titulo="__('e-CF recibidos por aprobar')"
				:descripcion="
					__(
						'Comprobantes electrónicos de proveedores con la aprobación comercial pendiente o cuyo envío falló.',
					)
				"
				:total="recibidosPendientes.length"
			>
				<Lista>
					<ListRow v-for="fila in recibidosPendientes" :key="fila.name" :href="rutaDocumento('ECF Recibido', fila.name)" class="py-2.5">
						<div class="flex flex-wrap items-baseline gap-x-3 gap-y-1">
							<span class="text-base-medium text-ink-gray-8">{{ fila.encf }}</span>
							<span class="text-sm text-ink-gray-6">{{ fila.razon_social_emisor }}</span>
							<span class="text-sm tabular-nums text-ink-gray-6">{{ formatoMoneda(fila.monto_total) }}</span>
							<span class="text-sm text-ink-gray-5">{{ formatoFecha(fila.fecha_emision) }}</span>
							<Badge
								v-if="fila.envio_aprobacion === 'Error'"
								variant="subtle"
								theme="red"
								:label="__('Error al enviar la aprobación')"
							/>
							<Badge
								v-if="['Rechazado', 'No encontrado'].includes(fila.estado_dgii)"
								variant="subtle"
								theme="red"
								:label="__('DGII: {0}', [__(fila.estado_dgii)])"
							/>
						</div>
					</ListRow>
				</Lista>
			</Seccion>

			<section>
				<div class="mb-3 flex items-center justify-between">
					<h2 class="text-lg-semibold text-ink-gray-8">{{ __("Últimos envíos") }}</h2>
					<Button
						variant="ghost"
						:label="__('Ver todos')"
						icon-right="lucide-arrow-up-right"
						:href="rutaEnvios({ company: empresa })"
					/>
				</div>
				<div
					v-if="!r.ultimos.length"
					class="rounded-6 border border-dashed border-outline-gray-2 px-4 py-8 text-center text-base text-ink-gray-5"
				>
					{{ __("Esta empresa aún no ha emitido e-CF.") }}
				</div>
				<Lista v-else>
					<FilaEnvio v-for="e in r.ultimos" :key="e.name" :envio="e">
						<span v-if="e.estado_comprador" class="text-sm text-ink-gray-5">
							{{ __("Comprador: {0}", [__(e.estado_comprador)]) }}
						</span>
					</FilaEnvio>
				</Lista>
			</section>
		</template>
	</div>
</template>

<script setup>
import { computed, ref, watch } from "vue"
import { Alert, Badge, Button, PageHeader, PageHeaderTitle, Select, Skeleton, toast, useCall } from "frappe-ui"
import { ListRow } from "frappe-ui/list"

import FilaEnvio from "@/components/FilaEnvio.vue"
import Lista from "@/components/Lista.vue"
import Seccion from "@/components/Seccion.vue"

import { __ } from "@/translation"
import { formatoFecha, formatoFechaHora, formatoMoneda, formatoNumero, rutaDocumento } from "@/utils"

const API = "/api/v2/method/erpnext_rd"
// Filas con un botón de acción al final
const CON_ACCION = ["minmax(0,1fr)", "auto"]

const empresa = ref(null)
const dias = ref(30)
const enCurso = ref(null)

const opcionesDias = [7, 30, 90, 365].map((d) => ({ label: __("Últimos {0} días", [d]), value: d }))

const ctx = useCall({
	url: `${API}.rd_compliance.panel.contexto`,
	onSuccess(d) {
		empresa.value = d.empresa
	},
})

const datos = useCall({
	url: `${API}.ecf.monitor.resumen`,
	params: () => ({ company: empresa.value, dias: dias.value }),
	immediate: false,
})

watch([empresa, dias], () => {
	if (empresa.value) datos.reload()
})

const r = computed(() => datos.data)
const recibidosPendientes = computed(() => (r.value ? [...r.value.recibidos.con_error, ...r.value.recibidos.pendientes] : []))

const cifras = computed(() => {
	const e = r.value.conteo.por_estado
	return [
		{ estado: "Aceptado", label: __("Aceptados"), valor: e.Aceptado, clase: "text-ink-green-6" },
		{ estado: "Aceptado condicional", label: __("Con condiciones"), valor: e["Aceptado condicional"], clase: "text-ink-amber-8" },
		{ estado: "Rechazado", label: __("Rechazados"), valor: e.Rechazado, clase: "text-ink-red-6" },
		{ estado: "Error", label: __("Con error"), valor: e.Error, clase: "text-ink-red-6" },
		{ estado: "En proceso", label: __("En proceso"), valor: e["En proceso"], clase: "text-ink-blue-6" },
		{ estado: "Contingencia", label: __("En contingencia"), valor: e.Contingencia, clase: "text-ink-amber-8" },
		{ estado: "Firmado", label: __("Firmados sin enviar"), valor: e.Firmado, clase: "text-ink-gray-8" },
	]
})

const alertas = computed(() => {
	if (!r.value) return []
	const lista = []
	const em = r.value.emisor
	const rutaEmisor = rutaDocumento("Emisor ECF", em.configurado ? empresa.value : "new")

	if (!em.configurado) {
		lista.push({
			theme: "amber",
			title: __("La empresa no tiene emisor e-CF"),
			description: __(
				"Registre el emisor con el certificado digital (.p12) para firmar y enviar comprobantes electrónicos.",
			),
			accion: { label: __("Configurar emisor"), href: rutaEmisor },
		})
		return lista
	}
	if (em.certificado === "vencido") {
		lista.push({
			theme: "red",
			title: __("El certificado digital venció el {0}", [formatoFecha(em.vigente_hasta)]),
			description: __("No se pueden firmar e-CF. Renueve el certificado y súbalo al emisor."),
			accion: { label: __("Abrir emisor"), href: rutaEmisor },
		})
	} else if (em.certificado === "por_vencer") {
		lista.push({
			theme: "amber",
			title: __("El certificado digital vence en {0} días", [em.dias_certificado]),
			description: __("Solicite la renovación a su entidad certificadora antes del {0}.", [formatoFecha(em.vigente_hasta)]),
			accion: { label: __("Abrir emisor"), href: rutaEmisor },
		})
	}
	if (!em.habilitado) {
		lista.push({
			theme: "blue",
			title: __("El envío a la DGII está deshabilitado"),
			description: __("Los e-CF se firman y se guardan, pero no se envían. Habilítelo en el emisor cuando esté autorizado."),
			accion: { label: __("Abrir emisor"), href: rutaEmisor },
		})
	}
	if (r.value.ambiente !== "eCF") {
		lista.push({
			theme: "blue",
			title: __("Ambiente de pruebas: {0}", [r.value.ambiente]),
			description: __("Los e-CF de este ambiente no tienen validez fiscal. Cámbielo a eCF en la Configuración DGII al pasar a producción."),
		})
	}
	const declarada = r.value.contingencia_declarada
	if (declarada) {
		const vencida = declarada.dias > declarada.maximo
		lista.push({
			theme: vencida ? "red" : "amber",
			title: __("Contingencia declarada desde el {0} · día {1} de {2}", [
				formatoFecha(declarada.desde),
				declarada.dias,
				declarada.maximo,
			]),
			description: vencida
				? __("La contingencia pasó el máximo de días. Declare la salida en la Oficina Virtual y regístrela en el emisor.")
				: __("Las facturas salen con la serie B. Al resolverla, declare la salida en la Oficina Virtual y regístrela en el emisor."),
			accion: { label: __("Abrir emisor"), href: rutaEmisor },
		})
	}
	const vencidos = r.value.contingencia.filter((e) => e.vencido).length
	if (vencidos) {
		lista.push({
			theme: "red",
			title: __("{0} e-CF en contingencia pasaron el plazo de {1} horas", [vencidos, r.value.horas_contingencia]),
			description: __("Envíelos a la DGII cuanto antes; se listan abajo, en «En contingencia»."),
		})
	}
	if (r.value.entregas.pendientes) {
		lista.push({
			theme: "blue",
			title: __("{0} e-CF por entregar al comprador", [r.value.entregas.pendientes]),
			description: __("Se entregan solos en segundo plano a los compradores que son receptores electrónicos."),
		})
	}
	return lista
})

function vencida(fecha) {
	return new Date(`${fecha}T23:59:59`) < new Date()
}

function rutaEnvios(filtros) {
	const params = new URLSearchParams(Object.entries(filtros).filter(([, v]) => v))
	return `${rutaDocumento("Envio ECF")}?${params}`
}

const llamadaReenviar = useCall({ url: `${API}.ecf.emision.reenviar`, method: "POST", immediate: false })
const llamadaEntregar = useCall({ url: `${API}.ecf.emision.entregar`, method: "POST", immediate: false })

async function accion(llamada, fila, mensaje) {
	enCurso.value = fila.name
	try {
		const resultado = await llamada.submit({ envio: fila.name })
		toast.success(mensaje(__(resultado)))
		datos.reload()
	} catch (error) {
		toast.error(error.message || __("No se pudo completar la acción"))
	} finally {
		enCurso.value = null
	}
}

const reenviar = (fila) => accion(llamadaReenviar, fila, (estado) => __("e-CF {0}: {1}", [fila.encf, estado]))
const entregar = (fila) => accion(llamadaEntregar, fila, (estado) => __("Entrega de {0}: {1}", [fila.encf, estado]))
</script>

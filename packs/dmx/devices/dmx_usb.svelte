<script lang="ts">
	import type { DeviceConfigProps } from '$lib/packs/components';

	import { dmxApi } from '../api';

	// Configuration d'une interface DMX USB : le port série est choisi parmi ceux que la machine
	// expose réellement (route apportée par ce pack), avec une saisie libre en repli.
	let { config, onChange }: DeviceConfigProps = $props();

	const MANUAL = '__manual__';
	let ports = $state<string[]>([]);
	let manual = $state(false);

	$effect(() => {
		dmxApi
			.listSerialPorts()
			.then((p) => (ports = p))
			.catch(() => (ports = []));
	});

	const set = (patch: Record<string, unknown>) => onChange({ ...config, ...patch });
	const port = $derived((config.port as string) ?? '');
</script>

<div class="row">
	<select
		value={manual || (port && !ports.includes(port)) ? MANUAL : port}
		onchange={(e) => {
			const v = e.currentTarget.value;
			manual = v === MANUAL;
			if (!manual) set({ port: v });
		}}
	>
		{#each ports as p (p)}
			<option value={p}>{p}</option>
		{/each}
		<option value={MANUAL}>Autre (saisir manuellement)</option>
	</select>
	<input
		type="number"
		placeholder="Baudrate"
		value={(config.baudrate as number) ?? 250000}
		oninput={(e) => set({ baudrate: Number(e.currentTarget.value) })}
	/>
</div>
{#if manual || (port && !ports.includes(port))}
	<input
		type="text"
		placeholder="Port série (ex. /dev/tty.usbserial)"
		value={port}
		oninput={(e) => set({ port: e.currentTarget.value })}
	/>
{/if}
{#if ports.length === 0}
	<p class="hint">Aucun port série détecté sur cette machine pour le moment.</p>
{/if}

<style>
	.row {
		display: flex;
		gap: 8px;
	}
	.row > * {
		flex: 1;
	}
	.hint {
		font-size: 11px;
		color: var(--text-hint);
	}
</style>

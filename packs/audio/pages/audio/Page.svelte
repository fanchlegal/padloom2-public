<script lang="ts">
	import type { PageProps } from '$lib/pages/registry';

	import { audioApi } from '../../api';

	// Réglages globaux de la lecture audio. Un seul pour l'instant : la carte son utilisée par
	// TOUTES les lectures (ce n'est pas réglable par bloc, cf. le backlog E2 « routage audio
	// multi-sorties » du cahier des charges).
	let {}: PageProps = $props();

	let devices = $state<{ index: number; name: string; is_default: boolean }[]>([]);
	let current = $state<number | string | null>(null);
	let error = $state<string | null>(null);

	$effect(() => {
		Promise.all([audioApi.listAudioOutputDevices(), audioApi.getAudioOutputDevice()])
			.then(([list, active]) => {
				devices = list;
				current = active.device;
			})
			.catch((e) => (error = (e as Error).message));
	});

	async function change(value: string) {
		try {
			const result = await audioApi.setAudioOutputDevice(value === '' ? null : Number(value));
			current = result.device;
			error = null;
		} catch (e) {
			error = (e as Error).message;
		}
	}
</script>

<div class="page">
	<div class="page-header">
		<div>
			<div class="eyebrow">Déclarer</div>
			<h1>Sortie audio</h1>
		</div>
	</div>

	{#if error}<p class="error">{error}</p>{/if}

	<section>
		<h2>Sortie audio</h2>
		<p class="hint">
			Périphérique matériel utilisé pour toutes les lectures (un seul réglage global, pas par bloc).
		</p>
		<select value={current ?? ''} onchange={(e) => change(e.currentTarget.value)}>
			<option value="">Défaut système</option>
			{#each devices as device (device.index)}
				<option value={device.index}>
					{device.name}{device.is_default ? ' (défaut système)' : ''}
				</option>
			{/each}
		</select>
	</section>
</div>

<style>
	.page {
		padding: 24px;
		max-width: 620px;
	}
	h2 {
		font-size: 14px;
		margin: 0 0 4px;
	}
	.hint {
		font-size: 12px;
		color: var(--text-hint);
		margin: 0 0 8px;
		line-height: 1.5;
	}
	.error {
		color: var(--red);
		font-size: 13px;
	}
	select {
		font-size: 13px;
		padding: 7px 9px;
		border-radius: 7px;
		border: 1px solid var(--border-visible);
		background: var(--surface-2);
		color: var(--text-primary);
		min-width: 320px;
	}
</style>

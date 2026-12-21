<script lang="ts">
	import { api } from '$lib/api';
	import type { BindingEditorProps } from '$lib/packs/components';
	import type { Device } from '$lib/types';

	import { midiApi } from '../api';
	import type { MidiBinding } from '../types';

	// Éditeur du déclencheur « midi » d'un widget : apprentissage du geste physique plutôt que
	// saisie d'un numéro de note. Apporté par ce pack (R4b) — le panneau du Déclencheur rend
	// l'éditeur de chaque `kind` de Binding déclaré, sans savoir ce que « midi » veut dire.
	let { widgetId, config, onSave, onClear }: BindingEditorProps = $props();

	const binding = $derived(config as MidiBinding | null);

	let devices = $state<Device[]>([]);
	let learnDeviceId = $state<number | null>(null);
	let learning = $state(false);
	let learnError = $state<string | null>(null);

	$effect(() => {
		// Les Devices MIDI du projet courant, pour choisir sur quel port écouter.
		api
			.listDeviceKinds()
			.then(() => api.listDevices(Number(localStorage.getItem('padloom2:project_id')) || 1))
			.then((all) => (devices = all.filter((d) => d.kind === 'midi')))
			.catch(() => (devices = []));
	});

	const deviceName = (id: number) => devices.find((d) => d.id === id)?.name ?? `#${id}`;

	async function startLearn() {
		if (learnDeviceId === null) {
			learnError = "Choisis d'abord un Device MIDI.";
			return;
		}
		learning = true;
		learnError = null;
		try {
			const result = await midiApi.midiLearn(learnDeviceId);
			await onSave({
				device_id: learnDeviceId,
				message: result.message,
				note: result.note ?? undefined,
				controller: result.controller ?? undefined,
				channel: result.channel
			});
		} catch (e) {
			learnError = (e as Error).message;
		} finally {
			learning = false;
		}
	}
</script>

<div class="midi-binding">
	<span class="field-label">Contrôle physique</span>
	{#if binding}
		<p class="binding-summary">
			{deviceName(binding.device_id)} · {binding.message === 'note'
				? `note ${binding.note}`
				: `CC ${binding.controller}`} · canal
			{binding.channel}
		</p>
		<button type="button" class="btn btn-danger" onclick={onClear}> Supprimer la liaison </button>
	{:else}
		<select bind:value={learnDeviceId}>
			<option value={null}>— Device MIDI —</option>
			{#each devices as device (device.id)}
				<option value={device.id}>{device.name}</option>
			{/each}
		</select>
		<button type="button" class="btn btn-primary" disabled={learning} onclick={startLearn}>
			{learning ? 'En écoute… (appuie sur le bouton)' : 'Apprendre'}
		</button>
		{#if learnError}
			<p class="learn-error">{learnError}</p>
		{/if}
		{#if devices.length === 0}
			<span class="empty-hint">Aucun device MIDI — crée-en un dans "Périphériques".</span>
		{/if}
	{/if}
	<span class="field-label"
		>Déclenché aussi par un clic Player ou un appel API — pas de réglage nécessaire pour ça.</span
	>
</div>

<style>
	.midi-binding {
		display: flex;
		flex-direction: column;
		gap: 6px;
		margin-bottom: 14px;
	}
	.midi-binding select {
		font-size: 12px;
		padding: 7px 8px;
		border-radius: 6px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-2);
		color: var(--text-primary);
	}
	.midi-binding .btn {
		justify-content: center;
	}
	.binding-summary {
		font-size: 12px;
		color: var(--text-primary);
	}
	.learn-error {
		font-size: 11px;
		color: var(--red);
	}
	.field-label {
		font-size: 11px;
		color: var(--text-hint);
	}
	.empty-hint {
		font-size: 11px;
		color: var(--text-hint);
	}
</style>

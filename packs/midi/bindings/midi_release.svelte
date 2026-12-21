<script lang="ts">
	import { api } from '$lib/api';
	import type { BindingEditorProps } from '$lib/packs/components';
	import type { Device } from '$lib/types';

	import { midiApi } from '../api';
	import type { MidiBinding } from '../types';

	// Éditeur du déclencheur « midi_release » : le MÊME bouton physique que le déclencheur
	// « midi » juste au-dessus, mais au moment où on lève le doigt. Un pad de flash porte les
	// deux, et son flow les sépare avec un bloc Condition (`v > 0`).
	//
	// Volontairement une copie de `midi.svelte` plutôt qu'un composant partagé à deux modes :
	// cf. CAHIER_DES_CHARGES.md §2, invariant 6.
	let { widgetId, config, onSave, onClear }: BindingEditorProps = $props();

	const binding = $derived(config as MidiBinding | null);

	let devices = $state<Device[]>([]);
	let learnDeviceId = $state<number | null>(null);
	let learning = $state(false);
	let learnError = $state<string | null>(null);

	$effect(() => {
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
			// On apprend sur l'APPUI (c'est le geste naturel), on déclenchera au relâchement du
			// même bouton : c'est la même signature note/canal des deux côtés.
			const result = await midiApi.midiLearn(learnDeviceId);
			if (result.message !== 'note') {
				learnError = "Un fader ou un knob n'a pas de relâchement — utilise un bouton.";
				return;
			}
			await onSave({
				device_id: learnDeviceId,
				message: result.message,
				note: result.note ?? undefined,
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
	<span class="field-label">Bouton relâché</span>
	{#if binding}
		<p class="binding-summary">
			{deviceName(binding.device_id)} · note {binding.note} · canal {binding.channel}
		</p>
		<button type="button" class="btn btn-danger" onclick={onClear}>
			Supprimer la liaison
		</button>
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
	<span class="field-label">
		Déclenche ce widget quand on LÈVE le doigt, avec v = 0 (l'appui, lui, passe par le
		déclencheur ci-dessus). Pour un flash maintenu : Condition « v&nbsp;&gt;&nbsp;0 », puis
		allumer sur `true` et rendre la lumière sur `false`.
	</span>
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

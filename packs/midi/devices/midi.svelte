<script lang="ts">
	import type { DeviceConfigProps } from '$lib/packs/components';

	import { midiApi } from '../api';

	// Configuration d'un contrôleur MIDI : le port est choisi parmi ceux que la machine expose
	// réellement, et le profil matériel décide de l'encodage du retour LED (cf. DEC-11).
	let { config, onChange }: DeviceConfigProps = $props();

	const MANUAL = '__manual__';
	const PROFILES = [
		['', 'Profil matériel (retour LED) — aucun'],
		['apc_mini_mk2', 'AKAI APC mini mk2'],
		['launchpad_x', 'Novation Launchpad X'],
		['launchpad_mini', 'Novation Launchpad Mini'],
		['launchpad_mk2', 'Novation Launchpad Mk2'],
		['launchpad_pro', 'Novation Launchpad Pro']
	] as const;

	let ports = $state<string[]>([]);
	let manual = $state(false);

	$effect(() => {
		midiApi
			.listMidiPorts()
			.then((p) => (ports = p))
			.catch(() => (ports = []));
	});

	const set = (patch: Record<string, unknown>) => onChange({ ...config, ...patch });
	const portName = $derived((config.port_name as string) ?? '');
</script>

<select
	value={manual || (portName && !ports.includes(portName)) ? MANUAL : portName}
	onchange={(e) => {
		const v = e.currentTarget.value;
		manual = v === MANUAL;
		if (!manual) set({ port_name: v });
	}}
>
	{#each ports as p (p)}
		<option value={p}>{p}</option>
	{/each}
	<option value={MANUAL}>Autre (saisir manuellement)</option>
</select>
{#if manual || (portName && !ports.includes(portName))}
	<input
		type="text"
		placeholder="Nom du port MIDI"
		value={portName}
		oninput={(e) => set({ port_name: e.currentTarget.value })}
	/>
{/if}
{#if ports.length === 0}
	<p class="hint">Aucun port MIDI détecté sur cette machine pour le moment.</p>
{/if}

<select
	value={(config.hardware_profile as string) ?? ''}
	onchange={(e) => set({ hardware_profile: e.currentTarget.value || undefined })}
>
	{#each PROFILES as [value, label] (value)}
		<option {value}>{label}</option>
	{/each}
</select>

<style>
	select,
	input,
	.hint {
		width: 100%;
	}
	.hint {
		font-size: 11px;
		color: var(--text-hint);
	}
</style>

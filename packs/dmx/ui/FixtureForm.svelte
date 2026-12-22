<script lang="ts">
	import type { Device } from '$lib/types';
	import type { Fixture, FixtureProfile } from '../types';
	import { STOCK_PROFILES } from './stock-profiles';

	let {
		fixture = null,
		devices,
		existingCategories = [],
		profiles = [],
		onSaveProfile,
		onSave,
		onCancel
	}: {
		fixture?: Fixture | null;
		devices: Device[];
		existingCategories?: string[];
		// Modèles de l'utilisateur, proposés avec ceux livrés : à la création, en choisir un
		// pré-remplit les rôles.
		profiles?: FixtureProfile[];
		onSaveProfile?: (data: {
			name: string;
			category: string | null;
			roles: Record<string, number>;
		}) => void;
		onSave: (data: {
			name: string;
			device_id: number;
			base_channel: number;
			roles: Record<string, number>;
			category: string | null;
		}) => void;
		onCancel?: () => void;
	} = $props();

	const dmxDevices = devices.filter((d) => d.kind === 'dmx_artnet' || d.kind === 'dmx_usb');

	let name = $state(fixture?.name ?? '');
	let category = $state(fixture?.category ?? '');
	let deviceId = $state<number | null>(fixture?.device_id ?? dmxDevices[0]?.id ?? null);
	let baseChannel = $state(fixture?.base_channel ?? 1);
	// Un rôle = un nom libre + son décalage par rapport au canal de base. Les noms courants sont
	// suggérés (le widget `light` et le retour LED lisent red/green/blue/dimmer) ; tout autre nom
	// fonctionne, ex. « mode » pour le canal de macros d'un projecteur.
	const ROLE_SUGGESTIONS = [
		'red',
		'green',
		'blue',
		'white',
		'amber',
		'uv',
		'dimmer',
		'strobe',
		'mode',
		'pan',
		'tilt',
		'speed'
	];
	let rows = $state<{ role: string; offset: number | '' }[]>(
		Object.entries(fixture?.roles ?? {}).map(([role, offset]) => ({ role, offset }))
	);
	let profileId = $state<number | ''>('');
	const isStock = $derived(profileId !== '' && profileId < 0);
	let filledName = '';
	let filledCategory = '';

	function applyProfile() {
		const profile = [...profiles, ...STOCK_PROFILES].find((p) => p.id === profileId);
		if (!profile) return;
		rows = Object.entries(profile.roles).map(([role, offset]) => ({ role, offset }));
		// Un nom tapé à la main reste ; ce qu'un modèle essayé juste avant a rempli laisse la place.
		if (!name.trim() || name === filledName) name = filledName = profile.name;
		if (profile.category || category === filledCategory)
			category = filledCategory = profile.category ?? '';
	}

	function buildRoles(): Record<string, number> {
		const roles: Record<string, number> = {};
		for (const { role, offset } of rows) {
			if (role.trim() && offset !== '') roles[role.trim()] = Number(offset);
		}
		return roles;
	}

	function saveProfile() {
		if (!name.trim()) return;
		onSaveProfile?.({ name: name.trim(), category: category.trim() || null, roles: buildRoles() });
	}

	function submit() {
		if (!name.trim() || !deviceId) return;
		onSave({
			name: name.trim(),
			device_id: deviceId,
			base_channel: baseChannel,
			roles: buildRoles(),
			category: category.trim() || null
		});
	}
</script>

<form class="fixture-form" onsubmit={(e) => (e.preventDefault(), submit())}>
	{#snippet options(list: FixtureProfile[])}
		{#each list as p (p.id)}
			<option value={p.id}>
				{p.name} ({p.channel_count}
				{p.channel_count > 1 ? 'canaux' : 'canal'})
			</option>
		{/each}
	{/snippet}
	{#if !fixture}
		<label class="field">
			Modèle
			<select bind:value={profileId} onchange={applyProfile}>
				<option value="">— Aucun (rôles à la main) —</option>
				{#if profiles.length > 0}
					<optgroup label="Mes modèles">{@render options(profiles)}</optgroup>
				{/if}
				<optgroup label="Livrés avec padloom2">{@render options(STOCK_PROFILES)}</optgroup>
			</select>
		</label>
		{#if isStock}
			<p class="hint">
				L'ordre des canaux change d'un appareil à l'autre : compare les rôles ci-dessous au tableau
				DMX de sa notice, et corrige les décalages si besoin.
			</p>
		{/if}
	{/if}
	<div class="row">
		<input type="text" placeholder="Nom" bind:value={name} />
		<select bind:value={deviceId} disabled={!!fixture}>
			{#if dmxDevices.length === 0}
				<option value={null}>— Aucun device DMX —</option>
			{/if}
			{#each dmxDevices as device (device.id)}
				<option value={device.id}>{device.name}</option>
			{/each}
		</select>
	</div>
	<div class="row">
		<label class="field">
			Canal de base
			<input type="number" min="1" max="512" bind:value={baseChannel} />
		</label>
		<label class="field">
			Catégorie
			<input
				type="text"
				list="category-options"
				placeholder="Face, PAR, Lyre…"
				bind:value={category}
			/>
			<datalist id="category-options">
				{#each existingCategories as c (c)}
					<option value={c}></option>
				{/each}
			</datalist>
		</label>
	</div>
	<p class="hint">Rôles : canal réel = canal de base + décalage (0 = le canal de base).</p>
	<div class="roles">
		{#each rows as row, i (i)}
			<div class="role-row">
				<input type="text" list="role-options" placeholder="rôle" bind:value={row.role} />
				<input type="number" min="0" max="511" placeholder="+0" bind:value={row.offset} />
				<button
					type="button"
					class="btn btn-secondary"
					title="Retirer"
					onclick={() => rows.splice(i, 1)}>✕</button
				>
			</div>
		{/each}
		<datalist id="role-options">
			{#each ROLE_SUGGESTIONS as r (r)}
				<option value={r}></option>
			{/each}
		</datalist>
		<button
			type="button"
			class="btn btn-secondary"
			onclick={() => rows.push({ role: '', offset: rows.length })}
		>
			+ Rôle
		</button>
	</div>
	<div class="actions">
		<button type="submit" class="btn btn-primary" disabled={dmxDevices.length === 0}>
			{fixture ? 'Enregistrer' : 'Créer'}
		</button>
		{#if onSaveProfile}
			<button
				type="button"
				class="btn btn-secondary"
				title="Garde ce nom, cette catégorie et ces rôles comme modèle pour de futurs projecteurs"
				disabled={!name.trim() || Object.keys(buildRoles()).length === 0}
				onclick={saveProfile}>Enregistrer comme modèle</button
			>
		{/if}
		{#if onCancel}
			<button type="button" class="btn btn-secondary" onclick={onCancel}>Annuler</button>
		{/if}
	</div>
</form>

<style>
	.fixture-form {
		display: flex;
		flex-direction: column;
		gap: 8px;
	}
	.row {
		display: flex;
		gap: 8px;
	}
	.field {
		display: flex;
		flex-direction: column;
		gap: 4px;
		font-size: 11px;
		color: var(--text-hint);
	}
	input,
	select {
		flex: 1;
		padding: 8px 10px;
		border-radius: 8px;
		background: var(--surface-2);
		border: 1px solid var(--border-visible);
		color: var(--text-primary);
		font-size: 13px;
	}
	.hint {
		font-size: 11px;
		color: var(--text-hint);
	}
	.roles {
		display: flex;
		flex-direction: column;
		gap: 6px;
	}
	.role-row {
		display: flex;
		gap: 6px;
	}
	.role-row input[type='number'] {
		flex: 0 0 80px;
	}
	.actions {
		display: flex;
		gap: 8px;
	}
</style>

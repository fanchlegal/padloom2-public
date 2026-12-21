<script lang="ts">
	import type { PageProps } from '$lib/pages/registry';

	let {}: PageProps = $props();

	import { api } from '$lib/api';
	import { projectStore } from '$lib/project-store.svelte';
	import { invalidateEntities } from '$lib/entities.svelte';
	import type { Device } from '$lib/types';
	import type { HueLight } from '../../types';
	import { hueApi, type BridgeLight } from '../../api';

	let lights = $state<HueLight[]>([]);
	let devices = $state<Device[]>([]);
	let error = $state<string | null>(null);

	let editing = $state<{ id: number | null; name: string; device_id: number | null; light_id: string } | null>(null);
	let browsing = $state(false);
	let browseError = $state<string | null>(null);
	let bridgeLights = $state<BridgeLight[]>([]);

	async function refresh(projectId: number) {
		try {
			lights = await api.listEntities<HueLight>('hue_light', projectId);
			devices = (await api.listDevices(projectId)).filter((d) => d.kind === 'hue_bridge');
			error = null;
		} catch (e) {
			error = (e as Error).message;
		}
	}
	$effect(() => {
		if (projectStore.currentProjectId) refresh(projectStore.currentProjectId);
	});

	function deviceName(deviceId: number): string {
		return devices.find((d) => d.id === deviceId)?.name ?? `#${deviceId}`;
	}

	function startCreate() {
		editing = { id: null, name: '', device_id: devices[0]?.id ?? null, light_id: '' };
		bridgeLights = [];
		browseError = null;
	}

	function startEdit(light: HueLight) {
		editing = { id: light.id, name: light.name, device_id: light.device_id, light_id: light.light_id };
		bridgeLights = [];
		browseError = null;
	}

	async function browse() {
		if (!editing?.device_id) return;
		browsing = true;
		browseError = null;
		try {
			bridgeLights = await hueApi.listBridgeLights(editing.device_id);
			if (bridgeLights.length === 0) browseError = 'Le bridge ne renvoie aucune lampe.';
		} catch (e) {
			browseError = (e as Error).message;
			bridgeLights = [];
		} finally {
			browsing = false;
		}
	}

	function pick(entry: BridgeLight) {
		if (!editing) return;
		editing.light_id = entry.id;
		if (!editing.name) editing.name = entry.name;
	}

	async function save() {
		if (!editing || !editing.device_id || !projectStore.currentProjectId) return;
		try {
			const data = { device_id: editing.device_id, light_id: editing.light_id };
			if (editing.id === null) {
				await api.createEntity('hue_light', { name: editing.name, project_id: projectStore.currentProjectId, data });
			} else {
				await api.updateEntity('hue_light', editing.id, { name: editing.name, data });
			}
			editing = null;
			invalidateEntities('hue_light');
			await refresh(projectStore.currentProjectId);
		} catch (e) {
			error = (e as Error).message;
		}
	}

	async function remove(light: HueLight) {
		if (!confirm(`Supprimer « ${light.name} » ?`)) return;
		try {
			await api.deleteEntity('hue_light', light.id);
			invalidateEntities('hue_light');
			if (projectStore.currentProjectId) await refresh(projectStore.currentProjectId);
		} catch (e) {
			error = (e as Error).message;
		}
	}
</script>

<svelte:head><title>Lampes Hue — padloom2</title></svelte:head>

<div class="page">
	<div class="page-header">
		<div>
			<div class="eyebrow">Déclarer</div>
			<h1>Lampes Hue</h1>
		</div>
		<button type="button" class="btn btn-primary" onclick={startCreate} disabled={devices.length === 0}>
			+ Ajouter
		</button>
	</div>

	{#if devices.length === 0}
		<p class="hint">
			Aucun bridge Hue déclaré. Crée d'abord un périphérique de type « Bridge Hue » dans
			<em>Déclarer → Périphériques</em>.
		</p>
	{/if}

	{#if error}<p class="error">{error}</p>{/if}

	{#if editing}
		<form
			class="form"
			onsubmit={(e) => {
				e.preventDefault();
				save();
			}}
		>
			<label class="field">
				<span>Nom</span>
				<input type="text" bind:value={editing.name} required />
			</label>
			<label class="field">
				<span>Bridge</span>
				<select bind:value={editing.device_id}>
					{#each devices as d (d.id)}
						<option value={d.id}>{d.name}</option>
					{/each}
				</select>
			</label>
			<label class="field">
				<span>Identifiant Hue</span>
				<div class="browse-row">
					<input type="text" placeholder="1" bind:value={editing.light_id} required />
					<button type="button" class="btn btn-secondary" onclick={browse} disabled={!editing.device_id || browsing}>
						{browsing ? 'Recherche…' : 'Parcourir le bridge'}
					</button>
				</div>
			</label>

			{#if browseError}<p class="error">{browseError}</p>{/if}
			{#if bridgeLights.length > 0}
				<ul class="bridge-lights">
					{#each bridgeLights as entry (entry.id)}
						<li>
							<button type="button" onclick={() => pick(entry)}>
								<strong>{entry.name}</strong>
								<span class="hint">#{entry.id}</span>
							</button>
						</li>
					{/each}
				</ul>
			{/if}

			<div class="actions">
				<button type="submit" class="btn btn-primary">Enregistrer</button>
				<button type="button" class="btn btn-secondary" onclick={() => (editing = null)}>Annuler</button>
			</div>
		</form>
	{/if}

	<ul class="rows">
		{#each lights as light (light.id)}
			<li>
				<div class="row-line">
					<div class="row-main">
						<strong>{light.name}</strong>
						<span class="summary">{deviceName(light.device_id)} · #{light.light_id}</span>
					</div>
					<div class="row-actions">
						<button type="button" class="btn btn-secondary" onclick={() => startEdit(light)}>Modifier</button>
						<button type="button" class="btn btn-danger" onclick={() => remove(light)}>Supprimer</button>
					</div>
				</div>
			</li>
		{:else}
			<li class="empty">Rien pour l'instant.</li>
		{/each}
	</ul>
</div>

<style>
	.page {
		padding: 24px;
		max-width: 820px;
	}
	.page-header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		margin-bottom: 16px;
	}
	.eyebrow {
		font-size: 11px;
		text-transform: uppercase;
		color: var(--text-hint);
	}
	h1 {
		margin: 2px 0 0;
		font-size: 20px;
	}
	.error {
		color: var(--red);
		font-size: 13px;
	}
	.hint {
		font-size: 11px;
		color: var(--text-hint);
		line-height: 1.4;
	}
	.form {
		display: flex;
		flex-direction: column;
		gap: 12px;
		padding: 16px;
		margin-bottom: 20px;
		border: 1px solid var(--border-subtle);
		border-radius: 10px;
		background: var(--surface-1);
	}
	.field {
		display: flex;
		flex-direction: column;
		gap: 4px;
		font-size: 12px;
		color: var(--text-secondary);
	}
	.field input[type='text'],
	.field select {
		font-size: 13px;
		padding: 6px 8px;
		border-radius: 6px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-2);
		color: var(--text-primary);
	}
	.browse-row {
		display: flex;
		gap: 8px;
	}
	.browse-row input {
		flex: 1;
	}
	.bridge-lights {
		list-style: none;
		margin: 0;
		padding: 0;
		display: flex;
		flex-direction: column;
		gap: 4px;
		max-height: 220px;
		overflow-y: auto;
	}
	.bridge-lights button {
		width: 100%;
		display: flex;
		flex-direction: column;
		align-items: flex-start;
		gap: 2px;
		padding: 6px 10px;
		border: 1px solid var(--border-subtle);
		border-radius: 6px;
		background: var(--surface-2);
		color: var(--text-primary);
		cursor: pointer;
		text-align: left;
	}
	.bridge-lights button:hover {
		background: var(--surface-3, var(--surface-2));
	}
	.actions {
		display: flex;
		gap: 8px;
	}
	.rows {
		list-style: none;
		margin: 0;
		padding: 0;
		display: flex;
		flex-direction: column;
		gap: 6px;
	}
	.rows li {
		padding: 10px 12px;
		border: 1px solid var(--border-subtle);
		border-radius: 8px;
		background: var(--surface-1);
	}
	.rows li.empty {
		display: flex;
		justify-content: center;
		color: var(--text-hint);
		font-size: 12px;
	}
	.row-line {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 12px;
	}
	.row-main {
		display: flex;
		flex-direction: column;
		gap: 2px;
		min-width: 0;
	}
	.summary {
		font-size: 11px;
		color: var(--text-hint);
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.row-actions {
		display: flex;
		gap: 6px;
		flex-shrink: 0;
	}
</style>

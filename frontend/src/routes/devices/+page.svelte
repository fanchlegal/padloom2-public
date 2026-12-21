<script lang="ts">
	import { api } from '$lib/api';
	import { projectStore } from '$lib/project-store.svelte';
	import type { Device } from '$lib/types';
	import DeviceForm from '$lib/components/DeviceForm.svelte';
	import { deviceIcon } from '$lib/packs/components';

	// Les libellés des `kind` viennent des packs installés (`GET /api/devices/kinds`) : le noyau
	// n'en code aucun (R4b).
	let kindLabels = $state<Record<string, string>>({});

	$effect(() => {
		api
			.listDeviceKinds()
			.then((k) => (kindLabels = k))
			.catch(() => (kindLabels = {}));
	});

	// Couleur stable par famille de `kind` (le préfixe avant `_`), tirée d'une palette
	// neutre : le noyau ne connaît aucun protocole, il ne fait que hacher la chaîne (R4b).
	const KIND_COLORS = ['--orange', '--blue', '--pink', '--green', '--purple'];

	function kindColor(kind: string): string {
		const family = kind.split('_')[0];
		let h = 0;
		for (const c of family) h = (h * 31 + c.charCodeAt(0)) % 997;
		return `var(${KIND_COLORS[h % KIND_COLORS.length]})`;
	}

	let devices = $state<Device[]>([]);
	let error = $state<string | null>(null);
	let creating = $state(false);
	let editingId = $state<number | null>(null);
	let search = $state('');

	async function refresh(projectId: number) {
		try {
			devices = await api.listDevices(projectId);
		} catch (e) {
			error = (e as Error).message;
		}
	}
	$effect(() => {
		if (projectStore.currentProjectId) refresh(projectStore.currentProjectId);
	});

	async function handleCreate(data: { name: string; kind: string; config: unknown }) {
		if (!projectStore.currentProjectId) return;
		try {
			await api.createDevice({ ...data, project_id: projectStore.currentProjectId });
			creating = false;
			await refresh(projectStore.currentProjectId);
		} catch (e) {
			error = (e as Error).message;
		}
	}

	async function handleUpdate(id: number, data: { name: string; config: unknown }) {
		if (!projectStore.currentProjectId) return;
		try {
			await api.updateDevice(id, data);
			editingId = null;
			await refresh(projectStore.currentProjectId);
		} catch (e) {
			error = (e as Error).message;
		}
	}

	async function handleDelete(id: number) {
		if (!projectStore.currentProjectId) return;
		try {
			await api.deleteDevice(id);
			await refresh(projectStore.currentProjectId);
		} catch (e) {
			error = (e as Error).message;
		}
	}

	const query = $derived(search.trim().toLowerCase());
	const filteredDevices = $derived(
		query
			? devices.filter(
					(d) =>
						d.name.toLowerCase().includes(query) ||
						(kindLabels[d.kind] ?? d.kind).toLowerCase().includes(query)
				)
			: devices
	);

	/** Le contenu de `config`, tel quel. Le noyau ne sait pas ce qu'est un univers Art-Net ni
	 *  un port série : il affiche ce que le pack y a mis (R4b). */
	function configRows(device: Device): { k: string; v: string }[] {
		return Object.entries(device.config)
			.filter(([, v]) => v !== null && v !== undefined && v !== '')
			.map(([k, v]) => ({ k: k.replace(/_/g, ' '), v: String(v) }));
	}
</script>

<svelte:head>
	<title>Périphériques — padloom2</title>
</svelte:head>

<div class="page">
	<div class="page-header">
		<div>
			<div class="eyebrow">Déclarer</div>
			<h1>Périphériques</h1>
		</div>
		<div class="header-actions">
			<div class="search-field">
				<svg width="14" height="14" viewBox="0 0 14 14" fill="none"
					><circle cx="6" cy="6" r="4.4" stroke="currentColor" stroke-width="1.3" /><path
						d="M12 12L9.5 9.5"
						stroke="currentColor"
						stroke-width="1.3"
						stroke-linecap="round"
					/></svg
				>
				<input type="text" placeholder="Rechercher un périphérique…" bind:value={search} />
			</div>
			<button type="button" class="btn btn-primary" onclick={() => (creating = true)}>
				<svg width="13" height="13" viewBox="0 0 13 13" fill="none"
					><path
						d="M6.5 1.5V11.5M1.5 6.5H11.5"
						stroke="currentColor"
						stroke-width="1.6"
						stroke-linecap="round"
					/></svg
				>
				Nouveau périphérique
			</button>
		</div>
	</div>

	{#if error}
		<div class="banner error">
			<svg width="15" height="15" viewBox="0 0 15 15" fill="none"
				><path
					d="M7.5 1.5L14 13H1L7.5 1.5Z"
					stroke="currentColor"
					stroke-width="1.3"
					stroke-linejoin="round"
				/><path
					d="M7.5 6V9"
					stroke="currentColor"
					stroke-width="1.3"
					stroke-linecap="round"
				/><circle cx="7.5" cy="11" r="0.7" fill="currentColor" /></svg
			>
			<span>{error}</span>
		</div>
	{/if}

	{#if creating}
		<div class="create-form">
			<DeviceForm onSave={handleCreate} onCancel={() => (creating = false)} />
		</div>
	{/if}

	<div class="grid">
		{#each filteredDevices as device (device.id)}
			<div class="device-card" class:editing={editingId === device.id}>
				{#if editingId === device.id}
					<div class="edit-wrap">
						<DeviceForm
							{device}
							onSave={(data) => handleUpdate(device.id, { name: data.name, config: data.config })}
							onCancel={() => (editingId = null)}
						/>
					</div>
				{:else}
					<div class="head">
						<span class="kind-chip" style:color={kindColor(device.kind)}>
							{#if deviceIcon(device.kind)}
								{@const Icon = deviceIcon(device.kind)!}
								<Icon />
							{:else}
								<svg width="15" height="15" viewBox="0 0 15 15" fill="none"
									><rect
										x="1.5"
										y="1.5"
										width="12"
										height="12"
										rx="2.5"
										stroke="currentColor"
										stroke-width="1.3"
									/></svg
								>
							{/if}
						</span>
						<div class="titles">
							<span class="name">{device.name}</span>
							<span class="kind-label" style:color={kindColor(device.kind)}
								>{kindLabels[device.kind] ?? device.kind}</span
							>
						</div>
					</div>
					<div class="config-rows">
						{#each configRows(device) as row (row.k)}
							<div class="config-row">
								<span class="k">{row.k}</span><span class="v">{row.v}</span>
							</div>
						{/each}
					</div>
					<div class="actions">
						<button type="button" class="btn btn-secondary" onclick={() => (editingId = device.id)}>
							Modifier
						</button>
						<button type="button" class="btn btn-danger" onclick={() => handleDelete(device.id)}>
							Supprimer
						</button>
					</div>
				{/if}
			</div>
		{/each}
	</div>
	{#if devices.length === 0}
		<p class="empty-hint">Aucun périphérique pour l'instant.</p>
	{:else if filteredDevices.length === 0}
		<p class="empty-hint">Aucun résultat pour « {search} ».</p>
	{/if}
</div>

<style>
	.create-form {
		border-radius: 11px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-1);
		padding: 14px;
		margin-bottom: 16px;
	}
	.grid {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
		gap: 12px;
		margin-bottom: 8px;
	}
	.device-card {
		border-radius: 11px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-1);
		overflow: hidden;
	}
	.device-card.editing {
		grid-column: 1 / -1;
	}
	.device-card .edit-wrap {
		padding: 14px;
	}
	.head {
		display: flex;
		align-items: center;
		gap: 10px;
		padding: 13px 14px 12px;
		border-bottom: 1px solid var(--border-subtle);
	}
	.kind-chip {
		width: 30px;
		height: 30px;
		border-radius: 8px;
		display: flex;
		align-items: center;
		justify-content: center;
		flex-shrink: 0;
		/* Teinte dérivée de la couleur du `kind` posée en ligne : pas de règle par protocole. */
		background: color-mix(in srgb, currentColor 14%, transparent);
	}
	.titles {
		min-width: 0;
	}
	.name {
		font-size: 13.5px;
		font-weight: 600;
		display: block;
	}
	.kind-label {
		font-size: 10.5px;
		text-transform: uppercase;
		letter-spacing: 0.05em;
	}
	.config-rows {
		padding: 11px 14px 13px;
		display: flex;
		flex-direction: column;
		gap: 7px;
	}
	.config-row {
		display: flex;
		justify-content: space-between;
		align-items: baseline;
		font-size: 12px;
		gap: 12px;
	}
	.config-row .k {
		color: var(--text-hint);
	}
	.config-row .v {
		font-family: var(--font-mono);
		color: var(--text-primary);
		font-size: 12px;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.actions {
		display: flex;
		gap: 8px;
		padding: 0 14px 13px;
	}
	.actions .btn {
		flex: 1;
		justify-content: center;
	}
</style>

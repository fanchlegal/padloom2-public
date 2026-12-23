<script lang="ts">
	import { tick } from 'svelte';
	import type { PageProps } from '$lib/pages/registry';

	// Page de pack : reçoit ses paramètres de route du registre, aucun ici.
	let {}: PageProps = $props();
	import { api } from '$lib/api';
	import { projectStore } from '$lib/project-store.svelte';
	import type { Device } from '$lib/types';
	import { dmxApi } from '../../api';
	import type { Fixture, FixtureProfile, PatchAlert } from '../../types';
	import PatchSheet from './PatchSheet.svelte';
	import FixtureForm from '$packs/dmx/ui/FixtureForm.svelte';

	const UNCATEGORIZED = 'Sans catégorie';
	const ROLE_COLORS: Record<string, string> = {
		red: '#ef4444',
		green: '#22c55e',
		blue: '#3b82f6',
		dimmer: '#e5e5e5'
	};

	let fixtures = $state<Fixture[]>([]);
	let alerts = $state<PatchAlert[]>([]);
	let profiles = $state<FixtureProfile[]>([]);
	let notice = $state<string | null>(null);
	let devices = $state<Device[]>([]);
	let error = $state<string | null>(null);
	let creating = $state(false);
	let editingId = $state<number | null>(null);
	let search = $state('');

	async function refresh(projectId: number) {
		try {
			fixtures = await api.listEntities<Fixture>('fixture', projectId);
			alerts = await dmxApi.patchAlerts(projectId);
			devices = await api.listDevices(projectId);
			profiles = await api.listEntities<FixtureProfile>('fixture_profile', null);
		} catch (e) {
			error = (e as Error).message;
		}
	}
	$effect(() => {
		if (projectStore.currentProjectId) refresh(projectStore.currentProjectId);
	});

	const projectName = $derived(
		projectStore.projects.find((p) => p.id === projectStore.currentProjectId)?.name ?? ''
	);

	// Relit d'abord : le simulateur, ou un autre écran, a pu changer une adresse depuis l'ouverture.
	async function print() {
		if (!projectStore.currentProjectId) return;
		error = null;
		await refresh(projectStore.currentProjectId);
		if (error) return;
		await tick();
		window.print();
	}

	function deviceName(deviceId: number): string {
		return devices.find((d) => d.id === deviceId)?.name ?? `#${deviceId}`;
	}

	function roleColor(role: string): string {
		return ROLE_COLORS[role] ?? 'var(--text-hint)';
	}

	const existingCategories = $derived(
		[...new Set(fixtures.map((f) => f.category).filter((c): c is string => !!c))].sort()
	);

	const query = $derived(search.trim().toLowerCase());
	const filteredFixtures = $derived(
		query
			? fixtures.filter(
					(f) =>
						f.name.toLowerCase().includes(query) ||
						(f.category ?? '').toLowerCase().includes(query) ||
						deviceName(f.device_id).toLowerCase().includes(query)
				)
			: fixtures
	);
	const categories = $derived.by(() => {
		const real = [
			...new Set(filteredFixtures.map((f) => f.category).filter((c): c is string => !!c))
		].sort();
		const hasUncategorized = filteredFixtures.some((f) => !f.category);
		return hasUncategorized ? [...real, UNCATEGORIZED] : real;
	});

	// Ce que l'utilisateur a ouvert ou replié, retenu par recherche : la relecture de la liste après un
	// enregistrement n'y touche pas, et effacer la recherche rend les catégories d'avant.
	let toggled = $state<Record<string, boolean>>({});
	const toggleKey = (category: string) => `${query}/${category}`;
	function isOpen(category: string): boolean {
		return toggled[toggleKey(category)] ?? (query.length > 0 || categories.length <= 1);
	}

	const conflicts = $derived(alerts.filter((a) => a.a_corriger));
	const shared = $derived(alerts.filter((a) => !a.a_corriger));
	const toFix = $derived(new Set(conflicts.flatMap((a) => a.projecteurs)));

	function fixturesFor(category: string): Fixture[] {
		return filteredFixtures.filter((f) => (f.category ?? UNCATEGORIZED) === category);
	}

	async function handleCreate(data: {
		name: string;
		device_id: number;
		base_channel: number;
		roles: Record<string, number>;
		category: string | null;
	}) {
		if (!projectStore.currentProjectId) return;
		try {
			await api.createEntity('fixture', {
				name: data.name,
				project_id: projectStore.currentProjectId,
				data: {
					device_id: data.device_id,
					base_channel: data.base_channel,
					roles: data.roles,
					category: data.category
				}
			});
			creating = false;
			await refresh(projectStore.currentProjectId);
		} catch (e) {
			error = (e as Error).message;
		}
	}

	async function handleSaveProfile(data: {
		name: string;
		category: string | null;
		roles: Record<string, number>;
		channel_count?: number;
	}) {
		try {
			await api.createEntity('fixture_profile', {
				name: data.name,
				data: {
					channel_count: data.channel_count,
					roles: data.roles,
					category: data.category
				}
			});
			profiles = await api.listEntities<FixtureProfile>('fixture_profile', null);
			notice = `Modèle « ${data.name} » enregistré : il est proposé à la création d'un projecteur.`;
		} catch (e) {
			error = (e as Error).message;
		}
	}

	async function handleDeleteProfile(profile: FixtureProfile) {
		try {
			await api.deleteEntity('fixture_profile', profile.id);
			profiles = await api.listEntities<FixtureProfile>('fixture_profile', null);
		} catch (e) {
			error = (e as Error).message;
		}
	}

	async function handleUpdate(
		id: number,
		data: {
			name: string;
			base_channel: number;
			roles: Record<string, number>;
			category: string | null;
		}
	) {
		if (!projectStore.currentProjectId) return;
		try {
			// `data` est remplacé en bloc côté API (R3) : on renvoie donc tous les champs.
			await api.updateEntity('fixture', id, {
				name: data.name,
				data: {
					device_id: fixtures.find((f) => f.id === id)?.device_id,
					base_channel: data.base_channel,
					roles: data.roles,
					category: data.category
				}
			});
			editingId = null;
			toggled[toggleKey(data.category || UNCATEGORIZED)] = true; // reste sous les yeux, même rangé ailleurs
			await refresh(projectStore.currentProjectId);
		} catch (e) {
			error = (e as Error).message;
		}
	}

	async function handleDelete(id: number) {
		if (!projectStore.currentProjectId) return;
		try {
			await api.deleteEntity('fixture', id);
			await refresh(projectStore.currentProjectId);
		} catch (e) {
			error = (e as Error).message;
		}
	}
</script>

<svelte:head>
	<title>Projecteurs — padloom2</title>
</svelte:head>

{#if fixtures.length > 0}
	<PatchSheet project={projectName} {fixtures} {alerts} {deviceName} />
{/if}

<div class="page">
	<div class="page-header">
		<div>
			<div class="eyebrow">Déclarer</div>
			<h1>Projecteurs</h1>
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
				<input type="text" placeholder="Rechercher un projecteur…" bind:value={search} />
			</div>
			<button
				type="button"
				class="btn btn-secondary"
				disabled={fixtures.length === 0}
				onclick={print}>Imprimer</button
			>
			<button type="button" class="btn btn-primary" onclick={() => (creating = true)}>
				<svg width="13" height="13" viewBox="0 0 13 13" fill="none"
					><path
						d="M6.5 1.5V11.5M1.5 6.5H11.5"
						stroke="currentColor"
						stroke-width="1.6"
						stroke-linecap="round"
					/></svg
				>
				Nouveau projecteur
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

	{#if conflicts.length > 0}
		<div class="banner warn">
			<div>
				<strong>Adresses à corriger</strong>
				<ul>
					{#each conflicts as a, i (i)}<li>{a.texte}</li>{/each}
				</ul>
			</div>
		</div>
	{/if}
	{#if shared.length > 0}
		<ul class="shared">
			{#each shared as a, i (i)}<li>{a.texte}</li>{/each}
		</ul>
	{/if}

	{#if notice}
		<p class="empty-hint">{notice}</p>
	{/if}

	{#if creating}
		<div class="create-form">
			<FixtureForm
				{devices}
				{existingCategories}
				{profiles}
				onSaveProfile={handleSaveProfile}
				onSave={handleCreate}
				onCancel={() => (creating = false)}
			/>
		</div>
	{/if}

	{#each categories as category (category)}
		{@const items = fixturesFor(category)}
		{@const wrong = items.filter((f) => toFix.has(f.id)).length}
		<details open={isOpen(category)}>
			<summary
				onclick={(e) => {
					e.preventDefault(); // `isOpen` décide seul, pas le navigateur
					toggled[toggleKey(category)] = !isOpen(category);
				}}
			>
				{category} <span class="count">{items.length}</span>
				{#if wrong > 0}<span class="wrong">· {wrong} à corriger</span>{/if}
			</summary>
			<div class="grid">
				{#each items as fixture (fixture.id)}
					<div class="card" class:editing={editingId === fixture.id}>
						{#if editingId === fixture.id}
							<FixtureForm
								{fixture}
								{devices}
								{existingCategories}
								onSave={(data) => handleUpdate(fixture.id, data)}
								onCancel={() => (editingId = null)}
							/>
						{:else}
							<div class="card-header">
								<span class="name">{fixture.name}</span>
								{#if fixture.category}
									<span class="pill pill-accent">{fixture.category}</span>
								{/if}
							</div>
							<span class="kind"
								>{deviceName(fixture.device_id)} · canal {fixture.base_channel}</span
							>
							{#if toFix.has(fixture.id)}<span class="wrong">Adresse à corriger</span>{/if}
							<div class="roles">
								{#each Object.entries(fixture.roles) as [role, offset] (role)}
									<span class="role">
										<span class="dot" style:background={roleColor(role)}></span>
										{role} (+{offset})
									</span>
								{/each}
								{#if Object.keys(fixture.roles).length === 0}
									<span class="role none">aucun rôle</span>
								{/if}
							</div>
							<div class="actions">
								<button
									type="button"
									class="btn btn-secondary"
									onclick={() => (editingId = fixture.id)}
								>
									Modifier
								</button>
								<button
									type="button"
									class="btn btn-danger"
									onclick={() => handleDelete(fixture.id)}
								>
									Supprimer
								</button>
							</div>
						{/if}
					</div>
				{/each}
			</div>
		</details>
	{/each}
	{#if profiles.length > 0}
		<details>
			<summary>Mes modèles de projecteurs <span class="count">{profiles.length}</span></summary>
			<ul class="profiles">
				{#each profiles as profile (profile.id)}
					<li>
						<span class="name">{profile.name}</span>
						<span class="kind">
							{profile.channel_count} canaux · {Object.entries(profile.roles)
								.map(([role, offset]) => `${role} +${offset}`)
								.join(', ')}
						</span>
						<button
							type="button"
							class="btn btn-danger"
							onclick={() => handleDeleteProfile(profile)}
						>
							Supprimer
						</button>
					</li>
				{/each}
			</ul>
		</details>
	{/if}
	{#if fixtures.length === 0}
		<p class="empty-hint">Aucun projecteur pour l'instant.</p>
	{:else if filteredFixtures.length === 0}
		<p class="empty-hint">Aucun résultat pour « {search} ».</p>
	{/if}
</div>

<style>
	details {
		margin-bottom: 8px;
	}
	.profiles {
		list-style: none;
		padding: 0;
		display: flex;
		flex-direction: column;
		gap: 6px;
	}
	.profiles li {
		display: flex;
		align-items: center;
		gap: 12px;
	}
	.profiles .kind {
		flex: 1;
	}
	summary {
		font-size: 12px;
		font-weight: 600;
		color: var(--text-secondary);
		padding: 6px 4px;
		cursor: pointer;
		user-select: none;
	}
	.count {
		font-weight: 400;
		color: var(--text-hint);
	}
	.wrong {
		font-size: 12px;
		font-weight: 600;
		color: var(--orange);
	}
	.banner ul,
	.shared {
		margin: 4px 0 0;
		padding-left: 18px;
		overflow-wrap: anywhere;
	}
	.shared {
		margin-bottom: 16px;
		font-size: 12px;
		color: var(--text-secondary);
	}
	.grid {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(230px, 1fr));
		gap: 10px;
		margin-top: 6px;
		margin-bottom: 8px;
	}
	.card {
		border-radius: 11px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-1);
		padding: 12px;
		display: flex;
		flex-direction: column;
		gap: 8px;
	}
	.card.editing {
		grid-column: 1 / -1;
	}
	.card-header {
		display: flex;
		align-items: baseline;
		justify-content: space-between;
		gap: 8px;
	}
	.name {
		font-size: 13px;
		font-weight: 600;
	}
	.kind {
		font-size: 11px;
		color: var(--text-hint);
	}
	.roles {
		display: flex;
		flex-wrap: wrap;
		gap: 6px;
	}
	.role {
		display: flex;
		align-items: center;
		gap: 4px;
		font-size: 10px;
		color: var(--text-secondary);
		background: var(--surface-2);
		border-radius: 5px;
		padding: 3px 6px;
	}
	.role.none {
		color: var(--text-hint);
	}
	.dot {
		width: 7px;
		height: 7px;
		border-radius: 50%;
		flex-shrink: 0;
		border: 1px solid var(--border-visible);
	}
	.actions {
		display: flex;
		gap: 8px;
		margin-top: auto;
	}
	.actions .btn {
		flex: 1;
		justify-content: center;
	}
	.create-form {
		border-radius: 11px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-1);
		padding: 14px;
		margin-bottom: 16px;
	}
</style>

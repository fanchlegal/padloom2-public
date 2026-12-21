<script lang="ts">
	import { goto } from '$app/navigation';
	import { api } from '$lib/api';
	import { projectStore } from '$lib/project-store.svelte';
	import type { ViewSummary } from '$lib/types';

	let templates = $state<ViewSummary[]>([]);
	let name = $state('');
	let error = $state<string | null>(null);
	let search = $state('');

	async function refresh(projectId: number) {
		try {
			templates = await api.listViews(projectId, true);
		} catch (e) {
			error = (e as Error).message;
		}
	}
	$effect(() => {
		if (projectStore.currentProjectId) refresh(projectStore.currentProjectId);
	});

	async function createTemplate() {
		if (!name.trim() || !projectStore.currentProjectId) return;
		try {
			const view = await api.createView({
				name: name.trim(),
				canvas_mode: 'grid',
				canvas_config: { cols: 8, rows: 6, cell_size: 100, gap: 12 },
				is_template: true
			});
			goto(`/views/${view.id}`);
		} catch (e) {
			error = (e as Error).message;
		}
	}

	const query = $derived(search.trim().toLowerCase());
	const filteredTemplates = $derived(
		query ? templates.filter((v) => v.name.toLowerCase().includes(query)) : templates
	);
</script>

<svelte:head>
	<title>padloom2 — Modèles</title>
</svelte:head>

<div class="page">
	<div class="page-header">
		<div>
			<div class="eyebrow">Construire</div>
			<h1>Modèles</h1>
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
				<input type="text" placeholder="Rechercher un modèle…" bind:value={search} />
			</div>
		</div>
	</div>

	<p class="hint">
		Un modèle est une vue réutilisable entre projets (mêmes pads/faders, même agencement) — pas
		rattachée à un projet en particulier. Depuis la page Vues, "créer depuis un modèle" en fait une
		copie dans le projet actif, en rebranchant les périphériques et les données des packs par nom.
	</p>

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

	<form class="create-row" onsubmit={(e) => (e.preventDefault(), createTemplate())}>
		<input type="text" placeholder="Nom du modèle" bind:value={name} />
		<button type="submit" class="btn btn-primary">
			<svg width="13" height="13" viewBox="0 0 13 13" fill="none"
				><path
					d="M6.5 1.5V11.5M1.5 6.5H11.5"
					stroke="currentColor"
					stroke-width="1.6"
					stroke-linecap="round"
				/></svg
			>
			Nouveau modèle
		</button>
	</form>

	<div class="grid">
		{#each filteredTemplates as template (template.id)}
			<a class="view-card" href="/views/{template.id}">
				<span class="name">{template.name}</span>
				<span class="meta">
					<span class="pill pill-accent"
						>{template.canvas_mode === 'grid' ? 'Grille' : 'Libre'}</span
					>
					<span class="widget-count"
						>{template.widget_count} widget{template.widget_count > 1 ? 's' : ''}</span
					>
				</span>
			</a>
		{/each}
	</div>
	{#if templates.length === 0}
		<p class="empty-hint">Aucun modèle pour l'instant — crées-en un ci-dessus.</p>
	{:else if filteredTemplates.length === 0}
		<p class="empty-hint">Aucun résultat pour « {search} ».</p>
	{/if}
</div>

<style>
	.hint {
		font-size: 12px;
		color: var(--text-hint);
		margin-bottom: 20px;
		max-width: 640px;
	}
	.create-row {
		display: flex;
		gap: 8px;
		max-width: 360px;
		margin-bottom: 16px;
	}
	.create-row input {
		flex: 1;
		padding: 9px 12px;
		border-radius: 8px;
		background: var(--surface-2);
		border: 1px solid var(--border-visible);
		color: var(--text-primary);
		font-size: 13px;
	}
	.grid {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(216px, 1fr));
		gap: 12px;
	}
	.view-card {
		display: flex;
		flex-direction: column;
		gap: 10px;
		padding: 16px;
		border-radius: 11px;
		border: 1px solid var(--border-subtle);
		color: var(--text-primary);
		text-decoration: none;
		background: var(--surface-1);
		transition:
			transform 0.12s ease,
			box-shadow 0.12s ease,
			border-color 0.12s ease;
	}
	.view-card:hover {
		border-color: var(--border-visible);
		box-shadow: var(--shadow-raised);
		transform: translateY(-1px);
	}
	.name {
		font-size: 14px;
		font-weight: 600;
	}
	.meta {
		display: flex;
		align-items: center;
		gap: 8px;
	}
	.widget-count {
		font-size: 11.5px;
		color: var(--text-hint);
	}
</style>

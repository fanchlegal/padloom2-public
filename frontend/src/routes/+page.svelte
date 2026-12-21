<script lang="ts">
	import { goto } from '$app/navigation';
	import { api } from '$lib/api';
	import { projectStore } from '$lib/project-store.svelte';
	import type { ViewSummary } from '$lib/types';

	let views = $state<ViewSummary[]>([]);
	let templates = $state<ViewSummary[]>([]);
	let name = $state('');
	let error = $state<string | null>(null);
	let search = $state('');
	let warnings = $state<string[]>([]);

	// Une seule façon de créer une vue, dépliée à la demande (ERGO-01 point 4) : la page
	// affichait deux formulaires empilés en permanence — « nom + Nouvelle vue » et « modèle +
	// nom + Créer depuis un modèle » — alors que c'est le même geste, avec un point de départ
	// différent. Le modèle est devenu un champ optionnel de l'unique formulaire.
	let creating = $state(false);
	let selectedTemplateId = $state<number | ''>('');
	let busy = $state(false);
	let createdViewId = $state<number | null>(null);

	async function refresh(projectId: number) {
		try {
			views = await api.listViews(projectId);
			templates = await api.listViews(projectId, true);
		} catch (e) {
			error = (e as Error).message;
		}
	}

	async function deleteView(event: MouseEvent, view: ViewSummary) {
		event.preventDefault(); // la carte entière est un lien vers la vue, pas de navigation ici
		event.stopPropagation();
		if (!projectStore.currentProjectId) return;
		if (
			!confirm(
				`Supprimer la vue « ${view.name} » ? Ses ${view.widget_count} widgets seront supprimés aussi.`
			)
		) {
			return;
		}
		try {
			await api.deleteView(view.id);
			await refresh(projectStore.currentProjectId);
		} catch (e) {
			error = (e as Error).message;
		}
	}

	$effect(() => {
		if (projectStore.currentProjectId) refresh(projectStore.currentProjectId);
	});

	function startCreate() {
		creating = true;
		name = '';
		selectedTemplateId = '';
		warnings = [];
	}

	async function submitCreate() {
		if (!name.trim() || !projectStore.currentProjectId || busy) return;
		busy = true;
		try {
			await (selectedTemplateId ? createFromTemplate() : createView());
		} finally {
			busy = false;
		}
	}

	async function createView() {
		if (!name.trim() || !projectStore.currentProjectId) return;
		try {
			const view = await api.createView({
				name: name.trim(),
				canvas_mode: 'grid',
				canvas_config: { cols: 8, rows: 6, cell_size: 100, gap: 12 },
				project_id: projectStore.currentProjectId
			});
			goto(`/views/${view.id}`);
		} catch (e) {
			error = (e as Error).message;
		}
	}

	async function createFromTemplate() {
		if (!selectedTemplateId || !name.trim() || !projectStore.currentProjectId) return;
		warnings = [];
		createdViewId = null;
		try {
			const { view, warnings: w } = await api.duplicateView(selectedTemplateId, {
				name: name.trim(),
				project_id: projectStore.currentProjectId
			});
			if (w.length > 0) {
				// Des références n'ont pas pu être rattachées automatiquement — l'utilisateur doit
				// les voir avant de foncer dans l'éditeur, pas de goto immédiat dans ce cas.
				warnings = w;
				createdViewId = view.id;
			} else {
				goto(`/views/${view.id}`);
			}
			creating = false;
		} catch (e) {
			error = (e as Error).message;
		}
	}

	const query = $derived(search.trim().toLowerCase());
	const filteredViews = $derived(
		query ? views.filter((v) => v.name.toLowerCase().includes(query)) : views
	);
</script>

<svelte:head>
	<title>padloom2 — Vues</title>
</svelte:head>

<div class="page">
	<div class="page-header">
		<div>
			<div class="eyebrow">Construire</div>
			<h1>Vues</h1>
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
				<input type="text" placeholder="Rechercher une vue…" bind:value={search} />
			</div>
			<button type="button" class="btn btn-primary" onclick={startCreate}>
				<svg width="13" height="13" viewBox="0 0 13 13" fill="none"
					><path
						d="M6.5 1.5V11.5M1.5 6.5H11.5"
						stroke="currentColor"
						stroke-width="1.6"
						stroke-linecap="round"
					/></svg
				>
				Nouvelle vue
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
		<form class="create-form" onsubmit={(e) => (e.preventDefault(), submitCreate())}>
			<label class="field">
				<span>Nom de la vue</span>
				<!-- svelte-ignore a11y_autofocus -->
				<input type="text" bind:value={name} autofocus required />
			</label>
			{#if templates.length > 0}
				<label class="field">
					<span>Partir d'un modèle</span>
					<select bind:value={selectedTemplateId}>
						<option value="">— Vue vide —</option>
						{#each templates as template (template.id)}
							<option value={template.id}>{template.name}</option>
						{/each}
					</select>
				</label>
			{/if}
			<div class="form-actions">
				<button type="submit" class="btn btn-primary" disabled={busy || !name.trim()}>
					{busy ? 'Création…' : 'Créer'}
				</button>
				<button type="button" class="btn btn-secondary" onclick={() => (creating = false)}>
					Annuler
				</button>
			</div>
		</form>
	{/if}

	{#if warnings.length > 0}
		<div class="banner warn">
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
			<div>
				<p>
					Vue créée, mais certaines références n'ont pas pu être rattachées automatiquement à ce
					projet — à reconfigurer dans "Configurer ses blocs" :
				</p>
				<ul>
					{#each warnings as warning}
						<li>{warning}</li>
					{/each}
				</ul>
				{#if createdViewId}
					<a href="/views/{createdViewId}">Ouvrir la vue créée →</a>
				{/if}
			</div>
		</div>
	{/if}

	<div class="grid">
		{#each filteredViews as view (view.id)}
			<a class="view-card" href="/views/{view.id}">
				<span class="canvas-icon">
					{#if view.canvas_mode === 'grid'}
						<svg width="15" height="15" viewBox="0 0 15 15" fill="none"
							><rect x="1" y="1" width="6" height="6" rx="1" fill="currentColor" /><rect
								x="8"
								y="1"
								width="6"
								height="6"
								rx="1"
								fill="currentColor"
								opacity="0.5"
							/><rect
								x="1"
								y="8"
								width="6"
								height="6"
								rx="1"
								fill="currentColor"
								opacity="0.5"
							/><rect x="8" y="8" width="6" height="6" rx="1" fill="currentColor" /></svg
						>
					{:else}
						<svg width="15" height="15" viewBox="0 0 15 15" fill="none"
							><circle cx="4" cy="4" r="2" fill="currentColor" /><circle
								cx="11"
								cy="5.5"
								r="2"
								fill="currentColor"
								opacity="0.6"
							/><circle cx="6.5" cy="11" r="2" fill="currentColor" opacity="0.6" /><circle
								cx="12"
								cy="11.5"
								r="1.4"
								fill="currentColor"
							/></svg
						>
					{/if}
				</span>
				<span class="name">{view.name}</span>
				<span class="meta">
					<span class="pill pill-accent">{view.canvas_mode === 'grid' ? 'Grille' : 'Libre'}</span>
					<span class="widget-count"
						>{view.widget_count} widget{view.widget_count > 1 ? 's' : ''}</span
					>
				</span>
				<button
					type="button"
					class="delete-view-btn"
					onclick={(e) => deleteView(e, view)}
					aria-label="Supprimer la vue"
					title="Supprimer la vue"
				>
					×
				</button>
			</a>
		{/each}
	</div>
	{#if views.length === 0}
		<p class="empty-hint">Aucune vue pour l'instant — crées-en une ci-dessus.</p>
	{:else if filteredViews.length === 0}
		<p class="empty-hint">Aucun résultat pour « {search} ».</p>
	{/if}
</div>

<style>
	/* Même encadré que le formulaire de création de la page Périphériques. */
	.create-form {
		max-width: 420px;
		border-radius: 11px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-1);
		padding: 14px;
		margin-bottom: 16px;
		display: flex;
		flex-direction: column;
		gap: 12px;
	}
	.field {
		display: flex;
		flex-direction: column;
		gap: 5px;
	}
	.field span {
		font-size: 11px;
		color: var(--text-hint);
	}
	.field input,
	.field select {
		padding: 9px 12px;
		border-radius: 8px;
		background: var(--surface-2);
		border: 1px solid var(--border-visible);
		color: var(--text-primary);
		font-size: 13px;
	}
	.form-actions {
		display: flex;
		gap: 8px;
	}
	.banner.warn ul {
		margin: 6px 0;
		padding-left: 18px;
	}
	.grid {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(216px, 1fr));
		gap: 12px;
		margin-top: 24px;
	}
	.view-card {
		position: relative;
		display: flex;
		flex-direction: column;
		gap: 14px;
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
	.delete-view-btn {
		position: absolute;
		top: 10px;
		right: 10px;
		width: 22px;
		height: 22px;
		line-height: 1;
		padding: 0;
		border-radius: 6px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-2);
		color: var(--text-hint);
		font-size: 14px;
		cursor: pointer;
		opacity: 0;
		transition: opacity 0.12s ease;
	}
	.view-card:hover .delete-view-btn {
		opacity: 1;
	}
	.delete-view-btn:hover {
		color: var(--red);
		border-color: var(--red);
	}
	.view-card:hover {
		border-color: var(--border-visible);
		box-shadow: var(--shadow-raised);
		transform: translateY(-1px);
	}
	.canvas-icon {
		width: 30px;
		height: 30px;
		border-radius: 7px;
		display: flex;
		align-items: center;
		justify-content: center;
		background: var(--surface-3);
		color: var(--accent-hover);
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

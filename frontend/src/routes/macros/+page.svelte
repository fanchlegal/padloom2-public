<script lang="ts">
	import { goto } from '$app/navigation';
	import { api } from '$lib/api';
	import { invalidateEntities } from '$lib/entities.svelte';
	import { projectStore } from '$lib/project-store.svelte';
	import type { EntityRow } from '$lib/types';

	// La liste des macros, sur le modèle des autres pages de liste (en-tête, recherche, lignes
	// avec résumé et actions). L'édition a sa propre page : /macros/<id>.

	const KIND = 'macro';
	const MODELE = `# Les verbes de construction sont documentés dans Aide → Référence pl (/aide?doc=pl).
vue = pl.create_view("Ma vue", cols=8, rows=8, replace=True)
for col in range(8):
    pad = pl.create_widget(vue, "pad", {"label": f"GO {col + 1}"}, col=col, row=0)
    pl.set_flow(pad, [("panic", {})])
print(f"{len(vue.widgets())} pads posés")
`;

	let rows = $state<EntityRow[]>([]);
	let error = $state<string | null>(null);
	const search = $state({ value: '' });

	$effect(() => {
		const projectId = projectStore.currentProjectId;
		if (projectId) refresh(projectId);
	});

	async function refresh(projectId: number) {
		try {
			rows = await api.listEntities(KIND, projectId);
			error = null;
		} catch (e) {
			error = (e as Error).message;
			rows = [];
		}
	}

	const filteredRows = $derived.by(() => {
		const query = search.value.trim().toLowerCase();
		return query ? rows.filter((r) => r.name.toLowerCase().includes(query)) : rows;
	});

	/** Créée puis ouverte tout de suite : son nom se change dans l'éditeur, comme une séquence. */
	async function create() {
		try {
			const macro = await api.createEntity(KIND, {
				name: 'Nouvelle macro',
				project_id: projectStore.currentProjectId,
				data: { code: MODELE }
			});
			invalidateEntities(KIND);
			await goto(`/macros/${macro.id}`);
		} catch (e) {
			error = (e as Error).message;
		}
	}

	async function remove(row: EntityRow) {
		if (!confirm(`Supprimer la macro « ${row.name} » ?`)) return;
		try {
			await api.deleteEntity(KIND, row.id as number);
			invalidateEntities(KIND);
			if (projectStore.currentProjectId) await refresh(projectStore.currentProjectId);
		} catch (e) {
			error = (e as Error).message;
		}
	}
</script>

<svelte:head><title>Macros — padloom2</title></svelte:head>

<div class="page">
	<div class="page-header">
		<div>
			<div class="eyebrow">Construire</div>
			<h1>Macros</h1>
		</div>
		<div class="header-actions">
			{#if rows.length > 0}
				<div class="search-field">
					<svg width="14" height="14" viewBox="0 0 14 14" fill="none"
						><circle cx="6" cy="6" r="4.4" stroke="currentColor" stroke-width="1.3" /><path
							d="M12 12L9.5 9.5"
							stroke="currentColor"
							stroke-width="1.3"
							stroke-linecap="round"
						/></svg
					>
					<input type="text" placeholder="Rechercher…" bind:value={search.value} />
				</div>
			{/if}
			<button type="button" class="btn btn-primary" onclick={create}>+ Ajouter</button>
		</div>
	</div>

	<p class="hint">
		Un script gardé sous un nom, qui pose des vues, des widgets et leurs flows à votre place. Les
		verbes disponibles sont ceux de <code>pl</code> — <code>pl.create_view</code>,
		<code>pl.create_widget</code>, <code>pl.set_flow</code>, <code>pl.bind</code>,
		<code>pl.create_entity</code> — et l'autocomplétion de l'éditeur les connaît.
	</p>

	{#if error}
		<div class="banner error">{error}</div>
	{/if}

	<ul class="rows">
		{#each filteredRows as row (row.id)}
			<li>
				<a class="row-main" href="/macros/{row.id}">{row.name}</a>
				<div class="row-actions">
					<a class="btn btn-secondary" href="/macros/{row.id}">Ouvrir</a>
					<button type="button" class="btn btn-danger" onclick={() => remove(row)}>
						Supprimer
					</button>
				</div>
			</li>
		{:else}
			<li class="empty">Aucune macro pour l'instant.</li>
		{/each}
	</ul>
</div>

<style>
	.page {
		padding: 24px;
		max-width: 820px;
	}
	.hint {
		font-size: 11px;
		color: var(--text-hint);
		line-height: 1.5;
	}
	.rows {
		list-style: none;
		margin: 16px 0 0;
		padding: 0;
		display: flex;
		flex-direction: column;
		gap: 6px;
	}
	.rows li {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 12px;
		padding: 10px 12px;
		border: 1px solid var(--border-subtle);
		border-radius: 8px;
		background: var(--surface-1);
	}
	.rows li.empty {
		justify-content: center;
		color: var(--text-hint);
		font-size: 12px;
	}
	.row-main {
		font-weight: 600;
		font-size: 13px;
		color: var(--text-primary);
		text-decoration: none;
		min-width: 0;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.row-main:hover {
		text-decoration: underline;
	}
	.row-actions {
		display: flex;
		gap: 6px;
		flex-shrink: 0;
	}
</style>

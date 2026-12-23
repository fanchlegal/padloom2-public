<script lang="ts">
	import { page } from '$app/state';
	import { api } from '$lib/api';
	import { projectStore } from '$lib/project-store.svelte';
	import { invalidateEntities } from '$lib/entities.svelte';
	import FieldRenderer from '$lib/fields/FieldRenderer.svelte';
	import type { Entity, EntityKind, EntityRow } from '$lib/types';

	// Page d'édition générique d'un type d'entité (R3). Elle ne connaît aucun domaine : les
	// champs viennent de ce que le pack a déclaré (`GET /api/entities`), et sont rendus par le
	// même `FieldRenderer` que les blocs (R1) et l'inspecteur de widget (R2).
	//
	// C'est la promesse de R3 : un pack déclare un `kind` et obtient sa page sans qu'on écrive
	// une ligne ici.

	const kind = $derived(page.params.kind ?? '');

	let kinds = $state<EntityKind[]>([]);
	let rows = $state<EntityRow[]>([]);
	let error = $state<string | null>(null);
	let editing = $state<{ id: number | null; name: string; data: Record<string, unknown> } | null>(
		null
	);

	const meta = $derived(kinds.find((k) => k.kind === kind) ?? null);
	// Rattaché au projet courant ou bibliothèque globale : c'est le pack qui le déclare
	// (`scoped`), le noyau ne connaît aucun `kind` (R4b).
	const scoped = $derived(meta?.scoped ?? true);

	$effect(() => {
		api
			.listEntityKinds()
			.then((k) => (kinds = k))
			.catch(() => (kinds = []));
	});

	$effect(() => {
		const current = kind;
		const projectId = scoped ? projectStore.currentProjectId : null;
		if (scoped && !projectId) return;
		refresh(current, projectId);
	});

	async function refresh(current: string, projectId: number | null) {
		try {
			rows = await api.listEntities(current, projectId);
			error = null;
		} catch (e) {
			error = (e as Error).message;
			rows = [];
		}
	}

	function startCreate() {
		const data: Record<string, unknown> = {};
		for (const field of meta?.fields ?? []) {
			if (field.default !== undefined) data[field.key] = field.default;
		}
		editing = { id: null, name: '', data };
	}

	async function startEdit(row: EntityRow) {
		try {
			// Relu à l'unité : le listeur aplatit `data`, mais l'édition a besoin du blob exact.
			const entity: Entity = await api.getEntity(kind, row.id as number);
			editing = { id: entity.id, name: entity.name, data: { ...entity.data } };
		} catch (e) {
			error = (e as Error).message;
		}
	}

	async function save() {
		if (!editing) return;
		try {
			if (editing.id === null) {
				await api.createEntity(kind, {
					name: editing.name,
					project_id: scoped ? projectStore.currentProjectId : null,
					data: editing.data
				});
			} else {
				await api.updateEntity(kind, editing.id, { name: editing.name, data: editing.data });
			}
			editing = null;
			invalidateEntities(kind); // les menus déroulants des blocs voient la nouveauté
			await refresh(kind, scoped ? projectStore.currentProjectId : null);
		} catch (e) {
			error = (e as Error).message;
		}
	}

	async function remove(row: EntityRow) {
		if (!confirm(`Supprimer « ${row.name} » ?`)) return;
		try {
			await api.deleteEntity(kind, row.id as number);
			invalidateEntities(kind);
			await refresh(kind, scoped ? projectStore.currentProjectId : null);
		} catch (e) {
			error = (e as Error).message;
		}
	}

	/** Aperçu d'une ligne : les champs déclarés, dans l'ordre, sans savoir ce qu'ils sont.
	 *
	 *  Un champ `json` est résumé par sa taille, jamais recraché tel quel : une mémoire
	 *  affichait `[{"device_id":4,"channel":4,"value":99},{…` tronqué au milieu d'un nombre,
	 *  ce qui ne renseigne sur rien et remplit la ligne (ERGO-01 point 4). */
	function preview(
		field: { key: string; label: string; type: string },
		value: unknown
	): string | null {
		if (value === null || value === undefined || value === '') return null;
		if (field.type === 'json' || typeof value === 'object') {
			const count = Array.isArray(value) ? value.length : Object.keys(value as object).length;
			return count === 0 ? null : `${field.label} : ${count}`;
		}
		if (field.type === 'python')
			return `${field.label} : ${String(value).split('\n').length} lignes`;
		return `${field.label} : ${String(value)}`;
	}

	function summary(row: EntityRow): string {
		return (meta?.fields ?? [])
			.map((field) => preview(field, row[field.key]))
			.filter(Boolean)
			.join(' · ');
	}

	const search = $state({ value: '' });
	const filteredRows = $derived.by(() => {
		const query = search.value.trim().toLowerCase();
		if (!query) return rows;
		return rows.filter(
			(row) => row.name.toLowerCase().includes(query) || summary(row).toLowerCase().includes(query)
		);
	});
</script>

<svelte:head><title>{meta?.label ?? kind} — padloom2</title></svelte:head>

<div class="page">
	<!-- Même en-tête que les autres pages de liste (surtitre, titre, recherche, bouton d'ajout) :
	     cette page est générique, pas une page au rabais (ERGO-01 point 4). -->
	<div class="page-header">
		<div>
			<div class="eyebrow">Déclarer</div>
			<h1>{meta?.label ?? kind}</h1>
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
			{#if meta?.editable}
				<button type="button" class="btn btn-primary" onclick={startCreate} disabled={!meta}>
					+ Ajouter
				</button>
			{/if}
		</div>
	</div>

	{#if error}<p class="error">{error}</p>{/if}

	{#if meta && !meta.editable}
		<p class="hint">
			Ce type d'objet se liste mais ne s'édite pas ici — il est produit par l'outil, pas saisi à la
			main.
		</p>
	{/if}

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
			{#each meta?.fields ?? [] as field (field.key)}
				<!-- Un `<label>` transmet le clic à son premier bouton : le code et les tableaux en ont (BUG-111). -->
				<svelte:element
					this={field.type === 'python' || field.columns ? 'div' : 'label'}
					class="field"
				>
					<span>{field.label}</span>
					<FieldRenderer
						{field}
						value={editing.data[field.key]}
						onChange={(value) => (editing!.data = { ...editing!.data, [field.key]: value })}
					/>
					{#if field.hint && !field.columns}<span class="hint">{field.hint}</span>{/if}
				</svelte:element>
			{/each}
			<div class="actions">
				<button type="submit" class="btn btn-primary">Enregistrer</button>
				<button type="button" class="btn btn-secondary" onclick={() => (editing = null)}>
					Annuler
				</button>
			</div>
		</form>
	{/if}

	<ul class="rows">
		{#each filteredRows as row (row.id)}
			<li>
				<div class="row-main">
					<strong>{row.name}</strong>
					<span class="summary">{summary(row)}</span>
				</div>
				{#if meta?.editable}
					<div class="row-actions">
						<button type="button" class="btn btn-secondary" onclick={() => startEdit(row)}>
							Modifier
						</button>
						<button type="button" class="btn btn-danger" onclick={() => remove(row)}>
							Supprimer
						</button>
					</div>
				{/if}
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
	.field input[type='text'] {
		font-size: 13px;
		padding: 6px 8px;
		border-radius: 6px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-2);
		color: var(--text-primary);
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

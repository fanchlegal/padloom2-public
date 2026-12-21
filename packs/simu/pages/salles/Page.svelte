<script lang="ts">
	import type { PageProps } from '$lib/pages/registry';
	import { api } from '$lib/api';
	import { projectStore } from '$lib/project-store.svelte';
	import { simuApi } from '../../api';
	import type { PatchFixture } from '../../ui/patch';
	import { roomOf, type Room } from '../../ui/rooms';

	let {}: PageProps = $props();

	// Déclarer → Salles : la bibliothèque des salles du simulateur, commune à tous les projets.
	// Une fiche part du spectacle du projet en cours (son plateau et son accroche) ; « Modifier »
	// change le nom et le plateau, et peut reprendre l'accroche du spectacle en cours. On la pose
	// dans un spectacle depuis le menu Salle du simulateur.

	const KIND = 'simu_salle';
	type Row = Room & { id: number; name: string };

	let rows = $state<Row[]>([]);
	let error = $state<string | null>(null);
	let search = $state('');
	let dialog = $state<HTMLDialogElement>();
	let editing = $state<{ id: number | null; room: Room } | null>(null);

	async function refresh() {
		try {
			rows = await api.listEntities<Row>(KIND, null);
			error = null;
		} catch (e) {
			error = (e as Error).message;
		}
	}
	refresh();

	/** La fiche d'après le spectacle du projet en cours, ou une salle vide sans projet. */
	async function fromShow(nom: string): Promise<Room> {
		const pid = projectStore.currentProjectId;
		if (!pid)
			return { nom, W: 8, D: 6, H: 4.5, sol: 'bois', fond: 'velours', fx: [], gu: [], roles: {} };
		const [P, fixtures] = await Promise.all([
			simuApi.readShow(pid),
			api.listEntities<PatchFixture>('fixture', pid)
		]);
		return roomOf(P, nom, fixtures);
	}

	async function add() {
		try {
			editing = { id: null, room: await fromShow('') };
			dialog?.showModal();
		} catch (e) {
			error = (e as Error).message;
		}
	}

	async function edit(r: Row) {
		const { id, name: _, ...room } = $state.snapshot(r);
		editing = { id, room: room as Room };
		dialog?.showModal();
	}

	async function takeRig() {
		if (!editing) return;
		try {
			const { fx, gu, roles } = await fromShow(editing.room.nom);
			editing.room = { ...editing.room, fx, gu, roles };
		} catch (e) {
			error = (e as Error).message;
		}
	}

	async function save() {
		if (!editing) return;
		const data = $state.snapshot(editing.room);
		try {
			if (editing.id === null)
				await api.createEntity(KIND, { name: data.nom, project_id: null, data });
			else await api.updateEntity(KIND, editing.id, { name: data.nom, data });
			dialog?.close();
			await refresh();
		} catch (e) {
			error = (e as Error).message;
		}
	}

	async function remove(r: Row) {
		if (!confirm(`Supprimer « ${r.nom} » ?`)) return;
		try {
			await api.deleteEntity(KIND, r.id);
			await refresh();
		} catch (e) {
			error = (e as Error).message;
		}
	}

	const m = (x: number) => x.toLocaleString('fr-FR');
	const n = (k: number, one: string) => `${k} ${one}${k > 1 ? 's' : ''}`;
	function summary(r: Room): string {
		const gu = r.gu?.length ?? 0;
		return [
			`Plateau ${m(r.W)} × ${m(r.D)} × ${m(r.H)} m`,
			n(r.fx.length, 'projecteur'),
			...(gu ? [n(gu, 'guirlande')] : [])
		].join(' · ');
	}

	const shown = $derived(
		rows.filter((r) => r.nom.toLowerCase().includes(search.trim().toLowerCase()))
	);
</script>

<svelte:head><title>Salles — padloom2</title></svelte:head>

<div class="page">
	<div class="page-header">
		<div>
			<div class="eyebrow">Déclarer</div>
			<h1>Salles</h1>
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
					<input type="text" placeholder="Rechercher…" bind:value={search} />
				</div>
			{/if}
			<button type="button" class="btn btn-primary" onclick={add}>+ Ajouter</button>
		</div>
	</div>

	{#if error}<p class="error" role="alert">{error}</p>{/if}

	<ul class="rows">
		{#each shown as r (r.id)}
			<li>
				<div class="row-main">
					<strong>{r.nom}</strong>
					<span class="summary">{summary(r)}</span>
				</div>
				<div class="row-actions">
					<button type="button" class="btn btn-secondary" onclick={() => edit(r)}>Modifier</button>
					<button type="button" class="btn btn-danger" onclick={() => remove(r)}>Supprimer</button>
				</div>
			</li>
		{:else}
			<li class="empty">Aucune salle.</li>
		{/each}
	</ul>
</div>

<dialog
	bind:this={dialog}
	class="room"
	onclick={(e) => {
		if (e.target === dialog) dialog?.close();
	}}
>
	{#if editing}
		<form
			onsubmit={(e) => {
				e.preventDefault();
				save();
			}}
		>
			<div class="head">
				<h3>{editing.id === null ? 'Nouvelle salle' : editing.room.nom}</h3>
				<button type="button" class="icon-btn" aria-label="Fermer" onclick={() => dialog?.close()}
					>×</button
				>
			</div>
			<label class="field"
				><span>Nom</span><input type="text" bind:value={editing.room.nom} required /></label
			>
			<div class="three">
				<label class="field"
					><span>Ouverture (m)</span><input
						type="number"
						min="1"
						step="0.1"
						bind:value={editing.room.W}
						required
					/></label
				>
				<label class="field"
					><span>Profondeur (m)</span><input
						type="number"
						min="1"
						step="0.1"
						bind:value={editing.room.D}
						required
					/></label
				>
				<label class="field"
					><span>Hauteur (m)</span><input
						type="number"
						min="1"
						step="0.1"
						bind:value={editing.room.H}
						required
					/></label
				>
			</div>
			<div class="three">
				<label class="field"
					><span>Sol</span>
					<select bind:value={editing.room.sol}>
						<option value="bois">Parquet</option>
						<option value="noir">Tapis noir</option>
						<option value="gris">Sol gris</option>
					</select></label
				>
				<label class="field"
					><span>Fond</span>
					<select bind:value={editing.room.fond}>
						<option value="velours">Velours noir</option>
						<option value="toile">Toile grise</option>
						<option value="cyclo">Cyclo blanc</option>
					</select></label
				>
			</div>
			<div class="rig">
				<span>{summary(editing.room)}</span>
				{#if editing.id !== null && projectStore.currentProjectId}
					<button type="button" class="btn btn-secondary" onclick={takeRig}
						>Reprendre l’accroche du spectacle</button
					>
				{/if}
			</div>
			<div class="actions">
				<button type="submit" class="btn btn-primary">Enregistrer</button>
				<button type="button" class="btn btn-secondary" onclick={() => dialog?.close()}
					>Annuler</button
				>
			</div>
		</form>
	{/if}
</dialog>

<style>
	.page {
		padding: 24px;
		max-width: 820px;
	}
	.error {
		color: var(--red);
		font-size: 13px;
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
	}
	.row-actions {
		display: flex;
		gap: 6px;
		flex-shrink: 0;
	}
	.room {
		width: min(520px, 92vw);
		padding: 20px;
		border: 1px solid var(--border-subtle);
		border-radius: 12px;
		background: var(--surface-1);
		color: var(--text-primary);
	}
	.room::backdrop {
		background: rgba(0, 0, 0, 0.6);
	}
	.room form {
		display: flex;
		flex-direction: column;
		gap: 12px;
	}
	.head {
		display: flex;
		align-items: center;
		justify-content: space-between;
	}
	h3 {
		margin: 0;
		font-size: 15px;
	}
	.icon-btn {
		background: none;
		border: none;
		color: var(--text-secondary);
		font-size: 18px;
		cursor: pointer;
	}
	.three {
		display: grid;
		grid-template-columns: repeat(3, minmax(0, 1fr));
		gap: 10px;
	}
	.field {
		display: flex;
		flex-direction: column;
		gap: 4px;
		font-size: 12px;
		color: var(--text-secondary);
	}
	.field input,
	.field select {
		width: 100%;
		box-sizing: border-box;
		font: inherit;
		font-size: 13px;
		padding: 6px 8px;
		border-radius: 6px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-2);
		color: var(--text-primary);
	}
	.rig {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 10px;
		font-size: 12px;
		color: var(--text-hint);
	}
	.actions {
		display: flex;
		gap: 8px;
	}
</style>

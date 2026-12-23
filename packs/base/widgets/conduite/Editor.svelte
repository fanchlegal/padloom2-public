<script lang="ts">
	import { api } from '$lib/api';
	import { projectStore } from '$lib/project-store.svelte';
	import type { View, Widget } from '$lib/types';
	import { widgetOf, type EditorProps } from '$lib/widgets/registry';
	import Sheet from './Sheet.svelte';
	import type { Passage } from './state';

	// En fenêtre plutôt que dans l'inspecteur : quatre champs par ligne ne tiennent pas dans 220 px.
	let { widget, onStyle }: EditorProps = $props();

	let dialogEl = $state<HTMLDialogElement>();
	// Relue à chaque ouverture, oubliée à la fermeture : la feuille à imprimer n'existe qu'entre-temps.
	let view = $state<View | null>(null);
	let pads = $state<Widget[]>([]);
	let error = $state<string | null>(null);

	const passages = $derived((widget.style.passages as Passage[] | undefined) ?? []);
	const missing = $derived(
		pads.filter((w) => /pad$/.test(w.kind) && !passages.some((p) => p.pad === w.local_no))
	);

	// `snapshot` : l'éditeur de vue clone ce style, et les lignes non touchées sont des proxies
	// Svelte que `structuredClone` refuse (BUG-091).
	const save = (next: Passage[]) =>
		onStyle($state.snapshot({ ...widget.style, passages: next }) as Record<string, unknown>);
	const newId = () => `p-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
	const nameOf = (w: Widget) => `${w.style.label || 'Sans libellé'} (#${w.local_no})`;

	/** Ordre de lecture de la vue : de haut en bas, puis de gauche à droite (grille ou vue libre). */
	function position(w: Widget): [number, number] {
		const l = w.layout as Record<string, number>;
		return [l.row ?? l.y ?? 0, l.col ?? l.x ?? 0];
	}

	async function open() {
		error = null;
		dialogEl?.showModal();
		try {
			const loaded = await api.getView(widget.view_id);
			if (!dialogEl?.open) return;
			view = loaded;
			pads = view.widgets
				.filter((w) => widgetOf(w.kind)?.meta.interaction === 'trigger' && w.kind !== 'label')
				.sort((a, b) => position(a)[0] - position(b)[0] || position(a)[1] - position(b)[1]);
		} catch (e) {
			error = (e as Error).message;
		}
	}

	const set = (index: number, change: Partial<Passage>) =>
		save(passages.map((p, i) => (i === index ? { ...p, ...change } : p)));

	function move(index: number, dir: -1 | 1) {
		const next = [...passages];
		[next[index], next[index + dir]] = [next[index + dir], next[index]];
		save(next);
	}

	const takePads = () =>
		save([
			...passages,
			...missing.map((w) => ({ id: newId(), pad: w.local_no, text: '', note: '' }))
		]);

	const place = $derived(
		[view && `Vue ${view.name}`, projectStore.projects.find((p) => p.id === view?.project_id)?.name]
			.filter(Boolean)
			.join(' · ')
	);

	const padName = (no: number | null) => {
		const pad = pads.find((w) => w.local_no === no);
		return pad ? pad.style.label || `Pad ${no}` : 'Titre';
	};
</script>

<!-- Une conduite qui en suit une autre n'a pas de passages à elle : ils se modifient là-bas. -->
{#if !widget.style.source_widget_id}
	<button type="button" class="btn btn-secondary" onclick={open}>
		Modifier les passages{passages.length ? ` (${passages.length})` : ''}
	</button>
{/if}

<dialog
	bind:this={dialogEl}
	onclose={() => (view = null)}
	onclick={(e) => {
		if (e.target === dialogEl) dialogEl?.close();
	}}
>
	<div class="header">
		<strong>Passages — {widget.style.label || 'Conduite'}</strong>
		<button type="button" class="icon-btn" aria-label="Fermer" onclick={() => dialogEl?.close()}
			>×</button
		>
	</div>
	{#if error}<p class="error">{error}</p>{/if}

	{#each passages as p, i (p.id)}
		<div class="row">
			<span class="no">{i + 1}</span>
			<select
				aria-label="Pad"
				value={p.pad === null ? '' : String(p.pad)}
				onchange={(e) =>
					set(i, { pad: e.currentTarget.value === '' ? null : Number(e.currentTarget.value) })}
			>
				<option value="">Sans pad</option>
				{#each pads as w (w.id)}
					<option value={String(w.local_no)}>{nameOf(w)}</option>
				{/each}
				{#if p.pad !== null && !pads.some((w) => w.local_no === p.pad)}
					<option value={String(p.pad)}>Pad #{p.pad} introuvable</option>
				{/if}
			</select>
			<input
				type="text"
				aria-label="Titre"
				placeholder={padName(p.pad)}
				value={p.text}
				oninput={(e) => set(i, { text: e.currentTarget.value })}
			/>
			<input
				type="text"
				class="note"
				aria-label="Quand lancer la suite"
				placeholder="Quand lancer la suite"
				value={p.note}
				oninput={(e) => set(i, { note: e.currentTarget.value })}
			/>
			<button
				type="button"
				class="icon-btn"
				aria-label="Monter"
				disabled={i === 0}
				onclick={() => move(i, -1)}>↑</button
			>
			<button
				type="button"
				class="icon-btn"
				aria-label="Descendre"
				disabled={i === passages.length - 1}
				onclick={() => move(i, 1)}>↓</button
			>
			<button
				type="button"
				class="icon-btn danger"
				aria-label="Retirer"
				onclick={() => save(passages.filter((_, j) => j !== i))}>×</button
			>
		</div>
	{/each}

	<div class="actions">
		<button
			type="button"
			class="btn btn-primary"
			disabled={missing.length === 0}
			onclick={takePads}
		>
			Reprendre les pads de la vue{missing.length ? ` (${missing.length})` : ''}
		</button>
		<button
			type="button"
			class="btn btn-secondary"
			onclick={() => save([...passages, { id: newId(), pad: null, text: '', note: '' }])}
			>+ Ajouter une ligne</button
		>
		<button
			type="button"
			class="btn btn-secondary print"
			disabled={!view || passages.length === 0}
			onclick={() => window.print()}>Imprimer</button
		>
	</div>
</dialog>

{#if view}
	<Sheet title={widget.style.label || 'Conduite'} {place} {passages} pads={view.widgets} />
{/if}

<style>
	dialog {
		width: min(860px, 94vw);
		max-height: 80vh;
		padding: 20px;
		border: 1px solid var(--border-subtle);
		border-radius: 12px;
		background: var(--surface-1);
		color: var(--text-primary);
	}
	dialog::backdrop {
		background: rgba(0, 0, 0, 0.6);
	}
	.header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		margin-bottom: 16px;
		font-size: 14px;
	}
	.error {
		color: var(--red);
		font-size: 12px;
	}
	.row {
		display: flex;
		gap: 6px;
		align-items: center;
		margin-bottom: 6px;
	}
	.no {
		width: 1.6em;
		text-align: right;
		font-size: 12px;
		color: var(--text-hint);
	}
	.row select,
	.row input {
		flex: 1;
		min-width: 0;
		font-size: 13px;
		padding: 6px 8px;
		border-radius: 6px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-2);
		color: var(--text-primary);
	}
	.row .note {
		flex: 2;
	}
	.actions {
		display: flex;
		gap: 8px;
		margin-top: 14px;
	}
	.actions .print {
		margin-left: auto;
	}
	.icon-btn {
		flex-shrink: 0;
		width: 24px;
		height: 24px;
		line-height: 1;
		padding: 0;
		border-radius: 5px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-2);
		color: var(--text-secondary);
		cursor: pointer;
	}
	.icon-btn:disabled {
		opacity: 0.35;
		cursor: default;
	}
	.icon-btn.danger:hover {
		color: var(--red);
		border-color: var(--red);
	}
</style>

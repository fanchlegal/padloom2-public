<script lang="ts">
	import { api } from '$lib/api';
	import type { Widget } from '$lib/types';
	import { widgetOf, type EditorProps } from '$lib/widgets/registry';
	import { learn, type KeyLine } from './keys';

	let { widget, onStyle }: EditorProps = $props();

	let dialogEl = $state<HTMLDialogElement>();
	let pads = $state<Widget[]>([]);
	let error = $state<string | null>(null);
	/** La ligne dont on attend la touche ; `'new'` pour en ajouter une. */
	let learning = $state<string | null>(null);

	const lines = $derived((widget.style.touches as KeyLine[] | undefined) ?? []);

	// `snapshot` : l'éditeur de vue clone ce style, et les lignes non touchées sont des proxies
	// Svelte que `structuredClone` refuse (BUG-091).
	const save = (next: KeyLine[]) =>
		onStyle($state.snapshot({ ...widget.style, touches: next }) as Record<string, unknown>);
	const nameOf = (w: Widget) => `${w.style.label || 'Sans libellé'} (#${w.local_no})`;

	async function open() {
		error = null;
		dialogEl?.showModal();
		try {
			const view = await api.getView(widget.view_id);
			pads = view.widgets.filter(
				(w) => widgetOf(w.kind)?.meta.interaction === 'trigger' && w.kind !== 'label'
			);
		} catch (e) {
			error = (e as Error).message;
		}
	}

	function wait(target: string) {
		error = null;
		learning = learning === target ? null : target;
	}

	function onKey(e: KeyboardEvent) {
		if (learning === null) return;
		e.preventDefault();
		e.stopPropagation();
		if (e.type === 'keyup') return;
		if (e.key === 'Escape') {
			learning = null;
			return;
		}
		const key = learn(e);
		if (!key) return;
		const taken = lines.find((l) => l.code === key.code && l.id !== learning);
		if (taken) {
			error = `La touche ${taken.name} est déjà dans la liste.`;
		} else if (learning === 'new') {
			const id = `t-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
			save([...lines, { id, ...key, pad: null }]);
		} else {
			save(lines.map((l) => (l.id === learning ? { ...l, ...key } : l)));
		}
		learning = null;
	}
</script>

<!-- En capture : avant les raccourcis de l'éditeur de vue et le bouton qui a le focus. -->
<svelte:window onkeydowncapture={onKey} onkeyupcapture={onKey} />

<button type="button" class="btn btn-secondary" onclick={open}>
	Modifier les touches{lines.length ? ` (${lines.length})` : ''}
</button>

<dialog
	bind:this={dialogEl}
	onclose={() => (learning = null)}
	onclick={(e) => {
		if (e.target === dialogEl) dialogEl?.close();
	}}
>
	<div class="header">
		<strong>Touches — {widget.style.label || 'Clavier'}</strong>
		<button type="button" class="icon-btn" aria-label="Fermer" onclick={() => dialogEl?.close()}
			>×</button
		>
	</div>
	{#if error}<p class="error">{error}</p>{/if}

	{#each lines as line (line.id)}
		<div class="row">
			<button
				type="button"
				class="btn btn-secondary key"
				title="Changer de touche"
				onclick={() => wait(line.id)}
				>{learning === line.id ? 'Appuie sur une touche…' : line.name}</button
			>
			<select
				aria-label="Pad lancé par {line.name}"
				value={line.pad === null ? '' : String(line.pad)}
				onchange={(e) => {
					const pad = e.currentTarget.value === '' ? null : Number(e.currentTarget.value);
					save(lines.map((l) => (l.id === line.id ? { ...l, pad } : l)));
				}}
			>
				<option value="">Choisir un pad</option>
				{#each pads as w (w.id)}
					<option value={String(w.local_no)}>{nameOf(w)}</option>
				{/each}
				{#if line.pad !== null && !pads.some((w) => w.local_no === line.pad)}
					<option value={String(line.pad)}>Pad #{line.pad} introuvable</option>
				{/if}
			</select>
			<button
				type="button"
				class="icon-btn danger"
				aria-label="Retirer {line.name}"
				onclick={() => save(lines.filter((l) => l.id !== line.id))}>×</button
			>
		</div>
	{/each}

	<div class="actions">
		<button type="button" class="btn btn-primary" onclick={() => wait('new')}
			>{learning === 'new'
				? 'Appuie sur une touche… (Échap pour annuler)'
				: '+ Ajouter une touche'}</button
		>
	</div>
</dialog>

<style>
	dialog {
		width: min(520px, 94vw);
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
	.key {
		flex: 0 0 170px;
		justify-content: center;
	}
	.row select {
		flex: 1;
		min-width: 0;
		font-size: 13px;
		padding: 6px 8px;
		border-radius: 6px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-2);
		color: var(--text-primary);
	}
	.actions {
		margin-top: 14px;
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
	.icon-btn.danger:hover {
		color: var(--red);
		border-color: var(--red);
	}
</style>

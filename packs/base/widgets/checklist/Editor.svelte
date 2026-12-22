<script lang="ts">
	import type { Widget } from '$lib/types';

	// Éditeur d'items/colonnes de la Checklist : en popup plutôt qu'inline dans l'inspecteur (220px de
	// large) — François a signalé l'inline imbitable dès qu'il y a plusieurs colonnes. `<dialog>` natif :
	// backdrop, fermeture Échap et focus-trap gratuits, pas de librairie ni de gestion d'état maison.
	let { widget, onStyle }: { widget: Widget; onStyle: (style: Record<string, unknown>) => void } =
		$props();

	interface ItemDraft {
		id: string;
		text: string;
		page?: number;
		values?: Record<string, string>;
	}
	interface ColumnDraft {
		id: string;
		label: string;
		narrow?: boolean;
	}

	let dialogEl = $state<HTMLDialogElement>();

	const items = $derived((widget.style.items as ItemDraft[] | undefined) ?? []);
	const columns = $derived((widget.style.columns as ColumnDraft[] | undefined) ?? []);
	const pages = $derived((widget.style.pages as string[] | undefined) ?? []);

	function updatePages(raw: string) {
		const next = raw
			.split(',')
			.map((p) => p.trim())
			.filter(Boolean);
		save({ pages: next });
	}

	// `snapshot` : l'éditeur de vue clone ce style, et les lignes non touchées sont des proxies
	// Svelte que `structuredClone` refuse (BUG-091).
	const save = (patch: Record<string, unknown>) =>
		onStyle($state.snapshot({ ...widget.style, ...patch }) as Record<string, unknown>);
	const saveItems = (next: ItemDraft[]) => save({ items: next });
	const saveColumns = (next: ColumnDraft[]) => save({ columns: next });

	function addItem() {
		saveItems([...items, { id: `item-${Date.now()}`, text: '' }]);
	}

	function removeItem(index: number) {
		const next = [...items];
		next.splice(index, 1);
		saveItems(next);
	}

	function moveItem(index: number, dir: -1 | 1) {
		const next = [...items];
		const target = index + dir;
		if (target < 0 || target >= next.length) return;
		[next[index], next[target]] = [next[target], next[index]];
		saveItems(next);
	}

	function updateItemText(index: number, text: string) {
		const next = [...items];
		next[index] = { ...next[index], text };
		saveItems(next);
	}

	function updateItemPage(index: number, pageStr: string) {
		const next = [...items];
		const { page: _drop, ...rest } = next[index];
		next[index] = pageStr === '' ? rest : { ...rest, page: Number(pageStr) };
		saveItems(next);
	}

	// Le premier ajout crée toujours la colonne "title" : c'est celle que ChecklistWidget.svelte mappe
	// sur item.text (cf. colVal) — sans elle, le texte de chaque item ne serait éditable nulle part une
	// fois qu'on a des colonnes.
	function addColumn() {
		const column =
			columns.length === 0
				? { id: 'title', label: 'Titre' }
				: { id: `col-${Date.now()}`, label: `Colonne ${columns.length + 1}` };
		saveColumns([...columns, column]);
	}

	function removeColumn(index: number) {
		const next = [...columns];
		next.splice(index, 1);
		saveColumns(next);
	}

	function updateColumnLabel(index: number, label: string) {
		const next = [...columns];
		next[index] = { ...next[index], label };
		saveColumns(next);
	}

	function updateColumnNarrow(index: number, narrow: boolean) {
		const next = [...columns];
		next[index] = { ...next[index], narrow };
		saveColumns(next);
	}

	function itemValue(item: ItemDraft, colId: string): string {
		return colId === 'title' ? item.text : (item.values?.[colId] ?? '');
	}

	function updateItemValue(index: number, colId: string, value: string) {
		const next = [...items];
		const item = next[index];
		next[index] =
			colId === 'title'
				? { ...item, text: value }
				: { ...item, values: { ...(item.values ?? {}), [colId]: value } };
		saveItems(next);
	}
</script>

<label class="field">
	Pages (onglets, séparées par des virgules — laisser vide si une seule page)
	<input
		type="text"
		placeholder="ex. Avant-show, Pendant, Après"
		value={pages.join(', ')}
		oninput={(e) => updatePages(e.currentTarget.value)}
	/>
</label>
<button type="button" class="btn btn-secondary" onclick={() => dialogEl?.showModal()}>
	Modifier les items{items.length ? ` (${items.length})` : ''}
</button>

<dialog
	bind:this={dialogEl}
	class="checklist-dialog"
	onclick={(e) => {
		if (e.target === dialogEl) dialogEl?.close();
	}}
>
	<div class="checklist-dialog-header">
		<strong>Items — {widget.style.label || 'Checklist'}</strong>
		<button type="button" class="icon-btn" onclick={() => dialogEl?.close()}>×</button>
	</div>

	<div class="field">
		Colonnes (laisser vide pour une simple liste sans colonnes)
		<div class="checklist-editor">
			{#each columns as col, i (col.id)}
				<div class="checklist-editor-row">
					<input
						type="text"
						placeholder="Libellé"
						value={col.label}
						oninput={(e) => updateColumnLabel(i, e.currentTarget.value)}
					/>
					<label class="narrow-toggle">
						<input
							type="checkbox"
							checked={col.narrow ?? false}
							onchange={(e) => updateColumnNarrow(i, e.currentTarget.checked)}
						/>
						étroite
					</label>
					<button type="button" class="icon-btn danger" onclick={() => removeColumn(i)}>×</button>
				</div>
			{/each}
			<button type="button" class="btn btn-secondary" onclick={() => addColumn()}
				>+ Ajouter une colonne</button
			>
		</div>
	</div>
	<div class="field">
		Items
		<div class="checklist-editor">
			{#each items as item, i (item.id)}
				<div class="checklist-editor-row">
					{#if columns.length > 0}
						{#each columns as col (col.id)}
							<input
								type="text"
								placeholder={col.label}
								value={itemValue(item, col.id)}
								oninput={(e) => updateItemValue(i, col.id, e.currentTarget.value)}
							/>
						{/each}
					{:else}
						<input
							type="text"
							placeholder="Texte"
							value={item.text}
							oninput={(e) => updateItemText(i, e.currentTarget.value)}
						/>
					{/if}
					{#if pages.length > 0}
						<select
							value={item.page ?? 0}
							onchange={(e) => updateItemPage(i, e.currentTarget.value)}
						>
							{#each pages as pageName, pi (pi)}
								<option value={pi}>{pageName}</option>
							{/each}
						</select>
					{/if}
					<button type="button" class="icon-btn" disabled={i === 0} onclick={() => moveItem(i, -1)}
						>↑</button
					>
					<button
						type="button"
						class="icon-btn"
						disabled={i === items.length - 1}
						onclick={() => moveItem(i, 1)}>↓</button
					>
					<button type="button" class="icon-btn danger" onclick={() => removeItem(i)}>×</button>
				</div>
			{/each}
			<button type="button" class="btn btn-secondary" onclick={() => addItem()}
				>+ Ajouter un item</button
			>
		</div>
	</div>
</dialog>

<style>
	.field {
		display: flex;
		flex-direction: column;
		gap: 4px;
		font-size: 11px;
		color: var(--text-hint);
		margin-bottom: 12px;
	}
	.field input,
	.field select {
		font-size: 13px;
		padding: 6px 8px;
		border-radius: 6px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-2);
		color: var(--text-primary);
	}
	.checklist-editor {
		display: flex;
		flex-direction: column;
		gap: 4px;
	}
	.checklist-editor-row {
		display: flex;
		gap: 4px;
		align-items: center;
	}
	.checklist-editor-row input[type='text'] {
		flex: 1;
		min-width: 0;
		font-size: 12px;
		padding: 4px 6px;
		border-radius: 6px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-2);
		color: var(--text-primary);
	}
	.narrow-toggle {
		display: flex;
		align-items: center;
		gap: 3px;
		flex-shrink: 0;
		font-size: 10px;
		color: var(--text-hint);
		white-space: nowrap;
	}
	.checklist-editor-row select {
		font-size: 11px;
		padding: 4px 2px;
		border-radius: 6px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-2);
		color: var(--text-primary);
	}
	.icon-btn {
		flex-shrink: 0;
		width: 22px;
		height: 22px;
		line-height: 1;
		padding: 0;
		border-radius: 5px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-2);
		color: var(--text-secondary);
		cursor: pointer;
	}
	.icon-btn:hover:not(:disabled) {
		color: var(--text-primary);
	}
	.icon-btn:disabled {
		opacity: 0.35;
		cursor: default;
	}
	.icon-btn.danger:hover:not(:disabled) {
		color: var(--red);
		border-color: var(--red);
	}
	.checklist-dialog {
		width: min(640px, 92vw);
		max-height: 80vh;
		padding: 20px;
		border: 1px solid var(--border-subtle);
		border-radius: 12px;
		background: var(--surface-1);
		color: var(--text-primary);
	}
	.checklist-dialog::backdrop {
		background: rgba(0, 0, 0, 0.6);
	}
	.checklist-dialog-header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		margin-bottom: 16px;
		font-size: 14px;
	}
	.checklist-dialog .checklist-editor-row input[type='text'] {
		font-size: 13px;
		padding: 6px 8px;
	}
</style>

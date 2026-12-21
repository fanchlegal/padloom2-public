<script lang="ts">
	import { EMPTY_LIVE, type WidgetProps } from '$lib/widgets/contract';

	// Repris de padloom v1 : items cochables, organisés en pages (onglets) et
	// colonnes optionnelles (ex. une colonne "titre" + une colonne "durée").
	// État coché runtime seulement (comme les autres widgets continus, ex.
	// SliderWidget) : pas persisté en base, remis à zéro au rechargement ou
	// via le bouton Reset.
	interface ChecklistItem {
		id: string;
		text: string;
		page?: number;
		values?: Record<string, string>;
	}
	interface ChecklistColumn {
		id: string;
		label: string;
		narrow?: boolean;
	}

	let { widget, interactive = false, live = EMPTY_LIVE, onChange }: WidgetProps = $props();
	const command = $derived(live.command);

	const label = $derived(widget.style.label ?? '');
	const configItems = $derived((widget.style.items as ChecklistItem[]) ?? []);
	const pages = $derived((widget.style.pages as string[] | undefined) ?? []);
	const columns = $derived((widget.style.columns as ChecklistColumn[] | undefined) ?? []);
	const hasPages = $derived(pages.length > 0);
	const hasCols = $derived(columns.length > 0);

	let activePage = $state(0);
	let checkedIds = $state<Set<string>>(new Set());
	// Items ajoutés en direct par le bloc "Commande widget" (add_item) — jamais
	// persistés, comme le reste de l'état de ce widget (cf. note en tête de fichier).
	let liveExtraItems = $state<ChecklistItem[]>([]);
	const items = $derived([...configItems, ...liveExtraItems]);

	$effect(() => {
		if (command?.command !== 'add_item') return;
		const payload = command.payload as Partial<ChecklistItem> | undefined;
		const text = payload?.text;
		if (!text) return;
		const id = payload?.id ?? `live-${command.seq}`;
		liveExtraItems = [...liveExtraItems, { id, text, page: payload?.page }];
	});

	const visibleItems = $derived(
		hasPages ? items.filter((it) => (it.page ?? 0) === activePage) : items
	);

	function colVal(item: ChecklistItem, colId: string): string {
		if (colId === 'title') return item.text;
		return item.values?.[colId] ?? '';
	}

	function toggle(itemId: string) {
		if (!interactive) return;
		const checked = !checkedIds.has(itemId);
		const next = new Set(checkedIds);
		if (checked) next.add(itemId);
		else next.delete(itemId);
		checkedIds = next;
		onChange?.({ item_id: itemId, checked });
	}

	function reset() {
		checkedIds = new Set();
	}
</script>

<div class="checklist">
	{#if label}
		<span class="label">{label}</span>
	{/if}

	{#if hasPages}
		<div class="page-tabs">
			{#each pages as pageName, i (i)}
				<button
					type="button"
					class="page-tab"
					class:active={i === activePage}
					onclick={() => (activePage = i)}
				>
					{pageName}
				</button>
			{/each}
		</div>
	{/if}

	{#if hasCols && columns.length > 1}
		<div class="col-header">
			<span class="col-cb"></span>
			{#each columns as col (col.id)}
				<span class="col-cell" class:narrow={col.narrow}>{col.label}</span>
			{/each}
		</div>
	{/if}

	<div class="items">
		{#each visibleItems as item (item.id)}
			<label class="item" class:checked={checkedIds.has(item.id)} class:interactive>
				<input
					type="checkbox"
					checked={checkedIds.has(item.id)}
					disabled={!interactive}
					onchange={() => toggle(item.id)}
				/>
				{#if hasCols}
					{#each columns as col (col.id)}
						<span class="col-cell" class:col-title={col.id === 'title'} class:narrow={col.narrow}>
							{colVal(item, col.id)}
						</span>
					{/each}
				{:else}
					<span class="text">{item.text}</span>
				{/if}
			</label>
		{/each}
		{#if visibleItems.length === 0}
			<span class="empty">Aucun élément{hasPages ? ' sur cette page' : ''}</span>
		{/if}
	</div>

	{#if interactive && items.length > 0}
		<button type="button" class="reset-btn" onclick={reset}>Reset</button>
	{/if}
</div>

<style>
	.checklist {
		width: 100%;
		height: 100%;
		display: flex;
		flex-direction: column;
		gap: 4px;
		padding: 8px;
		border-radius: 8px;
		background: var(--surface-3);
		overflow: hidden;
		box-sizing: border-box;
	}
	.label {
		font-size: 11px;
		color: var(--text-secondary);
		padding: 0 2px;
	}
	.page-tabs {
		display: flex;
		flex-shrink: 0;
		border-bottom: 1px solid var(--border-subtle);
		gap: 2px;
	}
	.page-tab {
		flex: 1;
		border: none;
		background: none;
		color: var(--text-hint);
		font-size: 11px;
		font-weight: 500;
		padding: 4px 4px;
		cursor: pointer;
		border-bottom: 2px solid transparent;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}
	.page-tab:hover {
		color: var(--text-primary);
	}
	.page-tab.active {
		color: var(--accent);
		border-bottom-color: var(--accent);
	}
	.col-header {
		display: flex;
		align-items: center;
		padding: 2px 6px 2px 26px;
		font-size: 10px;
		color: var(--text-hint);
		text-transform: uppercase;
		letter-spacing: 0.05em;
		border-bottom: 1px solid var(--border-subtle);
		flex-shrink: 0;
		gap: 6px;
	}
	.col-cb {
		width: 15px;
		flex-shrink: 0;
	}
	.items {
		flex: 1;
		overflow-y: auto;
		display: flex;
		flex-direction: column;
		gap: 1px;
	}
	.item {
		display: flex;
		align-items: center;
		gap: 8px;
		padding: 4px 6px;
		border-radius: 5px;
		font-size: 12px;
		user-select: none;
		min-width: 0;
	}
	.item .text {
		min-width: 0;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}
	.item input[type='checkbox'] {
		flex-shrink: 0;
	}
	.item.interactive {
		cursor: pointer;
	}
	.item.interactive:hover {
		background: var(--surface-2);
	}
	.item.checked {
		opacity: 0.45;
	}
	.item.checked .text,
	.item.checked .col-title {
		text-decoration: line-through;
	}
	.col-cell {
		flex: 1 1 0;
		min-width: 0;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
		font-size: 11px;
		color: var(--text-secondary);
	}
	.col-cell.narrow {
		flex: 0 0 44px;
		font-size: 10px;
		font-variant-numeric: tabular-nums;
	}
	.col-title {
		flex: 2 1 0;
		color: var(--text-primary);
	}
	.empty {
		font-size: 11px;
		color: var(--text-hint);
		font-style: italic;
		padding: 4px 6px;
	}
	.reset-btn {
		align-self: flex-end;
		font-size: 11px;
		padding: 3px 8px;
		border-radius: 5px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-2);
		color: var(--text-secondary);
		cursor: pointer;
	}
	.reset-btn:hover {
		color: var(--text-primary);
	}
</style>

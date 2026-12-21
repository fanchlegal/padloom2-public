<script lang="ts">
	import { goto } from '$app/navigation';
	import type { GridCanvasConfig, Widget } from '$lib/types';
	import WidgetRenderer from './WidgetRenderer.svelte';

	let {
		config,
		widgets,
		selectedId = $bindable(null),
		selectedCells = $bindable([]),
		canPaste,
		onCopy,
		onPaste,
		onPlace,
		onMove,
		onResize
	}: {
		config: GridCanvasConfig;
		widgets: Widget[];
		selectedId?: number | null;
		selectedCells?: { col: number; row: number }[];
		canPaste: boolean;
		onCopy: (widgetId: number) => void;
		onPaste: (cells: { col: number; row: number }[]) => void;
		onPlace: (kind: string, col: number, row: number) => void;
		onMove: (widgetId: number, col: number, row: number) => void;
		onResize: (widgetId: number, colspan: number, rowspan: number) => void;
	} = $props();

	function span(widget: Widget): { col: number; row: number; colspan: number; rowspan: number } {
		const layout = widget.layout as {
			col?: number;
			row?: number;
			colspan?: number;
			rowspan?: number;
		};
		return {
			col: layout.col ?? 0,
			row: layout.row ?? 0,
			colspan: layout.colspan ?? 1,
			rowspan: layout.rowspan ?? 1
		};
	}

	function occupies(widget: Widget, col: number, row: number): boolean {
		const s = span(widget);
		return col >= s.col && col < s.col + s.colspan && row >= s.row && row < s.row + s.rowspan;
	}

	// Widget dont (col,row) est le coin d'origine (là où il doit être rendu).
	function widgetOrigin(col: number, row: number): Widget | undefined {
		return widgets.find((w) => {
			const s = span(w);
			return s.col === col && s.row === row;
		});
	}

	// Cellule couverte par le span d'un AUTRE widget (donc à ne pas rendre du tout).
	function isCovered(col: number, row: number): boolean {
		return widgets.some((w) => occupies(w, col, row) && !widgetOrigin(col, row));
	}

	function overlaps(
		excludeId: number,
		col: number,
		row: number,
		colspan: number,
		rowspan: number
	): boolean {
		if (col < 0 || row < 0 || col + colspan > config.cols || row + rowspan > config.rows)
			return true;
		for (const w of widgets) {
			if (w.id === excludeId) continue;
			const s = span(w);
			const colOverlap = col < s.col + s.colspan && col + colspan > s.col;
			const rowOverlap = row < s.row + s.rowspan && row + rowspan > s.row;
			if (colOverlap && rowOverlap) return true;
		}
		return false;
	}

	function handleDrop(event: DragEvent, col: number, row: number) {
		event.preventDefault();
		if (widgetOrigin(col, row) || isCovered(col, row)) return;
		const widgetId = event.dataTransfer?.getData('application/x-padloom2-widget-id');
		const newType = event.dataTransfer?.getData('application/x-padloom2-widget-type');
		if (widgetId) {
			onMove(Number(widgetId), col, row);
		} else if (newType) {
			onPlace(newType, col, row);
		}
	}

	const sortedCells = () => [...selectedCells].sort((a, b) => a.row - b.row || a.col - b.col);

	// Menu contextuel : Copier sur un widget, Coller sur une case vide.
	let menu = $state<{ x: number; y: number; col: number; row: number; widget?: Widget } | null>(
		null
	);

	// Dernière case cliquée : point de départ du rectangle de Maj+clic.
	let anchor: { col: number; row: number } | null = null;

	const isSelected = (col: number, row: number) =>
		selectedCells.some((c) => c.col === col && c.row === row);

	// Clic simple : une case. Cmd/Ctrl+clic : ajoute ou retire. Maj+clic : rectangle depuis la dernière.
	// Seules les cases vides se sélectionnent (on colle dedans).
	function select(widget: Widget | undefined, col: number, row: number, e?: MouseEvent) {
		selectedId = widget ? widget.id : null;
		if (widget) {
			selectedCells = [];
			return;
		}
		if (e?.shiftKey && anchor) {
			const [c0, c1] = [Math.min(anchor.col, col), Math.max(anchor.col, col)];
			const [r0, r1] = [Math.min(anchor.row, row), Math.max(anchor.row, row)];
			const rect = [];
			for (let r = r0; r <= r1; r++)
				for (let c = c0; c <= c1; c++)
					if (!widgets.some((w) => occupies(w, c, r))) rect.push({ col: c, row: r });
			selectedCells = rect;
			return;
		}
		anchor = { col, row };
		if (e?.metaKey || e?.ctrlKey) {
			selectedCells = isSelected(col, row)
				? selectedCells.filter((c) => c.col !== col || c.row !== row)
				: [...selectedCells, { col, row }];
		} else selectedCells = [{ col, row }];
	}

	function openMenu(e: MouseEvent, widget: Widget | undefined, col: number, row: number) {
		e.preventDefault();
		if (widget || !isSelected(col, row)) select(widget, col, row);
		if (widget || canPaste) menu = { x: e.clientX, y: e.clientY, col, row, widget };
	}

	let resizing = $state<{
		widgetId: number;
		startX: number;
		startY: number;
		startColspan: number;
		startRowspan: number;
		colspan: number;
		rowspan: number;
	} | null>(null);

	function handleResizeStart(e: PointerEvent, widget: Widget) {
		e.stopPropagation();
		(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
		const s = span(widget);
		resizing = {
			widgetId: widget.id,
			startX: e.clientX,
			startY: e.clientY,
			startColspan: s.colspan,
			startRowspan: s.rowspan,
			colspan: s.colspan,
			rowspan: s.rowspan
		};
	}

	function handleResizeMove(e: PointerEvent, widget: Widget) {
		if (!resizing || resizing.widgetId !== widget.id) return;
		const s = span(widget);
		const step = config.cell_size + config.gap;
		// Delta calculé depuis le point de départ fixe (pas depuis la dernière valeur
		// appliquée) : sinon chaque mouvement s'additionne à un total déjà décalé et
		// le redimensionnement dérive de plus en plus vite que la souris (BUG-006).
		const deltaCols = Math.round((e.clientX - resizing.startX) / step);
		const deltaRows = Math.round((e.clientY - resizing.startY) / step);
		const proposedColspan = Math.max(1, resizing.startColspan + deltaCols);
		const proposedRowspan = Math.max(1, resizing.startRowspan + deltaRows);

		// Chaque axe est vérifié indépendamment : un widget qui bloque l'agrandissement
		// horizontal ne doit pas geler aussi l'agrandissement vertical (BUG-006).
		let { colspan, rowspan } = resizing;
		if (!overlaps(widget.id, s.col, s.row, proposedColspan, rowspan)) {
			colspan = proposedColspan;
		}
		if (!overlaps(widget.id, s.col, s.row, colspan, proposedRowspan)) {
			rowspan = proposedRowspan;
		}
		resizing = { ...resizing, colspan, rowspan };
	}

	function handleResizeEnd(widget: Widget) {
		if (!resizing || resizing.widgetId !== widget.id) return;
		onResize(widget.id, resizing.colspan, resizing.rowspan);
		resizing = null;
	}
</script>

<div
	class="grid"
	style:grid-template-columns="repeat({config.cols}, {config.cell_size}px)"
	style:grid-template-rows="repeat({config.rows}, {config.cell_size}px)"
	style:gap="{config.gap}px"
>
	{#each Array(config.rows) as _, row (row)}
		{#each Array(config.cols) as _, col (col)}
			{#if !isCovered(col, row)}
				{@const widget = widgetOrigin(col, row)}
				{@const s = widget ? span(widget) : { colspan: 1, rowspan: 1 }}
				<div
					class="cell"
					role="gridcell"
					tabindex="-1"
					style:grid-column="{col + 1} / span {s.colspan}"
					style:grid-row="{row + 1} / span {s.rowspan}"
					ondragover={(e) => e.preventDefault()}
					ondrop={(e) => handleDrop(e, col, row)}
					class:cell-selected={!widget && isSelected(col, row)}
					oncontextmenu={(e) => openMenu(e, widget, col, row)}
					onclick={(e) => select(widget, col, row, e)}
					onkeydown={(e) => {
						if (e.key === 'Enter' || e.key === ' ') select(widget, col, row);
					}}
				>
					{#if widget}
						{@const displaySpan = resizing?.widgetId === widget.id ? resizing : s}
						<div
							class="placed"
							class:selected={selectedId === widget.id}
							class:resizing={resizing?.widgetId === widget.id}
							role="button"
							tabindex="0"
							draggable="true"
							style:width={resizing?.widgetId === widget.id
								? `calc(${displaySpan.colspan} * ${config.cell_size}px + ${displaySpan.colspan - 1} * ${config.gap}px)`
								: null}
							style:height={resizing?.widgetId === widget.id
								? `calc(${displaySpan.rowspan} * ${config.cell_size}px + ${displaySpan.rowspan - 1} * ${config.gap}px)`
								: null}
							ondragstart={(e) => {
								if (resizing) {
									e.preventDefault();
									return;
								}
								e.dataTransfer?.setData('application/x-padloom2-widget-id', String(widget.id));
							}}
							ondblclick={() => goto(`/widgets/${widget.id}/blocks`)}
						>
							<WidgetRenderer {widget} />
							<span
								class="widget-id"
								title="Numéro du widget dans cette vue — utile pour pl.call_local(local_no, ...)"
								>#{widget.local_no}</span
							>
							{#if selectedId === widget.id}
								<div
									class="resize-handle"
									role="slider"
									aria-valuenow={s.colspan}
									aria-valuemin={1}
									tabindex="-1"
									onpointerdown={(e) => handleResizeStart(e, widget)}
									onpointermove={(e) => handleResizeMove(e, widget)}
									onpointerup={() => handleResizeEnd(widget)}
								></div>
							{/if}
						</div>
					{/if}
				</div>
			{/if}
		{/each}
	{/each}
</div>

<svelte:window
	onclick={() => (menu = null)}
	onkeydown={(e) => e.key === 'Escape' && (menu = null)}
/>

{#if menu}
	{@const m = menu}
	<div class="menu" role="menu" style:left="{m.x}px" style:top="{m.y}px">
		{#if m.widget}
			<button type="button" role="menuitem" onclick={() => onCopy(m.widget!.id)}>Copier</button>
		{:else}
			<button type="button" role="menuitem" onclick={() => onPaste(selectedCells)}>Coller</button>
		{/if}
	</div>
{/if}

<style>
	.cell-selected {
		outline: 2px solid var(--accent);
		outline-offset: -2px;
	}
	.menu {
		position: fixed;
		z-index: 100;
		display: flex;
		flex-direction: column;
		background: var(--surface-1);
		border: 1px solid var(--border-subtle);
		border-radius: 6px;
		padding: 4px;
		box-shadow: 0 4px 12px rgb(0 0 0 / 0.25);
	}
	.menu button {
		background: none;
		border: none;
		color: inherit;
		text-align: left;
		padding: 4px 12px;
		border-radius: 4px;
		cursor: pointer;
	}
	.menu button:hover {
		background: var(--surface-2);
	}
	.grid {
		display: grid;
		position: relative;
	}
	.cell {
		position: relative;
		border-radius: 8px;
		background: var(--surface-2);
		border: 1px dashed var(--border-subtle);
	}
	.placed {
		position: absolute;
		inset: 0;
		cursor: grab;
	}
	.placed.selected {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
		border-radius: 10px;
	}
	.placed.resizing {
		z-index: 10;
	}
	.widget-id {
		position: absolute;
		top: 2px;
		left: 4px;
		font-size: 10px;
		font-variant-numeric: tabular-nums;
		color: var(--text-hint);
		background: var(--surface-1);
		padding: 0 3px;
		border-radius: 4px;
		pointer-events: none;
		user-select: none;
		opacity: 0;
		transition: opacity 0.1s ease;
	}
	.placed:hover .widget-id {
		opacity: 1;
	}
	.resize-handle {
		position: absolute;
		right: -4px;
		bottom: -4px;
		width: 14px;
		height: 14px;
		border-radius: 50%;
		background: var(--accent);
		border: 2px solid var(--surface-1);
		cursor: nwse-resize;
		touch-action: none;
	}
</style>

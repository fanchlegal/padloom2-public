<script lang="ts">
	import { page } from '$app/state';
	import { api } from '$lib/api';
	import { projectStore } from '$lib/project-store.svelte';
	import type {
		CanvasMode,
		FreeCanvasConfig,
		FreeLayout,
		GraphData,
		GridCanvasConfig,
		View,
		Widget
	} from '$lib/types';
	import { EditHistory } from '$lib/views/edit-history.svelte';
	import ViewVersionsDialog from '$lib/components/ViewVersionsDialog.svelte';
	import GridCanvas from '$lib/components/GridCanvas.svelte';
	import FreeCanvas from '$lib/components/FreeCanvas.svelte';
	import WidgetPalette from '$lib/components/WidgetPalette.svelte';
	import WidgetInspector from '$lib/components/WidgetInspector.svelte';
	import CodeEditor from '$lib/components/CodeEditor.svelte';

	const viewId = $derived(Number(page.params.id));

	let view = $state<View | null>(null);
	let error = $state<string | null>(null);
	let selectedId = $state<number | null>(null);
	// Une macro a modifié cette vue pendant qu'elle est ouverte ici. On ne recharge PAS tout
	// seul : le rechargement vide l'historique d'annulation et écraserait une modification en
	// cours. On propose, l'utilisateur décide (cf. .dev/DECISIONS.md DEC-93).
	let changedElsewhere = $state(false);

	$effect(() => {
		const id = viewId;
		const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
		const ws = new WebSocket(`${protocol}//${location.host}/ws`);
		ws.onmessage = (event) => {
			const message = JSON.parse(event.data);
			if (message.type === 'view_reload' && message.view_ids?.includes(id)) {
				changedElsewhere = true;
			}
		};
		return () => ws.close();
	});

	async function reloadView() {
		await flushSaves();
		try {
			view = await api.getView(viewId);
			selectedId = null;
			history.clear();
			renamed.clear();
			changedElsewhere = false;
		} catch (e) {
			error = (e as Error).message;
		}
	}

	$effect(() => {
		const id = viewId;
		const projectId = projectStore.currentProjectId;
		if (!projectId) return;
		view = null;
		history.clear();
		renamed.clear();
		changedElsewhere = false;
		api
			.getView(id)
			.then((v) => {
				view = v;
				// Retour depuis l'édition des blocs d'un widget (?widget=<id>) : rouvre son
				// inspecteur directement, sinon il faut le recliquer sur le canvas.
				const backTo = Number(page.url.searchParams.get('widget'));
				if (backTo) selectedId = backTo;
			})
			.catch((e) => (error = (e as Error).message));
		// Le contexte de Fixtures est toujours celui du projet actuellement sélectionné
		// dans la nav — y compris en éditant un modèle (project_id=null) : on construit
		// avec les Fixtures d'un projet de référence, remappées par nom à la duplication
		// (cf. .dev/DECISIONS.md DEC-26).
	});

	// Enregistrements différés (un par widget et par sorte de réglage) : regroupés pendant un geste,
	// mais toujours achevés avant d'annuler ou de restaurer, sinon ils écraseraient le résultat.
	const pendingSaves = new Map<
		string,
		{ timer: ReturnType<typeof setTimeout>; run: () => Promise<unknown> }
	>();

	function scheduleSave(key: string, delay: number, run: () => Promise<unknown>) {
		clearTimeout(pendingSaves.get(key)?.timer);
		pendingSaves.set(key, {
			run,
			timer: setTimeout(() => {
				pendingSaves.delete(key);
				run().catch((e) => (error = (e as Error).message));
			}, delay)
		});
	}

	async function flushSaves() {
		const pending = [...pendingSaves.values()];
		pendingSaves.clear();
		for (const { timer, run } of pending) clearTimeout(timer);
		await Promise.all(pending.map(({ run }) => run())).catch((e) => (error = (e as Error).message));
	}

	// --- Annuler / rétablir (DEC-72) -------------------------------------------------------------
	const history = new EditHistory();
	// Un widget supprimé puis recréé change d'identifiant : les commandes gardent l'id d'origine et
	// passent par `cur` pour retrouver le widget vivant.
	const renamed = new Map<number, number>();

	function cur(id: number): number {
		const seen = new Set<number>();
		while (renamed.has(id) && !seen.has(id)) {
			seen.add(id);
			id = renamed.get(id)!;
		}
		return id;
	}

	function widgetOf(id: number) {
		return view?.widgets.find((w) => w.id === cur(id));
	}

	async function setWidget(id: number, patch: { layout?: unknown; style?: unknown }) {
		const widget = widgetOf(id);
		if (!widget) return;
		Object.assign(widget, patch);
		await api.updateWidget(widget.id, patch);
	}

	function record(
		label: string,
		id: number,
		key: 'layout' | 'style',
		before: unknown,
		after: unknown,
		mergeKey?: string
	) {
		history.push({
			label,
			mergeKey,
			undo: () => setWidget(id, { [key]: before }),
			redo: () => setWidget(id, { [key]: after })
		});
	}

	/** Recrée un widget supprimé à l'identique (type, place, style, numéro local, liaison MIDI, flow). */
	async function recreate(id: number, saved: { widget: Widget; graph: GraphData }) {
		const created = await spawn(saved);
		if (!created) return;
		renamed.delete(created.id);
		if (created.id !== id) renamed.set(id, created.id);
	}

	/** Crée un widget depuis une copie ; `local_no` absent = le serveur en attribue un neuf (collage). */
	async function spawn(saved: {
		widget: Omit<Widget, 'local_no'> & { local_no?: number };
		graph: GraphData;
	}) {
		if (!view) return null;
		const { widget } = saved;
		const created = await api.createWidget({
			view_id: view.id,
			kind: widget.kind,
			layout: widget.layout,
			style: widget.style,
			local_no: widget.local_no
		});
		// Les déclencheurs sont une table à part depuis R3 : on les recrée après le widget.
		for (const binding of widget.bindings) {
			await api.createBinding({
				widget_id: created.id,
				kind: binding.kind,
				config: binding.config
			});
		}
		await api.updateBlockFlow(created.id, saved.graph);
		view.widgets = [...view.widgets, created];
		selectedId = created.id;
		selectedCells = [];
		return created;
	}

	// --- Copier / coller ---------------------------------------------------------------------------
	let clipboard = $state<{ widget: Widget; graph: GraphData } | null>(null);
	let selectedCells = $state<{ col: number; row: number }[]>([]);

	async function copyWidget(id: number) {
		const widget = widgetOf(id);
		if (!widget) return;
		try {
			await flushSaves();
			clipboard = {
				widget: structuredClone($state.snapshot(widget)) as Widget,
				graph: (await api.getBlockFlow(widget.id)).graph_data
			};
		} catch (e) {
			error = (e as Error).message;
		}
	}

	function fits(col: number, row: number, colspan: number, rowspan: number): boolean {
		const grid = view?.canvas_config as GridCanvasConfig | undefined;
		if (
			!view ||
			!grid ||
			col < 0 ||
			row < 0 ||
			col + colspan > grid.cols ||
			row + rowspan > grid.rows
		)
			return false;
		return !view.widgets.some((w) => {
			const l = w.layout as { col?: number; row?: number; colspan?: number; rowspan?: number };
			const c = l.col ?? 0;
			const r = l.row ?? 0;
			return (
				col < c + (l.colspan ?? 1) &&
				col + colspan > c &&
				row < r + (l.rowspan ?? 1) &&
				row + rowspan > r
			);
		});
	}

	/** Colle sur chaque case, en ordre de lecture ; un seul Cmd+Z défait tout le collage. */
	async function pasteCells(unsorted: { col: number; row: number }[]) {
		if (!view || !clipboard || unsorted.length === 0) return;
		const cells = [...unsorted].sort((a, b) => a.row - b.row || a.col - b.col);
		const layout = clipboard.widget.layout as { colspan?: number; rowspan?: number };
		const ids: number[] = [];
		let skipped = 0;
		try {
			for (const { col, row } of cells) {
				if (!fits(col, row, layout.colspan ?? 1, layout.rowspan ?? 1)) {
					skipped++;
					continue;
				}
				const widget = { ...clipboard.widget, layout: { ...clipboard.widget.layout, col, row } };
				delete (widget as { local_no?: number }).local_no;
				const created = await spawn({ widget, graph: clipboard.graph });
				if (created) ids.push(created.id);
			}
		} catch (e) {
			error = (e as Error).message;
		}
		if (skipped) error = `${skipped} case(s) ignorée(s) : occupées ou hors de la grille.`;
		if (ids.length === 0) return;
		let removed: { widget: Widget; graph: GraphData }[] = [];
		history.push({
			label: 'Collage de widgets',
			undo: async () => {
				removed = [];
				for (const id of ids) {
					const saved = await remove(id);
					if (saved) removed.push(saved);
				}
			},
			redo: async () => {
				ids.length = 0;
				for (const saved of removed) {
					const again = await spawn(saved);
					if (again) ids.push(again.id);
				}
			}
		});
	}

	/** Cmd+V : sur la case vide sélectionnée, sinon sur la première case libre en ordre de lecture. */
	function pasteShortcut() {
		const grid = view?.canvas_config as GridCanvasConfig | undefined;
		if (!grid || !clipboard) return;
		if (selectedCells.length) return pasteCells(selectedCells);
		const l = clipboard.widget.layout as { colspan?: number; rowspan?: number };
		for (let row = 0; row < grid.rows; row++)
			for (let col = 0; col < grid.cols; col++)
				if (fits(col, row, l.colspan ?? 1, l.rowspan ?? 1)) return pasteCells([{ col, row }]);
		error = 'Aucune case libre pour coller.';
	}

	/** Supprime le widget ; renvoie ce qu'il faut pour le recréer (widget + flow au moment de la suppression). */
	async function remove(id: number) {
		const widget = widgetOf(id);
		if (!view || !widget) return null;
		const saved = {
			widget: structuredClone($state.snapshot(widget)) as Widget,
			graph: (await api.getBlockFlow(widget.id)).graph_data
		};
		await api.deleteWidget(widget.id);
		view.widgets = view.widgets.filter((w) => w.id !== widget.id);
		if (selectedId === widget.id) selectedId = null;
		return saved;
	}

	function onKeydown(e: KeyboardEvent) {
		if (!(e.metaKey || e.ctrlKey) || e.altKey) return;
		const target = e.target as HTMLElement | null;
		if (target?.closest('input, textarea, select, [contenteditable], .cm-editor, dialog')) return;
		const key = e.key.toLowerCase();
		if (key === 'z' && !e.shiftKey) undo();
		else if ((key === 'z' && e.shiftKey) || key === 'y') redo();
		else if (key === 'c' && selectedId !== null) copyWidget(selectedId);
		else if (key === 'v' && clipboard) pasteShortcut();
		else return;
		e.preventDefault();
	}

	async function undo() {
		await flushSaves();
		await history.undo().catch((e) => (error = (e as Error).message));
	}

	async function redo() {
		await flushSaves();
		await history.redo().catch((e) => (error = (e as Error).message));
	}

	function updateWidgetStyle(
		widget: NonNullable<typeof selectedWidget>,
		style: Record<string, unknown>
	) {
		record(
			'Modification du widget',
			widget.id,
			'style',
			structuredClone($state.snapshot(widget.style)),
			structuredClone(style),
			`style:${widget.id}`
		);
		widget.style = style;
		scheduleSave(`style:${widget.id}`, 400, () => api.updateWidget(widget.id, { style }));
	}

	function changeLayout(widgetId: number, patch: Record<string, number>, label: string) {
		const widget = view?.widgets.find((w) => w.id === widgetId);
		if (!widget) return;
		const before = { ...widget.layout };
		const after = { ...before, ...patch };
		if (JSON.stringify(before) === JSON.stringify(after)) return;
		record(label, widgetId, 'layout', before, after);
		widget.layout = after;
		scheduleSave(`layout:${widgetId}`, 500, () => api.updateWidget(widgetId, { layout: after }));
	}

	const handlePlace = (kind: string, col: number, row: number) => createAt(kind, { col, row });
	const handlePlaceFree = (kind: string, layout: FreeLayout) => createAt(kind, { ...layout });

	async function createAt(kind: string, layout: Record<string, number>) {
		if (!view) return;
		try {
			const widget = await api.createWidget({ view_id: view.id, kind, layout });
			view.widgets = [...view.widgets, widget];
			selectedId = widget.id;
			let saved: { widget: Widget; graph: GraphData } | null = null;
			history.push({
				label: 'Ajout du widget',
				undo: async () => {
					saved = await remove(widget.id);
				},
				redo: async () => {
					if (saved) await recreate(widget.id, saved);
				}
			});
		} catch (e) {
			error = (e as Error).message;
		}
	}

	const handleMove = (widgetId: number, col: number, row: number) =>
		changeLayout(widgetId, { col, row }, 'Déplacement du widget');

	const handleResize = (widgetId: number, colspan: number, rowspan: number) =>
		changeLayout(widgetId, { colspan, rowspan }, 'Redimensionnement du widget');

	const handleMoveFree = (widgetId: number, x: number, y: number) =>
		changeLayout(widgetId, { x, y }, 'Déplacement du widget');

	const handleResizeFree = (widgetId: number, w: number, h: number) =>
		changeLayout(widgetId, { w, h }, 'Redimensionnement du widget');

	/** Coller en mode libre : une copie déposée au point cliqué, à sa taille d'origine. */
	async function pasteAt(x: number, y: number) {
		if (!view || !clipboard) return;
		const l = clipboard.widget.layout as Partial<FreeLayout>;
		const widget = {
			...clipboard.widget,
			layout: { x, y, w: l.w ?? 96, h: l.h ?? 96 }
		};
		delete (widget as { local_no?: number }).local_no;
		try {
			const created = await spawn({ widget, graph: clipboard.graph });
			if (created) selectedId = created.id;
		} catch (e) {
			error = (e as Error).message;
		}
	}

	async function deleteWidget(widget: NonNullable<typeof selectedWidget>) {
		if (!view) return;
		const label = widget.style.label || widget.kind;
		if (!confirm(`Supprimer le widget « ${label} » ? Son BlockFlow associé sera supprimé aussi.`)) {
			return;
		}
		const id = widget.id;
		try {
			await flushSaves();
			let saved = await remove(id);
			if (!saved) return;
			history.push({
				label: 'Suppression du widget',
				undo: async () => {
					if (saved) await recreate(id, saved);
				},
				redo: async () => {
					saved = await remove(id);
				}
			});
		} catch (e) {
			error = (e as Error).message;
		}
	}

	async function setGridConfig(canvas_config: GridCanvasConfig) {
		if (!view) return;
		view.canvas_config = canvas_config;
		await api.updateView(viewId, { canvas_config });
	}

	function updateGridConfig(field: keyof GridCanvasConfig, value: number) {
		if (!view || !Number.isFinite(value) || value < 1) return;
		const before = { ...(view.canvas_config as GridCanvasConfig) };
		const after = { ...before, [field]: value };
		history.push({
			label: 'Réglage de la grille',
			mergeKey: 'grid',
			undo: () => setGridConfig(before),
			redo: () => setGridConfig(after)
		});
		view.canvas_config = after;
		scheduleSave('grid', 400, () => api.updateView(viewId, { canvas_config: after }));
	}

	function updateFreeConfig(field: keyof FreeCanvasConfig, value: number) {
		if (!view || !Number.isFinite(value) || value < 1) return;
		const before = { ...(view.canvas_config as unknown as FreeCanvasConfig) };
		const after = { ...before, [field]: value };
		history.push({
			label: 'Réglage de la surface',
			mergeKey: 'grid',
			undo: () => setGridConfig(before as never),
			redo: () => setGridConfig(after as never)
		});
		view.canvas_config = after;
		scheduleSave('grid', 400, () => api.updateView(viewId, { canvas_config: after }));
	}

	/** Bascule grille <-> libre. Les positions sont CONVERTIES, jamais perdues : une case
	 *  devient des pixels et réciproquement, pour qu'un aller-retour rende la même vue. */
	async function setCanvasMode(next: CanvasMode) {
		if (!view || view.canvas_mode === next) return;
		const widgets = view.widgets;
		let config: Record<string, number>;
		let layouts: Record<number, Record<string, number>>;

		if (next === 'free') {
			const g = view.canvas_config as GridCanvasConfig;
			const step = g.cell_size + g.gap;
			const size = (n: number) => n * g.cell_size + (n - 1) * g.gap;
			config = { width: size(g.cols), height: size(g.rows) };
			layouts = Object.fromEntries(
				widgets.map((w) => {
					const l = w.layout as { col?: number; row?: number; colspan?: number; rowspan?: number };
					return [
						w.id,
						{
							x: (l.col ?? 0) * step,
							y: (l.row ?? 0) * step,
							w: size(l.colspan ?? 1),
							h: size(l.rowspan ?? 1)
						}
					];
				})
			);
		} else {
			// Retour à la grille : on garde la maille de la vue si elle en avait une, sinon
			// une maille fine, pour que l'arrondi déplace le moins possible les widgets.
			const f = view.canvas_config as unknown as FreeCanvasConfig;
			const cell = 8;
			config = {
				cols: Math.max(1, Math.round(f.width / cell)),
				rows: Math.max(1, Math.round(f.height / cell)),
				cell_size: cell,
				gap: 0
			};
			layouts = Object.fromEntries(
				widgets.map((w) => {
					const l = w.layout as Partial<FreeLayout>;
					return [
						w.id,
						{
							col: Math.round((l.x ?? 0) / cell),
							row: Math.round((l.y ?? 0) / cell),
							colspan: Math.max(1, Math.round((l.w ?? cell) / cell)),
							rowspan: Math.max(1, Math.round((l.h ?? cell) / cell))
						}
					];
				})
			);
		}

		try {
			await flushSaves();
			for (const w of widgets) {
				w.layout = layouts[w.id];
				await api.updateWidget(w.id, { layout: layouts[w.id] });
			}
			view.canvas_mode = next;
			view.canvas_config = config;
			await api.updateView(viewId, { canvas_mode: next, canvas_config: config });
			// Pas d'entrée d'historique : la bascule touche toute la vue d'un coup, et
			// « Versions » est déjà le filet pour ça.
			history.clear();
		} catch (e) {
			error = (e as Error).message;
		}
	}

	let versionsDialog = $state<ViewVersionsDialog>();
	let showInitScript = $state(false);
	let initScriptSaveTimer: ReturnType<typeof setTimeout> | undefined;

	function updateInitScript(value: string) {
		if (!view) return;
		view.init_script = value;
		clearTimeout(initScriptSaveTimer);
		initScriptSaveTimer = setTimeout(() => {
			api
				.updateView(viewId, { init_script: value || null })
				.catch((e) => (error = (e as Error).message));
		}, 500);
	}

	const selectedWidget = $derived(
		showInitScript ? null : (view?.widgets.find((w) => w.id === selectedId) ?? null)
	);
</script>

<svelte:window onkeydown={onKeydown} />

<svelte:head>
	<title>{view ? view.name : 'Vue'} — padloom2</title>
</svelte:head>

<div class="page">
	<header>
		<!-- L'éditeur de blocs a son « ← Vue » ; celui-ci n'avait rien, il fallait repasser par
		     le menu pour ressortir (ERGO-01 point 4). Un modèle renvoie à sa bibliothèque. -->
		<a href={view?.is_template ? '/templates' : '/'}>
			← {view?.is_template ? 'Modèles' : 'Vues'}
		</a>
		<span class="name">{view?.name ?? ''}</span>
		{#if view?.is_template}
			<span class="pill pill-accent">Modèle</span>
		{/if}
		{#if view}
			<div class="grid-config">
				<label>
					Vue
					<select
						value={view.canvas_mode}
						onchange={(e) => setCanvasMode(e.currentTarget.value as CanvasMode)}
					>
						<option value="grid">Grille</option>
						<option value="free">Libre</option>
					</select>
				</label>
			</div>
		{/if}
		{#if view && view.canvas_mode === 'free'}
			{@const free = view.canvas_config as unknown as FreeCanvasConfig}
			<div class="grid-config">
				<label>
					Largeur px
					<input
						type="number"
						min="1"
						value={free.width}
						oninput={(e) => updateFreeConfig('width', Number(e.currentTarget.value))}
					/>
				</label>
				<label>
					Hauteur px
					<input
						type="number"
						min="1"
						value={free.height}
						oninput={(e) => updateFreeConfig('height', Number(e.currentTarget.value))}
					/>
				</label>
			</div>
		{:else if view}
			{@const config = view.canvas_config as GridCanvasConfig}
			<div class="grid-config">
				<label>
					Col.
					<input
						type="number"
						min="1"
						value={config.cols}
						oninput={(e) => updateGridConfig('cols', Number(e.currentTarget.value))}
					/>
				</label>
				<label>
					Lignes
					<input
						type="number"
						min="1"
						value={config.rows}
						oninput={(e) => updateGridConfig('rows', Number(e.currentTarget.value))}
					/>
				</label>
				<label>
					Taille px
					<input
						type="number"
						min="20"
						value={config.cell_size}
						oninput={(e) => updateGridConfig('cell_size', Number(e.currentTarget.value))}
					/>
				</label>
			</div>
		{/if}
		<button
			class="btn btn-secondary"
			disabled={!history.nextUndo || history.busy}
			title={history.nextUndo ? `Annuler : ${history.nextUndo} (Ctrl+Z)` : 'Rien à annuler'}
			onclick={undo}>↶ Annuler</button
		>
		<button
			class="btn btn-secondary"
			disabled={!history.nextRedo || history.busy}
			title={history.nextRedo ? `Rétablir : ${history.nextRedo} (Ctrl+Maj+Z)` : 'Rien à rétablir'}
			onclick={redo}>↷ Rétablir</button
		>
		<button class="btn btn-secondary" onclick={() => versionsDialog?.open()}>Versions</button>
		<button
			class="btn btn-secondary"
			class:active={showInitScript}
			onclick={() => (showInitScript = !showInitScript)}
		>
			Script d'init{view?.init_script ? ' •' : ''}
		</button>
		<a class="btn btn-secondary player-link" href="/player/{viewId}" target="_blank">Player ↗</a>
	</header>

	{#if changedElsewhere}
		<div class="error-banner">
			<div class="banner warn">
				<span>Cette vue vient d'être modifiée ailleurs — une macro, sans doute.</span>
				<button type="button" class="btn btn-secondary" onclick={reloadView}>Recharger</button>
			</div>
		</div>
	{/if}

	{#if error}
		<div class="error-banner">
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
		</div>
	{/if}

	<ViewVersionsDialog
		bind:this={versionsDialog}
		{viewId}
		beforeRestore={flushSaves}
		onRestored={(restored) => {
			view = restored;
			selectedId = null;
			history.clear();
			renamed.clear();
		}}
	/>

	{#if view}
		<div class="editor">
			<WidgetPalette />
			{#if view.canvas_mode === 'free'}
				<FreeCanvas
					config={view.canvas_config as never}
					widgets={view.widgets}
					bind:selectedId
					canPaste={clipboard !== null}
					onCopy={copyWidget}
					onPaste={pasteAt}
					onPlace={handlePlaceFree}
					onMove={handleMoveFree}
					onResize={handleResizeFree}
				/>
			{:else}
				<GridCanvas
					config={view.canvas_config as never}
					widgets={view.widgets}
					bind:selectedId
					bind:selectedCells
					canPaste={clipboard !== null}
					onCopy={copyWidget}
					onPaste={pasteCells}
					onPlace={handlePlace}
					onMove={handleMove}
					onResize={handleResize}
				/>
			{/if}
			{#if showInitScript}
				<aside class="inspector init-script">
					<div class="kind no-capitalize">Script d'initialisation</div>
					<p class="hint">
						Exécuté une fois côté serveur quand cette vue passe de 0 à 1 Player affiché (premier
						écran qui l'ouvre) — mêmes <code>ctx</code>/<code>pl</code> que le bloc "Script Python".
					</p>
					<CodeEditor value={view.init_script ?? ''} onChange={updateInitScript} />
				</aside>
			{:else if selectedWidget}
				<WidgetInspector
					widget={selectedWidget}
					onStyle={(style) => updateWidgetStyle(selectedWidget, style)}
					onDelete={() => deleteWidget(selectedWidget)}
				/>
			{/if}
		</div>
	{:else if !error}
		<p class="loading">Chargement…</p>
	{/if}
</div>

<style>
	.page {
		height: 100%;
		display: flex;
		flex-direction: column;
	}
	header {
		/* `min-height` et non `height`, et la barre passe à la ligne : à 800 px de large elle
		   rognait « Player ↗ » — l'action la plus utile de la page (ERGO-01 point 4). */
		min-height: 48px;
		flex-shrink: 0;
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 10px 16px;
		padding: 8px 20px;
		border-bottom: 1px solid var(--border-subtle);
		background: var(--surface-1);
	}
	header > :global(.btn) {
		flex-shrink: 0;
	}
	header a {
		color: var(--text-secondary);
		text-decoration: none;
		font-size: 13px;
	}
	header a:hover {
		color: var(--text-primary);
	}
	.name {
		font-size: 14px;
		font-weight: 600;
		/* Un nom de vue long ne doit pas pousser les boutons hors de l'écran. */
		min-width: 0;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.grid-config {
		display: flex;
		flex-wrap: wrap;
		gap: 10px;
		margin-left: 8px;
	}
	.grid-config label {
		display: flex;
		align-items: center;
		gap: 5px;
		font-size: 11px;
		color: var(--text-hint);
	}
	.grid-config input {
		width: 48px;
		font-size: 12px;
		padding: 4px 6px;
		border-radius: 6px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-2);
		color: var(--text-primary);
	}
	.player-link {
		margin-left: auto;
		text-decoration: none;
	}
	.error-banner {
		padding: 12px 20px 0;
	}
	.editor {
		flex: 1;
		display: flex;
		min-height: 0;
	}
	.editor :global(.grid) {
		padding: 24px;
		overflow: auto;
	}
	.inspector {
		width: 220px;
		flex-shrink: 0;
		border-left: 1px solid var(--border-subtle);
		background: var(--surface-1);
		padding: 16px;
	}
	.inspector.init-script {
		width: 480px;
		display: flex;
		flex-direction: column;
	}
	.inspector.init-script .hint {
		font-size: 11px;
		color: var(--text-hint);
		line-height: 1.5;
		margin: 0 0 12px;
	}
	.inspector.init-script .hint code {
		background: var(--surface-2);
		padding: 1px 4px;
		border-radius: 3px;
	}
	header .btn.active {
		border-color: var(--accent);
		color: var(--text-primary);
	}
	.kind {
		font-size: 12px;
		font-weight: 600;
		text-transform: capitalize;
		margin-bottom: 12px;
	}
	.kind.no-capitalize {
		text-transform: none;
	}
	.loading,
	.error {
		padding: 20px;
		color: var(--text-hint);
	}
	.error {
		color: var(--red);
	}
</style>

<script lang="ts">
	import '@xyflow/svelte/dist/style.css';
	import { setContext } from 'svelte';
	import { page } from '$app/state';
	import {
		Background,
		Controls,
		SvelteFlow,
		addEdge,
		type Connection,
		type Edge,
		type Node
	} from '@xyflow/svelte';
	import { api } from '$lib/api';
	import { projectStore } from '$lib/project-store.svelte';
	import type { Widget } from '$lib/types';
	import FlowNode from '$lib/blocks/FlowNode.svelte';
	import ConfigPanel from '$lib/blocks/ConfigPanel.svelte';
	import FlowTestPanel from '$lib/blocks/FlowTestPanel.svelte';
	import BlockPalette from '$lib/blocks/BlockPalette.svelte';
	import BlockSourcePreview from '$lib/blocks/BlockSourcePreview.svelte';
	import { NODE_KINDS, type NodeKindDef } from '$lib/blocks/node-kinds';
	import { loadLibraryKinds } from '$lib/blocks/library-kinds';
	import { commit, goTo, redo, start, undo } from './history';

	const widgetId = $derived(Number(page.params.id));

	let libraryKinds = $state<Record<string, NodeKindDef>>({});
	// Un seul composant de rendu pour tous les types (natifs + bibliothèque, cf.
	// node-kinds.ts/library-kinds.ts) — dérivé du catalogue plutôt que listé à la
	// main, pour ne pas avoir à se souvenir de mettre à jour cette liste à chaque
	// nouveau bloc (BUG constaté : set_color/toggle_state invisibles car absents
	// d'une liste codée en dur ici).
	const allKinds = $derived<Record<string, NodeKindDef>>({ ...NODE_KINDS, ...libraryKinds });
	const nodeTypes = $derived(
		Object.fromEntries(Object.keys(allKinds).map((kind) => [kind, FlowNode]))
	);
	// FlowNode est instancié par SvelteFlow via `nodeTypes` (pas directement par
	// nous) — impossible de lui passer `allKinds` en prop, donc contexte.
	setContext('nodeKinds', () => allKinds);

	let sourcePreview = $state<ReturnType<typeof BlockSourcePreview>>();
	// Même raison que `nodeKinds` : FlowNode n'a pas de prop pour ça, un contexte
	// évite un dialogue par nœud (UI-04, double-clic : voir le code du bloc).
	setContext('openBlockSource', (kind: string) => sourcePreview?.open(kind));

	let widget = $state<Widget | null>(null);
	let nodes = $state.raw<Node[]>([]);
	let edges = $state.raw<Edge[]>([]);
	let viewport = $state({ x: 0, y: 0, zoom: 1 });
	let canvasEl = $state<HTMLDivElement>();
	let selectedNodeId = $state<string | null>(null);
	let contextMenu = $state<{ x: number; y: number; nodeId?: string; edgeId?: string } | null>(null);
	let error = $state<string | null>(null);
	let ready = $state(false);
	let saveTimer: ReturnType<typeof setTimeout> | undefined;
	let saving = Promise.resolve();
	let saved = ''; // le dernier état accepté par le serveur
	// Annuler / rétablir (DEC-184). `restores` remonte le panneau de réglages à chaque retour : un champ y
	// garde parfois un brouillon (JSON, code), qui montrerait encore l'état d'avant.
	let history = $state.raw(start(''));
	let restores = $state(0);
	let nextNodeSeq = 1;
	let testPanel = $state<ReturnType<typeof FlowTestPanel>>();

	const selectedNode = $derived(nodes.find((n) => n.id === selectedNodeId) ?? null);
	// Un Déclencheur ne peut être supprimé que s'il en reste un autre derrière —
	// jamais de flow sans point d'entrée (cf. BUG-030).
	const triggerCount = $derived(nodes.filter((n) => n.type === 'trigger').length);

	/** Recharge le widget après qu'un pack a modifié un de ses déclencheurs. */
	async function reloadWidget() {
		if (widget) widget = await api.getWidget(widget.id);
	}

	$effect(() => {
		const id = widgetId;
		const projectId = projectStore.currentProjectId;
		if (!projectId) return;
		ready = false;
		Promise.all([api.getWidget(id), api.getBlockFlow(id), loadLibraryKinds()])
			.then(([w, bf, lk]) => {
				widget = w;
				// ponytail : un flow créé hors de ce canvas (API directe) peut omettre `position` et `data`
				// (pas documentés comme requis dans docs/api.md) — sans eux SvelteFlow bloque la page sur
				// "chargement", et le panneau de réglages plante (BUG-112).
				const loadedNodes = (bf.graph_data.nodes as unknown as Node[]).map((n, i) => ({
					...n,
					data: n.data ?? {},
					position: n.position ?? { x: 320 + (i % 6) * 160, y: 120 + Math.floor(i / 6) * 120 }
				}));
				// Chaque flow doit avoir au moins un Déclencheur — plus la peine de le
				// glisser depuis la palette (cf. BUG-030), on le pose ici s'il manque.
				const hadTrigger = loadedNodes.some((n) => n.type === 'trigger');
				nodes = hadTrigger
					? loadedNodes
					: [
							{ id: 'trigger', type: 'trigger', position: { x: 40, y: 40 }, data: {} },
							...loadedNodes
						];
				edges = bf.graph_data.edges as unknown as Edge[];
				// Le déclencheur est sélectionné d'office : la sidebar montre tout de suite ses réglages.
				const trigger = nodes.find((n) => n.type === 'trigger');
				nodes = nodes.map((n) => ({ ...n, selected: n === trigger }));
				selectedNodeId = trigger?.id ?? null;
				libraryKinds = lk;
				history = start(serialize());
				saved = history.present;
				ready = true;
				if (!hadTrigger) scheduleSave();
			})
			.catch((e) => (error = (e as Error).message));
	});

	/** Le flow tel qu'il est enregistré, sans les champs internes de SvelteFlow. */
	function serialize() {
		return JSON.stringify({
			nodes: nodes.map((n) => ({
				id: n.id,
				type: n.type ?? 'script',
				position: n.position,
				data: n.data
			})),
			edges: edges.map((e) => ({
				id: e.id,
				source: e.source,
				target: e.target,
				sourceHandle: e.sourceHandle
			}))
		});
	}

	/** Un enregistrement à la fois, dans l'ordre : un envoi lent n'écrase jamais le suivant. */
	function save(id: number, state: string, restored = false) {
		saving = saving.then(async () => {
			try {
				await api.updateBlockFlow(id, JSON.parse(state));
				saved = state;
				error = null;
			} catch (e) {
				error = (e as Error).message;
				// Retour refusé (spectacle verrouillé) : l'écran remontre ce que le serveur a.
				if (restored && history.present === state) show(goTo(history, saved));
			}
		});
	}

	function scheduleSave() {
		const id = widgetId;
		const state = history.present;
		clearTimeout(saveTimer);
		saveTimer = setTimeout(() => save(id, state), 500);
	}

	/** À appeler après chaque geste. Même `key` à la suite (une frappe) : une seule étape. */
	function changed(label: string, key = '') {
		const next = commit(history, serialize(), label, key);
		if (next === history) return;
		history = next;
		scheduleSave();
	}

	function show(next: typeof history) {
		history = next;
		const graph = JSON.parse(next.present) as { nodes: Node[]; edges: Edge[] };
		// Un bloc encore là garde ses mesures et sa sélection : SvelteFlow ne le remesure pas.
		const live = new Map(nodes.map((n) => [n.id, n]));
		nodes = graph.nodes.map((n) => ({
			...n,
			measured: live.get(n.id)?.measured,
			selected: live.has(n.id) ? live.get(n.id)?.selected : n.id === selectedNodeId
		}));
		edges = graph.edges;
		restores++;
		closeContextMenu();
	}

	function restore(move: typeof undo) {
		const next = move(history);
		if (!ready || next === history) return;
		show(next);
		clearTimeout(saveTimer);
		save(widgetId, next.present, true);
	}

	function onKeydown(e: KeyboardEvent) {
		if (!(e.metaKey || e.ctrlKey) || e.altKey) return;
		const key = e.key.toLowerCase();
		if (key !== 'z' && key !== 'y') return;
		// Dans un champ où l'on tape, ⌘Z reste celui du champ. Une case à cocher ou une liste n'en a pas.
		const typing =
			'input:not([type=checkbox], [type=color]), textarea, [contenteditable], .cm-editor';
		if ((e.target as HTMLElement).closest?.(typing) || document.querySelector('dialog[open]'))
			return;
		e.preventDefault();
		restore(key === 'z' && !e.shiftKey ? undo : redo);
	}

	function addNode(kind: string, position: { x: number; y: number }) {
		const id = `${kind}-${Date.now()}-${nextNodeSeq++}`;
		nodes = [...nodes, { id, type: kind, position, data: { ...allKinds[kind].defaultData } }];
		selectedNodeId = id;
		changed('Ajout du bloc');
	}

	function handleDrop(event: DragEvent) {
		event.preventDefault();
		const kind = event.dataTransfer?.getData('application/x-padloom2-block-kind');
		if (!kind || !allKinds[kind] || !canvasEl) return;
		const rect = canvasEl.getBoundingClientRect();
		addNode(kind, {
			x: (event.clientX - rect.left - viewport.x) / viewport.zoom,
			y: (event.clientY - rect.top - viewport.y) / viewport.zoom
		});
	}

	function handleNodeDataChange(nodeId: string, data: Record<string, unknown>) {
		const before = nodes.find((n) => n.id === nodeId)?.data ?? {};
		const fields = Object.keys({ ...before, ...data }).filter((k) => before[k] !== data[k]);
		nodes = nodes.map((n) => (n.id === nodeId ? { ...n, data } : n));
		changed('Modification du bloc', `${nodeId}:${fields}`);
	}

	function handleDeleteNode(nodeId: string) {
		nodes = nodes.filter((n) => n.id !== nodeId);
		edges = edges.filter((e) => e.source !== nodeId && e.target !== nodeId);
		selectedNodeId = null;
		changed('Suppression du bloc');
	}

	/** La touche Suppr : comme les menus, elle laisse toujours un Déclencheur (BUG-110). */
	async function keepOneTrigger({ nodes: gone, edges: cut }: { nodes: Node[]; edges: Edge[] }) {
		const triggers = gone.filter((n) => n.type === 'trigger');
		if (triggers.length < triggerCount) return true;
		const removed = gone.filter((n) => n !== triggers[0]);
		const ids = new Set(removed.map((n) => n.id));
		return {
			nodes: removed,
			edges: cut.filter((e) => e.selected || ids.has(e.source) || ids.has(e.target))
		};
	}

	function handleConnect(connection: Connection) {
		edges = addEdge(connection, edges);
		changed('Ajout du lien');
	}

	function openNodeContextMenu({ node, event }: { node: Node; event: MouseEvent }) {
		event.preventDefault();
		selectedNodeId = node.id;
		contextMenu = { x: event.clientX, y: event.clientY, nodeId: node.id };
	}

	function openEdgeContextMenu({ edge, event }: { edge: Edge; event: MouseEvent }) {
		event.preventDefault();
		contextMenu = { x: event.clientX, y: event.clientY, edgeId: edge.id };
	}

	function closeContextMenu() {
		contextMenu = null;
	}

	function deleteFromContextMenu() {
		if (contextMenu?.nodeId) handleDeleteNode(contextMenu.nodeId);
		else if (contextMenu?.edgeId) {
			const id = contextMenu.edgeId;
			edges = edges.filter((e) => e.id !== id);
			changed('Suppression du lien');
		}
		closeContextMenu();
	}

	function triggerFromContextMenu() {
		closeContextMenu();
		testPanel?.run();
	}
</script>

<svelte:head>
	<title>Blocs — {widget?.kind ?? ''} — padloom2</title>
</svelte:head>

<svelte:window onclick={closeContextMenu} onkeydown={onKeydown} />

<div class="page">
	<header>
		{#if widget}
			<a href="/views/{widget.view_id}?widget={widget.id}">← Vue</a>
		{:else}
			<span></span>
		{/if}
		<span class="name">Blocs {widget ? `— ${widget.kind}` : ''}</span>
		{#if ready}
			{@const nextUndo = history.past.at(-1)?.label}
			{@const nextRedo = history.future.at(-1)?.label}
			<button
				class="btn btn-secondary undo"
				disabled={!nextUndo}
				title={nextUndo ? `Annuler : ${nextUndo} (Ctrl+Z)` : 'Rien à annuler'}
				onclick={() => restore(undo)}>↶ Annuler</button
			>
			<button
				class="btn btn-secondary"
				disabled={!nextRedo}
				title={nextRedo ? `Rétablir : ${nextRedo} (Ctrl+Maj+Z)` : 'Rien à rétablir'}
				onclick={() => restore(redo)}>↷ Rétablir</button
			>
		{/if}
	</header>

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

	{#if ready}
		<div class="editor">
			<BlockPalette {libraryKinds} />

			<div
				class="canvas"
				role="presentation"
				bind:this={canvasEl}
				ondragover={(e) => e.preventDefault()}
				ondrop={handleDrop}
				onkeyup={(e) => e.key.startsWith('Arrow') && changed('Déplacement du bloc', 'clavier')}
			>
				<SvelteFlow
					bind:nodes
					bind:edges
					bind:viewport
					{nodeTypes}
					onconnect={handleConnect}
					onbeforedelete={keepOneTrigger}
					onnodeclick={({ node }) => {
						selectedNodeId = node.id;
						closeContextMenu();
					}}
					onpaneclick={() => {
						selectedNodeId = null;
						closeContextMenu();
					}}
					onnodecontextmenu={openNodeContextMenu}
					onedgecontextmenu={openEdgeContextMenu}
					ondelete={({ nodes }) => changed(`Suppression du ${nodes.length ? 'bloc' : 'lien'}`)}
					onnodedragstop={() => changed('Déplacement du bloc')}
					colorMode="dark"
					fitView
					fitViewOptions={{ maxZoom: 0.75 }}
				>
					<Background />
					<Controls />
				</SvelteFlow>

				{#if contextMenu}
					{@const isTrigger = nodes.find((n) => n.id === contextMenu?.nodeId)?.type === 'trigger'}
					{@const isEdge = !!contextMenu.edgeId}
					<div class="context-menu" style:left="{contextMenu.x}px" style:top="{contextMenu.y}px">
						{#if !isEdge}<button onclick={triggerFromContextMenu}>Déclencher</button>{/if}
						{#if isEdge || !isTrigger || triggerCount > 1}
							<button class="danger" onclick={deleteFromContextMenu}>Supprimer</button>
						{/if}
					</div>
				{/if}
			</div>

			<div class="side">
				{#key restores}
					<ConfigPanel
						node={selectedNode}
						{libraryKinds}
						canDeleteTrigger={triggerCount > 1}
						{widgetId}
						bindings={widget?.bindings ?? []}
						onBindingSaved={reloadWidget}
						onChange={handleNodeDataChange}
						onDelete={handleDeleteNode}
					/>
				{/key}

				<FlowTestPanel bind:this={testPanel} {widgetId} />
			</div>
		</div>

		<BlockSourcePreview bind:this={sourcePreview} />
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
		height: 48px;
		flex-shrink: 0;
		display: flex;
		align-items: center;
		gap: 16px;
		padding: 0 20px;
		border-bottom: 1px solid var(--border-subtle);
		background: var(--surface-1);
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
	}
	.undo {
		margin-left: auto;
	}
	.error-banner {
		padding: 12px 20px 0;
	}
	.editor {
		flex: 1;
		display: flex;
		min-height: 0;
	}
	.canvas {
		flex: 1;
		min-width: 0;
	}
	.context-menu {
		position: fixed;
		z-index: 10;
		display: flex;
		flex-direction: column;
		min-width: 140px;
		padding: 4px;
		border-radius: 8px;
		border: 1px solid var(--border-visible);
		background: var(--surface-1);
		box-shadow: 0 8px 24px rgba(0, 0, 0, 0.4);
	}
	.context-menu button {
		padding: 8px 10px;
		border-radius: 6px;
		background: transparent;
		color: var(--text-primary);
		font-size: 12px;
		text-align: left;
	}
	.context-menu button:hover {
		background: var(--surface-2);
	}
	.context-menu button.danger {
		color: var(--red);
	}
	.side {
		display: flex;
		flex-direction: column;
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

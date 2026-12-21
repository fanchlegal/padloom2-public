<script lang="ts">
	import { packLabel, packOrder } from '$lib/packs/components';
	import { packVisibility } from '$lib/pack-visibility.svelte';
	import { NODE_KIND_LIST, type NodeKindDef } from './node-kinds';

	let { libraryKinds = {} }: { libraryKinds?: Record<string, NodeKindDef> } = $props();

	// Rangée par pack depuis ERGO-01 : les quatre catégories héritées de la v1 (Déclencheur /
	// Logique / Sortie / Perso) ne rangeaient plus rien — 25 des 36 blocs tombaient dans
	// « Sortie ». Le pack, lui, dit à quoi on touche, et retirer un pack retire sa section.
	// Le noyau n'écrit aucun nom de famille : chaque pack se nomme dans son `meta.ts`.

	// 'trigger' n'est jamais dans la palette : chaque flow en a déjà un, posé automatiquement
	// à l'ouverture (+page.svelte) — pas besoin de pouvoir en glisser un second (non
	// supprimable, cf. .dev/BUGS.md BUG-030). 'call_entry' reste, lui : on en pose plusieurs.
	const allItems = $derived([
		...NODE_KIND_LIST.filter((k) => k.kind !== 'trigger'),
		...Object.values(libraryKinds)
	]);

	let search = $state('');
	const query = $derived(search.trim().toLowerCase());
	const filteredItems = $derived(
		query
			? allItems.filter(
					(k) => k.label.toLowerCase().includes(query) || k.kind.toLowerCase().includes(query)
				)
			: allItems
	);

	// Une section par pack, plus une en tête pour les points d'entrée natifs, qui n'appartiennent
	// à aucun pack. Un bloc dont le pack ne s'est pas nommé (dossier sans `meta.ts`) garde une
	// section à son nom de dossier, en fin de liste, plutôt que de disparaître de la palette.
	const ENTRIES = '';

	const sections = $derived.by(() => {
		const byPack = new Map<string, NodeKindDef[]>();
		for (const item of filteredItems) {
			const key = item.pack ?? ENTRIES;
			byPack.set(key, [...(byPack.get(key) ?? []), item]);
		}
		const named = packOrder().filter((p) => packVisibility.shows(p));
		const unnamed = [...byPack.keys()]
			.filter((k) => k !== ENTRIES && !named.includes(k) && packVisibility.shows(k))
			.sort();
		return [ENTRIES, ...named, ...unnamed]
			.filter((key) => byPack.get(key)?.length)
			.map((key) => ({
				key: key || 'entrées',
				label: key === ENTRIES ? "Points d'entrée" : packLabel(key),
				items: byPack.get(key)!
			}));
	});

	function handleDragStart(event: DragEvent, kind: string) {
		event.dataTransfer?.setData('application/x-padloom2-block-kind', kind);
	}
</script>

<div class="palette">
	<div class="title">+ Ajouter un bloc</div>
	<input class="search" type="text" placeholder="Rechercher…" bind:value={search} />
	{#each sections as section (section.key)}
		<!-- Repliées par défaut (catalogue trop long pour tout afficher d'un coup) —
		     une recherche force l'ouverture des sections qui ont un résultat. -->
		<details open={query.length > 0}>
			<summary>{section.label} <span class="count">{section.items.length}</span></summary>
			{#each section.items as item (item.kind)}
				<div
					class="item"
					role="button"
					tabindex="0"
					draggable="true"
					ondragstart={(e) => handleDragStart(e, item.kind)}
				>
					<span class="dot" style:background={item.color}></span>
					{item.label}
				</div>
			{/each}
		</details>
	{/each}
	{#if query && sections.length === 0}
		<p class="hint">Aucun bloc pour « {search} ».</p>
	{/if}
	<p class="hint">Glisser un bloc sur le canevas.</p>
</div>

<style>
	.palette {
		width: 200px;
		flex-shrink: 0;
		border-right: 1px solid var(--border-subtle);
		background: var(--surface-1);
		padding: 16px 12px;
		overflow: auto;
	}
	.title {
		font-size: 11px;
		font-weight: 600;
		text-transform: uppercase;
		letter-spacing: 0.05em;
		color: var(--text-hint);
		padding: 0 6px 10px;
	}
	.search {
		width: 100%;
		padding: 7px 9px;
		margin-bottom: 10px;
		border-radius: 7px;
		background: var(--surface-2);
		border: 1px solid var(--border-visible);
		color: var(--text-primary);
		font-size: 12px;
	}
	details {
		margin-bottom: 4px;
	}
	summary {
		font-size: 11px;
		color: var(--text-secondary);
		padding: 6px;
		cursor: pointer;
		user-select: none;
	}
	.count {
		color: var(--text-hint);
		font-variant-numeric: tabular-nums;
	}
	.item {
		width: 100%;
		display: flex;
		align-items: center;
		gap: 8px;
		padding: 8px 10px;
		border-radius: 7px;
		border: 1px solid var(--border-subtle);
		background: transparent;
		color: var(--text-primary);
		font-size: 12px;
		margin-bottom: 4px;
		text-align: left;
		cursor: grab;
	}
	.item:hover {
		border-color: var(--border-visible);
	}
	.dot {
		width: 8px;
		height: 8px;
		border-radius: 50%;
		flex-shrink: 0;
	}
	.hint {
		font-size: 11px;
		color: var(--text-hint);
		margin-top: 12px;
		padding: 0 6px;
		line-height: 1.5;
	}
</style>

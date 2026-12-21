<script lang="ts">
	import { packLabel, packOrder } from '$lib/packs/components';
	import { packVisibility } from '$lib/pack-visibility.svelte';
	import { WIDGET_LIST, type RegisteredWidget } from '$lib/widgets/registry';

	// La palette se remplit depuis le registre (cf. tâche R2) : déposer un dossier
	// `packs/<pack>/widgets/<kind>/` suffit à voir le widget apparaître ici.
	//
	// Rangée par pack, comme la palette de blocs. Un premier essai regroupait par
	// `interaction` (« on appuie dessus », « on règle en continu »…) : c'était une erreur, et
	// François l'a vue tout de suite. `interaction` dit comment le CANVAS traite le widget —
	// est-ce qu'un clic déclenche son flow — pas ce qu'on en fait. Le Minuteur est
	// `autonomous` mais on appuie dessus pour le lancer ; l'Étiquette et le Projecteur sont
	// `trigger` mais on ne les pose pas pour cliquer. Une valeur technique ne fait pas une
	// catégorie d'usage. Le pack, lui, est un fait.
	const ENTRIES_OPEN = 1; // première section ouverte : les widgets génériques, le cas courant

	let search = $state('');
	const query = $derived(search.trim().toLowerCase());
	const filtered = $derived(
		query
			? WIDGET_LIST.filter(
					(w) =>
						w.meta.label.toLowerCase().includes(query) || w.meta.kind.toLowerCase().includes(query)
				)
			: WIDGET_LIST
	);

	const sections = $derived.by(() => {
		const byPack = new Map<string, RegisteredWidget[]>();
		for (const widget of filtered) {
			byPack.set(widget.pack, [...(byPack.get(widget.pack) ?? []), widget]);
		}
		const named = packOrder().filter((p) => packVisibility.shows(p));
		const unnamed = [...byPack.keys()]
			.filter((k) => !named.includes(k) && packVisibility.shows(k))
			.sort();
		return [...named, ...unnamed]
			.filter((pack) => byPack.get(pack)?.length)
			.map((pack) => ({
				pack,
				label: packLabel(pack),
				// Par ordre alphabétique : l'ordre du glob (par dossier) n'a aucun sens pour qui
				// cherche « Fader » dans une liste de douze.
				items: byPack.get(pack)!.sort((a, b) => a.meta.label.localeCompare(b.meta.label))
			}));
	});

	function handleDragStart(event: DragEvent, kind: string) {
		event.dataTransfer?.setData('application/x-padloom2-widget-type', kind);
	}
</script>

<div class="palette">
	<div class="title">Widgets</div>
	<input class="search" type="text" placeholder="Rechercher…" bind:value={search} />
	{#each sections as section, i (section.pack)}
		<details open={query.length > 0 || i < ENTRIES_OPEN}>
			<summary>{section.label} <span class="count">{section.items.length}</span></summary>
			{#each section.items as item (item.meta.kind)}
				<div
					class="item"
					draggable="true"
					role="button"
					tabindex="0"
					ondragstart={(e) => handleDragStart(e, item.meta.kind)}
				>
					{item.meta.label}
				</div>
			{/each}
		</details>
	{/each}
	{#if query && sections.length === 0}
		<p class="hint">Aucun widget pour « {search} ».</p>
	{/if}
	<p class="hint">Glisser un widget sur une case vide de la grille.</p>
</div>

<style>
	.palette {
		width: 180px;
		flex-shrink: 0;
		display: flex;
		flex-direction: column;
		gap: 4px;
		padding: 16px 12px;
		border-right: 1px solid var(--border-subtle);
		background: var(--surface-1);
	}
	.search {
		width: 100%;
		padding: 7px 9px;
		margin-bottom: 8px;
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
	.title {
		font-size: 11px;
		text-transform: uppercase;
		letter-spacing: 0.05em;
		color: var(--text-hint);
		padding: 0 6px 10px;
	}
	.item {
		padding: 9px 10px;
		border-radius: 8px;
		border: 1px solid var(--border-subtle);
		font-size: 13px;
		cursor: grab;
	}
	.item:hover {
		border-color: var(--border-visible);
	}
	.hint {
		font-size: 11px;
		color: var(--text-hint);
		margin-top: 12px;
		padding: 0 6px;
		line-height: 1.5;
	}
</style>

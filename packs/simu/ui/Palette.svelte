<script lang="ts">
	// La palette « Éléments », comme celle de l'éditeur de vues : Lumière, Plateau, et les
	// personnages et décor absents de la mémoire choisie, projecteurs du projet que le plan ne
	// montre pas encore. Un clic ajoute l'élément ; le
	// glisser sur le plan ou la Vue 3D le pose au point lâché (`Editor.drop`).
	import { T } from '../engine/catalog';
	import type { FixtureKind, ItemKind } from '../engine/types';
	import { ITEMS, type Editor } from './editor.svelte';
	import type { Patch } from './patch.svelte';

	let { ed, patch }: { ed: Editor; patch: Patch } = $props();
	let search = $state('');
	const q = $derived(search.trim().toLowerCase());
	const has = (s: string) => !q || s.toLowerCase().includes(q);

	const light = $derived(
		[
			...Object.entries(T).map(([k, t]) => ({
				label: t.n,
				add: () => patch.add(k as FixtureKind)
			})),
			{ label: 'Guirlande', add: () => patch.addGarland() }
		].filter((x) => has(x.label))
	);
	const stage = $derived(
		Object.entries(ITEMS)
			.map(([k, n]) => ({ label: n, add: () => ed.addItem(k as ItemKind) }))
			.filter((x) => has(x.label))
	);
	/** Les personnages et le décor du spectacle qui ne sont pas posés dans la mémoire choisie. */
	const away = $derived(ed.P.it.filter((i) => !ed.C.pl[i.id]?.on && has(i.n)));
	const unplaced = $derived(patch.unplaced.filter((p) => has(p.name)));
	const universe = (id: number) => patch.devices.findIndex((d) => d.id === id) + 1;
	const grab = (add: () => unknown) => (e: DragEvent) => {
		e.dataTransfer?.setData('text/plain', '');
		ed.drag = add;
	};
	const drop = () => (ed.drag = null);

	let adopting = $state(false);
	/** Un univers DMX déclaré après coup : tout ce qui a été posé sans lui entre au patch. */
	async function adoptAll() {
		adopting = true;
		await patch.adopt(patch.loose);
		adopting = false;
	}
</script>

<div class="palette">
	<div class="title">Éléments</div>
	<input class="search" type="text" placeholder="Rechercher…" bind:value={search} />
	{#if light.length}
		<details open>
			<summary>Lumière</summary>
			{#each light as x (x.label)}
				<button
					class="item"
					draggable="true"
					ondragstart={grab(x.add)}
					ondragend={drop}
					onclick={x.add}>{x.label}</button
				>
			{/each}
		</details>
	{/if}
	{#if stage.length}
		<details open>
			<summary>Plateau</summary>
			{#each stage as x (x.label)}
				<button
					class="item"
					draggable="true"
					ondragstart={grab(x.add)}
					ondragend={drop}
					onclick={x.add}>{x.label}</button
				>
			{/each}
		</details>
	{/if}
	{#if away.length}
		<details open>
			<summary>Personnages et décor</summary>
			{#each away as i (i.id)}
				<button
					class="item"
					draggable="true"
					ondragstart={grab(() => ed.pose(i.id))}
					ondragend={drop}
					onclick={() => ed.pose(i.id)}>{i.n}</button
				>
			{/each}
		</details>
	{/if}
	{#if patch.devices.length && patch.loose.length}
		<button
			class="btn btn-secondary loose"
			disabled={adopting}
			title="Les ajoute aux projecteurs du projet, sur le premier univers DMX"
			onclick={adoptAll}>Tout mettre au patch<small>{patch.loose.length}</small></button
		>
	{/if}
	{#if unplaced.length}
		<details open={!!q || unplaced.length < 6}>
			<summary>Déjà dans le projet</summary>
			{#each unplaced as p (p.id)}
				<button
					class="item"
					draggable="true"
					ondragstart={grab(() => patch.place(p))}
					ondragend={drop}
					onclick={() => patch.place(p)}
					>{p.name}<small>{universe(p.device_id)}·{p.base_channel}</small></button
				>
			{/each}
		</details>
	{/if}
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
		overflow-y: auto;
	}
	.title {
		font-family: var(--font-mono);
		font-size: 11px;
		text-transform: uppercase;
		letter-spacing: 0.1em;
		color: var(--text-hint);
		padding: 0 6px 10px;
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
		display: flex;
		flex-direction: column;
		margin-bottom: 4px;
	}
	summary {
		font-size: 11px;
		color: var(--text-secondary);
		padding: 6px;
		cursor: pointer;
		user-select: none;
	}
	.item {
		width: 100%;
		display: flex;
		align-items: center;
		gap: 8px;
		margin-bottom: 4px;
		padding: 9px 10px;
		border-radius: 8px;
		border: 1px solid var(--border-subtle);
		background: transparent;
		color: var(--text-primary);
		font-size: 13px;
		text-align: left;
	}
	.item:hover:not(:disabled) {
		border-color: var(--border-visible);
	}
	.item:disabled {
		opacity: 0.5;
		cursor: default;
	}
	.loose {
		margin: 6px 0;
		font-size: 12px;
	}
	small {
		margin-left: auto;
		font-family: var(--font-mono);
		font-size: 11px;
		color: var(--text-hint);
	}
</style>

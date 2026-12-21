<script lang="ts">
	// Le bouton « Lumières » posé sur le plan ou la Vue 3D : une case par projecteur et par
	// guirlande, cochée = montrée. `set` porte les lumières décochées (`f7`, `gA`) : le plan les
	// cache, la Vue 3D les éteint. Rien d'autre ne change : ni le spectacle, ni les mémoires, ni
	// la console. `clear` (Tout afficher, Tout rallumer) vide `set` ; `fill`, s'il est donné
	// (Tout cacher), y met tout.
	import type { SvelteSet } from 'svelte/reactivity';
	import type { Editor } from './editor.svelte';

	let {
		ed,
		set,
		clear,
		fill,
		onchange = () => {}
	}: {
		ed: Editor;
		set: SvelteSet<string>;
		clear: string;
		fill?: string;
		onchange?: () => void;
	} = $props();
	let menu = $state<HTMLDetailsElement>();

	const rows = $derived([
		...ed.P.fx.map((f) => ({ k: 'f' + f.id, n: f.id + ' · ' + f.n })),
		...ed.P.gu.map((g) => ({ k: 'g' + g.id, n: g.n }))
	]);
	function show(k: string, on: boolean) {
		if (on) set.delete(k);
		else set.add(k);
		onchange();
	}
	function all(on: boolean) {
		for (const r of rows)
			if (on) set.delete(r.k);
			else set.add(r.k);
		onchange();
	}
	// Se referme en touchant ailleurs.
	$effect(() => {
		const out = (e: PointerEvent) => {
			if (menu?.open && !menu.contains(e.target as Node)) menu.open = false;
		};
		addEventListener('pointerdown', out);
		return () => removeEventListener('pointerdown', out);
	});
</script>

<!-- Les gestes de l'image (tourner, choisir) ne doivent pas partir d'ici. -->
<details class="lights" bind:this={menu} onpointerdown={(e) => e.stopPropagation()}>
	<summary class:some={set.size > 0}
		>Lumières{#if set.size}<small>{set.size}</small>{/if}</summary
	>
	<div class="pop">
		<div class="bulk">
			<button class="btn btn-secondary" disabled={!set.size} onclick={() => all(true)}
				>{clear}</button
			>
			{#if fill}
				<button class="btn btn-secondary" onclick={() => all(false)}>{fill}</button>
			{/if}
		</div>
		<div class="list">
			{#each rows as r (r.k)}
				<label
					><input
						type="checkbox"
						checked={!set.has(r.k)}
						onchange={(e) => show(r.k, e.currentTarget.checked)}
					/>{r.n}</label
				>
			{/each}
		</div>
	</div>
</details>

<style>
	.lights {
		position: absolute;
		top: 10px;
		right: 10px;
		z-index: 5;
	}
	summary {
		list-style: none;
		cursor: pointer;
		display: flex;
		gap: 6px;
		align-items: center;
		padding: 6px 12px;
		border-radius: 8px;
		border: 1px solid var(--border-visible);
		background: color-mix(in srgb, var(--bg) 85%, transparent);
		color: var(--text-primary);
		font-size: 13px;
		user-select: none;
	}
	summary::-webkit-details-marker {
		display: none;
	}
	summary.some {
		border-color: var(--accent);
	}
	small {
		font-family: var(--font-mono);
		font-size: 11px;
		color: var(--accent);
	}
	.pop {
		position: absolute;
		top: calc(100% + 6px);
		right: 0;
		width: 240px;
		padding: 8px;
		border-radius: 12px;
		background: var(--surface-2);
		box-shadow: var(--shadow-raised);
	}
	.bulk {
		display: flex;
		gap: 6px;
		margin-bottom: 6px;
	}
	.bulk .btn {
		flex: 1;
		justify-content: center;
		padding: 6px 8px;
		font-size: 12px;
	}
	.list {
		max-height: 320px;
		overflow-y: auto;
		display: flex;
		flex-direction: column;
	}
	label {
		display: flex;
		gap: 8px;
		align-items: center;
		padding: 5px 6px;
		border-radius: 6px;
		font-size: 13px;
		color: var(--text-primary);
		cursor: pointer;
	}
	label:hover {
		background: var(--surface-3);
	}
	input {
		accent-color: var(--accent);
	}
</style>

<script lang="ts">
	// Les ampoules d'une guirlande dans la mémoire choisie : sélection (une, plusieurs, une sur
	// deux, inversée), niveau et couleur par ampoule.
	import { BC } from '../engine/catalog';
	import { lin } from '../engine/math';
	import type { Garland } from '../engine/types';
	import type { Editor } from './editor.svelte';
	import Slider from './Slider.svelte';

	let { ed, g }: { ed: Editor; g: Garland } = $props();
	/** Niveaux et couleurs de la guirlande dans le tableau courant. */
	const s = $derived<{ l: number[]; c?: string[] }>(ed.C.g[g.id] || { l: [] });
	/** Les mêmes, créés au besoin avant d'y écrire. */
	const own = () => (ed.C.g[g.id] ??= { l: Array(g.nb).fill(0) });
	const all = $derived(Array.from({ length: g.nb }, (_, i) => i));
	const picked = $derived(ed.sB.size ? [...ed.sB] : all);
	const first = $derived(picked[0] || 0);
	const col = (i: number) => s.c?.[i] || g.c[i];
	const total = $derived(ed.P.gu.reduce((a, q) => a + q.nb, 0));

	/** Pastille d'une ampoule : sa couleur, assombrie selon son niveau. */
	function bulb(c: string, l: number) {
		const [r, gg, b] = lin(c).map((v) =>
			Math.round(255 * (v * (0.06 + 0.94 * (l / 100) ** 1.3)) ** (1 / 2.2))
		);
		return `background:rgb(${r},${gg},${b});${l ? `box-shadow:0 0 ${l / 6}px ${c}` : ''}`;
	}

	function pickBulb(i: number) {
		if (ed.sB.has(i)) ed.sB.delete(i);
		else ed.sB.add(i);
	}
	function setSel(list: number[]) {
		ed.sB.clear();
		for (const i of list) ed.sB.add(i);
	}
	function setLevel(v: number) {
		const o = own();
		for (const i of picked) o.l[i] = v;
	}
	function setColor(v: string) {
		const o = own();
		o.c ??= [...g.c];
		for (const i of picked) o.c[i] = v;
	}
</script>

<div class="bulbs">
	{#each all as i (i)}
		<button
			class="b"
			aria-pressed={ed.sB.has(i)}
			aria-label="Ampoule {i + 1}, {s.l[i] || 0} %"
			onclick={() => pickBulb(i)}><i style={bulb(col(i), s.l[i] || 0)}></i>{i + 1}</button
		>
	{/each}
</div>
<div class="chips">
	<button class="btn btn-secondary" onclick={() => setSel(ed.sB.size ? [] : all)}
		>{ed.sB.size ? 'Aucune' : 'Toutes'}</button
	>
	<button class="btn btn-secondary" onclick={() => setSel(all.filter((i) => i % 2 == 0))}
		>1 sur 2</button
	>
	<button class="btn btn-secondary" onclick={() => setSel(all.filter((i) => !ed.sB.has(i)))}
		>Inverser</button
	>
</div>
<Slider
	label={ed.sB.size
		? ed.sB.size + (ed.sB.size > 1 ? ' ampoules' : ' ampoule')
		: 'Toutes les ampoules'}
	bind:value={() => s.l[first] || 0, setLevel}
	min={0}
	max={100}
	unit=" %"
/>
<div class="chips">
	<button class="btn btn-secondary" onclick={() => setLevel(0)}>0</button>
	<button class="btn btn-secondary" onclick={() => setLevel(100)}>100</button>
	<button
		class="btn btn-secondary"
		onclick={() => {
			const o = own();
			for (const i of picked)
				o.l[i] = Math.random() < 0.2 ? 0 : Math.round(15 + Math.random() * 75);
		}}>Irrégulier</button
	>
</div>
<div class="colors">
	{#each [...BC, '#ffffff'] as k (k)}
		<button aria-label="Couleur {k}" style:background={k} onclick={() => setColor(k)}></button>
	{/each}
	<input type="color" aria-label="Autre couleur" bind:value={() => col(first), setColor} />
</div>
{#if total > 64}
	<p class="warn">Au-delà de 64 ampoules, les suivantes n’éclairent plus.</p>
{/if}

<style>
	.bulbs {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(34px, 1fr));
		gap: 4px;
		margin: 0 0 10px;
	}
	.b {
		display: grid;
		place-items: center;
		gap: 2px;
		padding: 5px 0 3px;
		border-radius: 8px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-2);
		color: var(--text-hint);
		font-family: var(--font-mono);
		font-size: 10px;
	}
	.b[aria-pressed='true'] {
		border-color: var(--accent);
		background: var(--accent-soft);
		color: var(--text-primary);
	}
	.b i {
		width: 14px;
		height: 14px;
		border-radius: 50% 50% 46% 46%;
		border: 1px solid var(--border-visible);
	}
	.chips,
	.colors {
		display: flex;
		flex-wrap: wrap;
		gap: 4px;
		margin-bottom: 10px;
	}
	.chips .btn {
		padding: 4px 10px;
		font-size: 12px;
	}
	.colors button {
		width: 24px;
		height: 24px;
		border-radius: 50%;
		border: 1px solid var(--border-visible);
		padding: 0;
	}
	.colors input {
		width: 32px;
		height: 24px;
	}
	.warn {
		font-size: 12px;
		color: var(--orange);
	}
</style>

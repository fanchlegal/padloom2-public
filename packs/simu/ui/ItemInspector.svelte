<script lang="ts">
	// L'inspecteur d'un personnage ou d'un élément de décor : nom, couleurs, dimensions ; puis,
	// dans la mémoire choisie, sa place (posture, position, orientation) et *Retirer de cette
	// mémoire* (il retourne dans la palette, *Personnages et décor*).
	import { POSE } from '../engine/catalog';
	import { MODEL_SIZE, SIZE_MAX, SIZE_MIN } from '../engine/glb';
	import type { Item, Pose } from '../engine/types';
	import { cueLabel, ITEMS, type Editor } from './editor.svelte';
	import Slider from './Slider.svelte';
	import Xyz from './Xyz.svelte';

	let { ed, i }: { ed: Editor; i: Item } = $props();
	const p = $derived(ed.C.pl[i.id]);
	/** Un quart de tour de plus à un objet importé couché ou à l'envers. */
	const tip = (k: 'rx' | 'rz') => (i[k] = ((i[k] ?? 0) + 1) % 4);

	/** Même place et orientation dans toutes les mémoires ; présence et posture restent. */
	function samePlace() {
		for (const q of ed.P.cues) q.pl[i.id] = { ...p, on: q.pl[i.id].on, p: q.pl[i.id].p };
	}
	function remove() {
		ed.P.it = ed.P.it.filter((x) => x.id !== i.id);
		for (const q of ed.P.cues) delete q.pl[i.id];
		ed.toggle('i' + i.id);
	}
	const num = (k: 'w' | 'h' | 'd' | 's', d: number) => ({
		get v() {
			return i[k] || d;
		},
		set v(x: number) {
			i[k] = x;
		}
	});
</script>

<h4>{i.n}</h4>
<div class="sub">{ITEMS[i.t]}</div>

<label class="f"><span class="lb">Nom</span><input type="text" bind:value={i.n} /></label>
<div class="two">
	<label class="f"
		><span class="lb">{i.t == 'perso' ? 'Haut' : 'Couleur'}</span><input
			type="color"
			bind:value={i.c1}
		/></label
	>
	{#if i.t == 'perso' || (i.t == 'modele' && i.c2)}
		<label class="f"
			><span class="lb">{i.t == 'perso' ? 'Bas' : 'Couleur 2'}</span><input
				type="color"
				bind:value={() => i.c2 ?? i.c1, (v) => (i.c2 = v)}
			/></label
		>
	{/if}
</div>
{#if i.t == 'cube'}
	{@const w = num('w', 1)}
	{@const h = num('h', 0.4)}
	{@const d = num('d', 1)}
	<Slider label="Largeur" bind:value={w.v} min={0.1} max={6} step={0.05} unit=" m" />
	<Slider label="Hauteur" bind:value={h.v} min={0.02} max={4} step={0.02} unit=" m" />
	<Slider label="Profondeur" bind:value={d.v} min={0.05} max={4} step={0.05} unit=" m" />
{:else if i.t == 'rhino'}
	{@const s = num('s', 1)}
	<Slider label="Taille" bind:value={s.v} min={0.3} max={2} step={0.05} />
{:else if i.t == 'modele'}
	<Slider
		label="Taille"
		bind:value={
			() => Math.round((i.s ?? 1) * MODEL_SIZE * 100) / 100, (v: number) => (i.s = v / MODEL_SIZE)
		}
		min={SIZE_MIN}
		max={SIZE_MAX}
		step={0.05}
		unit=" m"
	/>
	<div class="two">
		<button class="btn btn-secondary wide" onclick={() => tip('rx')}>Basculer</button>
		<button class="btn btn-secondary wide" onclick={() => tip('rz')}>Pencher</button>
	</div>
{/if}

{#if p?.on}
	<div class="sep"></div>
	<div class="sect">Dans <b>{cueLabel(ed.P, ed.C)}</b></div>
	{#if i.t == 'perso'}
		<label class="f"
			><span class="lb">Posture</span>
			<select bind:value={() => p.p || 'debout', (v: Pose) => (p.p = v)}>
				{#each Object.entries(POSE) as [k, n] (k)}<option value={k}>{n}</option>{/each}
			</select></label
		>
	{/if}
	<Xyz label="Place (m)" o={p} keys={['x', 'y', 'z']} />
	<Slider label="Orientation" bind:value={p.r} min={-180} max={360} step={5} unit="°" />
	<button class="btn btn-secondary wide" onclick={samePlace}>Même place partout</button>
	<button class="btn btn-secondary wide" onclick={() => ed.retire(i.id)}
		>Retirer de cette mémoire</button
	>
{/if}

<div class="actions">
	<button class="btn btn-danger" onclick={remove}>Supprimer</button>
</div>

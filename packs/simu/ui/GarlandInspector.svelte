<script lang="ts">
	// L'inspecteur d'une guirlande : nom, univers, adresse, ampoules, accroche ; puis, dans la
	// mémoire choisie, ses ampoules (`Bulbs`). Trois circuits par ampoule : R, V, B.
	import { BC } from '../engine/catalog';
	import { cl } from '../engine/math';
	import type { Garland } from '../engine/types';
	import Bulbs from './Bulbs.svelte';
	import { cueLabel, type Editor } from './editor.svelte';
	import type { Patch } from './patch.svelte';
	import Slider from './Slider.svelte';
	import Xyz from './Xyz.svelte';

	// `shared` : les appareils avec qui l'adresse est partagée.
	let {
		ed,
		patch,
		g,
		gi,
		shared
	}: { ed: Editor; patch: Patch; g: Garland; gi: number; shared?: string[] } = $props();
	const p = $derived(patch.byId(g.fixture_id));

	function remove() {
		for (const q of ed.P.cues) delete q.g[g.id];
		ed.P.gu.splice(gi, 1);
		ed.clearSelection();
	}
	function setCount(v: number) {
		while (g.c.length < v) g.c.push(g.c[g.c.length % 5] || BC[0]);
		for (const cue of ed.P.cues) {
			const t = (cue.g[g.id] ??= { l: [] });
			while (t.l.length < v) t.l.push(t.l[t.l.length - 1] || 0);
		}
		g.nb = v;
		for (const b of [...ed.sB]) if (b >= v) ed.sB.delete(b);
		patch.sync(); // réécrit les rôles de sa fixture
	}
</script>

<h4>G{gi + 1} · {g.n}</h4>
<div class="sub">
	Guirlande · {g.nb} ampoules{#if g.fixture_id == null}<span class="pill pill-warn">hors patch</span
		>{/if}
</div>

<label class="f"><span class="lb">Nom</span><input type="text" bind:value={g.n} /></label>
<div class="two">
	{#if p}
		<label class="f"
			><span class="lb">Univers</span>
			<select value={p.device_id} onchange={(e) => patch.move(g, Number(e.currentTarget.value))}>
				{#each patch.devices as d (d.id)}<option value={d.id}>{d.name}</option>{/each}
			</select></label
		>
	{/if}
	<label class="f"
		><span class="lb"
			>Adresse{#if shared}<span
					class="shared"
					title={'Partagée avec ' + shared.join(', ')}
					aria-label={'Partagée avec ' + shared.join(', ')}
				></span>{/if}</span
		>
		<input
			type="number"
			min="1"
			max="512"
			bind:value={() => g.ad, (v) => (g.ad = cl(Math.round(v || 1), 1, 512))}
		/></label
	>
</div>
{#if g.fixture_id == null}
	<button class="btn btn-secondary wide" onclick={() => patch.adopt([g])}>Mettre au patch</button>
{/if}
<Slider label="Ampoules" bind:value={() => g.nb, setCount} min={2} max={32} />
<Slider label="Flèche" bind:value={g.fl} min={0} max={2} step={0.05} unit=" m" />
<Xyz label="Jardin (m)" o={g} keys={['x1', 'y1', 'z1']} />
<Xyz label="Cour (m)" o={g} keys={['x2', 'y2', 'z2']} />

<div class="sep"></div>
<div class="sect">Dans <b>{cueLabel(ed.P, ed.C)}</b></div>
<Bulbs {ed} {g} />

<div class="actions">
	<button class="btn btn-danger" onclick={remove}>Supprimer</button>
</div>

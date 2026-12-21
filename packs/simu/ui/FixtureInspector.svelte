<script lang="ts">
	// L'inspecteur d'un projecteur : ce qui vaut pour tout le spectacle (nom, univers, adresse,
	// optique, accroche, visée), puis ce qui change dans la mémoire choisie (niveau, couleur LED).
	// L'univers et l'adresse sont ceux de la fixture du projet que le projecteur est (`patch`).
	import { GELS, T } from '../engine/catalog';
	import { cl } from '../engine/math';
	import type { Fixture, FixtureKind } from '../engine/types';
	import { clone, cueLabel, nid, type Editor } from './editor.svelte';
	import type { Patch } from './patch.svelte';
	import Slider from './Slider.svelte';
	import Xyz from './Xyz.svelte';

	// `shared` : les appareils avec qui l'adresse est partagée.
	let { ed, patch, f, shared }: { ed: Editor; patch: Patch; f: Fixture; shared?: string[] } =
		$props();
	const KNIVES = ['Couteau gauche', 'Couteau droit', 'Couteau haut', 'Couteau bas'];
	const p = $derived(patch.byId(f.fixture_id));
	const c = $derived(ed.C);

	function setKind(t: FixtureKind) {
		const from = f.t;
		f.t = t;
		f.a = cl(f.a, ...T[t].a);
		patch.retype(f, from);
	}

	/** Copie symétrique jardin / cour, à l'adresse libre suivante de son univers, avec sa
	 * propre fixture. */
	async function mirror() {
		const src = f,
			m = clone(src),
			device = patch.deviceFor(src);
		m.n += ' bis';
		m.x = -m.x;
		m.tx = -m.tx;
		m.ad = device == null ? ed.free() : patch.free(device);
		m.fixture_id = await patch.create(m.n, m.t, m.ad, device);
		m.id = nid(ed.P.fx);
		for (const q of ed.P.cues) {
			q.lv[m.id] = q.lv[src.id] || 0;
			if (q.co[src.id]) q.co[m.id] = q.co[src.id];
		}
		ed.P.fx.push(m);
		ed.choose('f' + m.id);
		ed.commit();
	}

	function remove() {
		const id = f.id;
		ed.P.fx = ed.P.fx.filter((x) => x.id !== id);
		for (const q of ed.P.cues) {
			delete q.lv[id];
			delete q.co[id];
		}
		if (ed.solo === id) ed.solo = null;
		ed.toggle('f' + id);
	}
</script>

<h4>{f.id} · {f.n}</h4>
<div class="sub">
	{T[f.t].n}{#if f.fixture_id == null}<span class="pill pill-warn">hors patch</span>{/if}
</div>

<label class="f"><span class="lb">Nom</span><input type="text" bind:value={f.n} /></label>
<div class="two">
	{#if p}
		<label class="f"
			><span class="lb">Univers</span>
			<select value={p.device_id} onchange={(e) => patch.move(f, Number(e.currentTarget.value))}>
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
			bind:value={() => f.ad, (v) => (f.ad = cl(Math.round(v || 1), 1, 512))}
		/></label
	>
</div>
{#if f.fixture_id == null}
	<button class="btn btn-secondary wide" onclick={() => patch.adopt([f])}>Mettre au patch</button>
{/if}
<div class="two">
	{#if f.t != 'led'}
		<label class="f"
			><span class="lb">Gélatine</span>
			<select bind:value={f.g}>
				{#each GELS as [k, n] (k)}<option value={k}>{k ? 'L ' + k : n}</option>{/each}
			</select></label
		>
	{/if}
	<label class="f"
		><span class="lb">Ouverture (°)</span>
		<input
			type="number"
			min={T[f.t].a[0]}
			max={T[f.t].a[1]}
			bind:value={() => f.a, (v) => (f.a = cl(Number(v) || 0, ...T[f.t].a))}
		/></label
	>
</div>
<Xyz label="Accroche (m)" o={f} keys={['x', 'y', 'z']} />
<Xyz label="Visée (m)" o={f} keys={['tx', 'ty', 'tz']} />

<div class="sep"></div>
<div class="sect">Dans <b>{cueLabel(ed.P, c)}</b></div>
<Slider
	label="Niveau"
	bind:value={() => c.lv[f.id] || 0, (v) => (c.lv[f.id] = v)}
	min={0}
	max={100}
	unit=" %"
/>
{#if f.t == 'led'}
	<label class="f"
		><span class="lb">Couleur</span>
		<input
			type="color"
			bind:value={() => c.co[f.id] || '#ffffff', (v) => (c.co[f.id] = v)}
		/></label
	>
{/if}

<details class="more">
	<summary>Appareil</summary>
	<label class="f"
		><span class="lb">Type</span>
		<select value={f.t} onchange={(e) => setKind(e.currentTarget.value as FixtureKind)}>
			{#each Object.entries(T) as [k, t] (k)}<option value={k}>{t.n}</option>{/each}
		</select></label
	>
	{#if f.t == 'pc' || f.t == 'dec'}
		<Slider label="Netteté" bind:value={f.net} min={0} max={100} unit=" %" />
	{/if}
	{#if f.t == 'dec'}
		{#each KNIVES as k, i (k)}
			<Slider label={k} bind:value={f.c[i]} min={0} max={95} unit=" %" />
		{/each}
	{/if}
	{#if f.t == 'dec' || f.t == 'par'}
		<Slider label="Rotation" bind:value={f.rot} min={-90} max={90} unit="°" />
	{/if}
</details>

<div class="actions">
	<button
		class="btn btn-secondary"
		aria-pressed={ed.solo === f.id}
		onclick={() => (ed.solo = ed.solo === f.id ? null : f.id)}>Solo</button
	>
	<button class="btn btn-secondary" onclick={mirror}>Miroir</button>
	<button class="btn btn-danger" onclick={remove}>Supprimer</button>
</div>

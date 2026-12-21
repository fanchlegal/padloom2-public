<script lang="ts">
	// L'inspecteur d'une mémoire (un « tableau » du fichier) : nom, intention, fondu, exposition,
	// variantes (★ la gardée, celle qui se joue), niveaux, image de référence, place dans la
	// suite. La mémoire padloom2 de la variante gardée porte les mêmes niveaux (`patch`).
	import { simuApi } from '../api';
	import { gel } from '../engine/catalog';
	import Compare from './Compare.svelte';
	import { clone, cueId, groups, keep, type Editor } from './editor.svelte';
	import { copyCue } from './cues';
	import { sheet, slug, toBlob } from './exports';
	import type { Patch } from './patch.svelte';
	import { scaleAll } from './scenes';
	import type { Cue } from '../engine/types';

	let {
		ed,
		patch,
		shoot
	}: {
		ed: Editor;
		patch: Patch;
		/** Image d'une mémoire au cadrage enregistré ; `onp` reçoit l'avancement (0-1). */
		shoot: (c: Cue, onp: (p: number) => void) => Promise<HTMLImageElement>;
	} = $props();
	const c = $derived(ed.C);
	const all = $derived(groups(ed.P));
	const mine = $derived(all.find((g) => g.includes(c))!);
	const at = (q: Cue) => ed.P.cues.indexOf(q);

	/** Copie de la mémoire sous la lettre suivante, en brouillon. */
	function variant() {
		const n = clone(c),
			used = mine.map((q) => q.v);
		let v = 'A';
		while (used.includes(v)) v = String.fromCharCode(v.charCodeAt(0) + 1);
		Object.assign(n, { v, id: cueId(ed.P), de: c.de ?? c.id, br: true });
		delete n.scene_id; // la mémoire padloom2 reste à la gardée
		delete n.sm;
		const i = at(mine[mine.length - 1]) + 1;
		ed.P.cues.splice(i, 0, n);
		ed.cur = i;
	}

	/** Une mémoire de plus, copie complète de celle-ci, juste après elle ; jouée. */
	function duplicate() {
		const i = at(mine[mine.length - 1]) + 1;
		ed.P.cues.splice(i, 0, copyCue(c, cueId(ed.P), c.n + ' (copie)'));
		ed.cur = i;
	}

	/** La mémoire (toutes ses variantes) passe avant ou après sa voisine. */
	function move(d: -1 | 1) {
		const gs = all.slice(),
			i = gs.indexOf(mine),
			j = i + d,
			id = c.id;
		if (j < 0 || j >= gs.length) return;
		[gs[i], gs[j]] = [gs[j], gs[i]];
		const ids = gs.flat().map((q) => q.id);
		ed.P.cues.sort((a, b) => ids.indexOf(a.id) - ids.indexOf(b.id));
		ed.cur = ed.P.cues.findIndex((q) => q.id === id);
	}

	/** Supprime la variante choisie (la mémoire garde une variante jouée), ou la mémoire. */
	function remove() {
		const others = mine.filter((q) => q !== c);
		if (!c.br && others.length) keep(ed.P, others[0]);
		ed.P.cues.splice(ed.cur, 1);
		ed.cur = Math.min(ed.cur, ed.P.cues.length - 1);
	}

	function recreate() {
		delete c.sm;
		ed.commit();
		patch.sync();
	}

	// ---------- Niveaux ----------
	const levels = (gi: number) => {
		const g = ed.P.gu[gi],
			l = c.g[g.id]?.l ?? [];
		return Array.from({ length: g.nb }, (_, i) => l[i] || 0);
	};
	/** Les niveaux au début du glissé, pour que passer par 0 ne perde pas les écarts. */
	let base: { gi: number; l: number[] } | null = null;
	function setAll(gi: number, v: number) {
		if (base?.gi !== gi) base = { gi, l: levels(gi) };
		(c.g[ed.P.gu[gi].id] ??= { l: [] }).l = scaleAll(base.l, v);
	}

	// ---------- Image de référence ----------
	let refs = $state<Record<string, string>>({});
	let progress = $state<number | null>(null);
	let error = $state('');
	const ref = $derived(refs[c.id]);

	$effect(() => {
		loadRefs(ed.pid);
	});
	async function loadRefs(pid: number) {
		if (!pid) return;
		try {
			refs = await simuApi.references(pid);
		} catch (e) {
			error = (e as Error).message;
		}
	}

	let cmp = $state<HTMLDialogElement>();
	let opened = $state(0);

	/** Calcule l'image de la mémoire (au cadrage enregistré) et la garde comme sa référence. */
	async function keepRef() {
		if (progress !== null) return;
		const cue = c;
		progress = 0;
		error = '';
		try {
			await ed.flush(); // l'image est rattachée à une version : l'état doit être enregistré
			if (ed.save === 'erreur') throw new Error(ed.saveError);
			await document.fonts?.ready;
			const k = sheet(ed.P, await shoot(cue, (q) => (progress = q)), cue);
			const blob = await toBlob(k, 'image/jpeg', 0.9);
			await simuApi.saveRender(ed.pid, slug(cue.n + '-' + cue.v) + '-reference.jpg', blob, cue.id);
			await loadRefs(ed.pid);
		} catch (e) {
			error = (e as Error).message;
		} finally {
			progress = null;
		}
	}
</script>

<h4>{c.n}</h4>
<div class="sub">
	Mémoire {all.indexOf(mine) + 1}{#if mine.length > 1}&nbsp;· variante {c.v}{/if}
	{#if c.br}<span class="pill pill-muted">brouillon</span>{/if}
</div>

<label class="f"
	><span class="lb">Nom</span><input
		type="text"
		value={c.n}
		oninput={(e) => {
			for (const q of mine) q.n = e.currentTarget.value;
		}}
	/></label
>
<label class="f"
	><span class="lb">Intention</span><textarea rows="3" bind:value={c.txt}></textarea></label
>
<div class="two">
	<label class="f"
		><span class="lb">Fondu (s)</span><input
			type="number"
			min="0"
			max="30"
			step="0.5"
			bind:value={c.fd}
		/></label
	>
	<label class="f"
		><span class="lb">Exposition</span><input
			type="number"
			min="-2"
			max="4"
			step="0.1"
			bind:value={c.ev}
		/></label
	>
</div>

<div class="f">
	<span class="lb">Variantes</span>
	<div class="var">
		{#each mine as q (q.id)}
			<button class:br={q.br} aria-pressed={q === c} onclick={() => ed.go(at(q))}
				>{q.v}{q.br ? '' : ' ★'}</button
			>
		{/each}
		<button class="add" aria-label="Nouvelle variante" onclick={variant}>+</button>
		{#if c.br}
			<button class="add" onclick={() => keep(ed.P, c)}>☆ Garder</button>
		{/if}
	</div>
</div>
{#if c.sm}
	<button class="btn btn-secondary wide" onclick={recreate}>Recréer la mémoire</button>
{/if}

<div class="sep"></div>
<span class="lb">Niveaux</span>
<div class="levels">
	{#each ed.P.fx as f (f.id)}
		{@const l = c.lv[f.id] || 0}
		<label class="lv">
			<i style:background={f.t == 'led' ? c.co[f.id] || '#ffffff' : gel(f.g)[2]}></i>
			<span class="nm">{f.id} {f.n}</span>
			<input
				type="range"
				min="0"
				max="100"
				aria-label="Niveau {f.n}"
				bind:value={() => l, (v) => (c.lv[f.id] = v)}
			/>
			<output>{Math.round(l)}</output>
		</label>
	{/each}
	{#each ed.P.gu as g, gi (g.id)}
		{@const l = Math.max(0, ...levels(gi))}
		<label class="lv">
			<i style:background={g.c[0]}></i>
			<span class="nm">G{gi + 1} {g.n}</span>
			<input
				type="range"
				min="0"
				max="100"
				aria-label="Niveau {g.n}"
				bind:value={() => l, (v) => setAll(gi, v)}
				onchange={() => (base = null)}
			/>
			<output>{Math.round(l)}</output>
		</label>
	{/each}
</div>

<div class="sep"></div>
{#if ref}
	<a class="ref" href={simuApi.renderUrl(ed.pid, ref)} target="_blank" rel="noopener"
		><img src={simuApi.renderUrl(ed.pid, ref)} alt="Référence de {c.n}" /></a
	>
{/if}
<button class="btn btn-secondary wide" disabled={progress !== null} onclick={keepRef}
	>{progress === null
		? ref
			? 'Remplacer l’image de référence'
			: 'Garder l’image de référence'
		: `Calcul… ${Math.round(progress * 100)} %`}</button
>
<button
	class="btn btn-secondary wide"
	onclick={() => {
		opened++;
		cmp?.showModal();
	}}>Comparer…</button
>
{#if error}<p class="err" role="alert">{error}</p>{/if}

<dialog
	bind:this={cmp}
	class="cmpd"
	onclick={(e) => {
		if (e.target === cmp) cmp?.close();
	}}
>
	<div class="head">
		<h3>Comparer</h3>
		<button class="icon-btn" aria-label="Fermer" onclick={() => cmp?.close()}>×</button>
	</div>
	{#key opened}<Compare {ed} {shoot} onchoose={() => cmp?.close()} />{/key}
</dialog>

<div class="actions">
	<button class="btn btn-secondary" disabled={all[0] === mine} onclick={() => move(-1)}>←</button>
	<button class="btn btn-secondary" disabled={all[all.length - 1] === mine} onclick={() => move(1)}
		>→</button
	>
	<button class="btn btn-secondary" onclick={duplicate}>Dupliquer</button>
	<button class="btn btn-danger" disabled={ed.P.cues.length < 2} onclick={remove}
		>{mine.length > 1 ? `Supprimer ${c.v}` : 'Supprimer'}</button
	>
</div>

<style>
	.var {
		display: flex;
		flex-wrap: wrap;
		gap: 6px;
	}
	.var button {
		min-width: 38px;
		padding: 5px 10px;
		border-radius: 8px;
		border: 1px solid var(--border-visible);
		background: transparent;
		color: var(--text-primary);
		font-size: 13px;
	}
	.var button[aria-pressed='true'] {
		border-color: var(--accent);
		background: var(--accent-soft);
	}
	.var .br,
	.var .add {
		border-style: dashed;
		color: var(--text-secondary);
	}
	.levels {
		margin-top: 6px;
	}
	.lv {
		display: grid;
		grid-template-columns: 10px minmax(0, 1fr) 64px 26px;
		align-items: center;
		gap: 8px;
		padding: 3px 0;
		font-size: 13px;
	}
	.lv i {
		width: 10px;
		height: 10px;
		border-radius: 50%;
	}
	.nm {
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}
	.lv output {
		text-align: right;
		font-family: var(--font-mono);
		font-size: 12px;
		color: var(--text-secondary);
	}
	.ref img {
		display: block;
		width: 100%;
		border-radius: 8px;
		margin-bottom: 8px;
	}
	.err {
		font-size: 12px;
		color: var(--red);
	}
	.cmpd {
		width: min(860px, 94vw);
		max-height: 90vh;
		overflow: auto;
		padding: 20px;
		border-radius: 12px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-1);
		color: var(--text-primary);
	}
	.cmpd::backdrop {
		background: rgba(0, 0, 0, 0.6);
	}
	.head {
		display: flex;
		align-items: center;
		justify-content: space-between;
		margin-bottom: 12px;
	}
	h3 {
		margin: 0;
		font-size: 15px;
	}
	.icon-btn {
		background: none;
		border: none;
		color: var(--text-secondary);
		font-size: 18px;
		cursor: pointer;
	}
</style>

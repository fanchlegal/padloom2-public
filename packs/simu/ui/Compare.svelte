<script lang="ts">
	// « Comparer », dans la fiche d’une mémoire : deux mémoires (ou deux variantes) côte à côte, au
	// cadrage enregistré, pour que le metteur en scène choisisse. Chaque côté n'est qu'une image calculée par `shoot` :
	// l'image de référence d'un tableau (celle de la salle précédente, SIMU-07) y prend place
	// telle quelle, sous la valeur `ref:<id du tableau>`.
	// ponytail: images figées plutôt que deux moteurs vivants ; calculées au clic (64 images
	// chacune, l'image principale attend), cache vidé à chaque ouverture de Comparer.
	import { onMount } from 'svelte';
	import { simuApi } from '../api';
	import type { Cue } from '../engine/types';
	import { cueLabel, type Editor } from './editor.svelte';

	let {
		ed,
		shoot,
		onchoose
	}: {
		ed: Editor;
		shoot: (c: Cue, onp: (p: number) => void) => Promise<HTMLImageElement>;
		onchoose?: () => void;
	} = $props();

	let ids = $state(['', '']);
	let shown = $state(false);
	let src = $state(['', '']);
	let progress = $state(0);
	let error = $state('');
	/** Image de référence de chaque tableau qui en a une (fichier). */
	let refs = $state<Record<string, string>>({});
	const cache = new Map<string, string>();

	const REF = 'ref:';
	const cue = (id: string) => ed.P.cues.find((q) => q.id === id.replace(REF, ''))!;
	const label = (id: string) =>
		(id.startsWith(REF) ? 'Image de référence · ' : '') + cueLabel(ed.P, cue(id));

	onMount(async () => {
		const c = ed.C,
			root = c.de ?? c.id;
		refs = await simuApi.references(ed.pid).catch(() => ({}));
		// En face : son image de référence (la salle précédente), sinon une autre variante du
		// même tableau, sinon le tableau suivant.
		const other = refs[c.id]
			? REF + c.id
			: (
					ed.P.cues.find((q) => q !== c && (q.de ?? q.id) === root) ??
					ed.P.cues[(ed.cur + 1) % ed.P.cues.length]
				).id;
		ids = [c.id, other];
	});

	function compare() {
		shown = true;
		error = '';
		show(0);
		show(1);
	}

	async function show(k: number) {
		if (!shown) return;
		const id = ids[k];
		src[k] = '';
		try {
			if (id.startsWith(REF)) cache.set(id, simuApi.renderUrl(ed.pid, refs[cue(id).id]));
			if (!cache.has(id)) cache.set(id, (await shoot(cue(id), (p) => (progress = p))).src);
			if (ids[k] === id) src[k] = cache.get(id)!;
		} catch (e) {
			error = 'Le calcul a échoué : ' + (e as Error).message;
		}
	}

	/** Afficher celle-ci : cette mémoire devient la mémoire choisie, en Vue 3D. */
	function choose(id: string) {
		ed.go(ed.P.cues.indexOf(cue(id)));
		ed.setView(false);
		onchoose?.();
	}
</script>

{#if error}<p class="err" role="alert">{error}</p>{/if}
<div class="cmp">
	{#each [0, 1] as k (k)}
		<figure>
			<select
				aria-label={k ? 'Deuxième mémoire' : 'Première mémoire'}
				bind:value={ids[k]}
				onchange={() => show(k)}
			>
				{#each ed.P.cues as c (c.id)}<option value={c.id}>{cueLabel(ed.P, c)}</option>{/each}
				{#each ed.P.cues.filter((c) => refs[c.id]) as c (c.id)}<option value={REF + c.id}
						>{label(REF + c.id)}</option
					>{/each}
			</select>
			{#if src[k]}
				<img src={src[k]} alt={label(ids[k])} />
			{:else if shown}
				<div class="wait" role="status">{Math.round(progress * 100)} %</div>
			{/if}
			{#if shown && ids[k]}
				<button class="btn btn-secondary" onclick={() => choose(ids[k])}>Afficher celle-ci</button>
			{/if}
		</figure>
	{/each}
</div>
{#if !shown}<button class="btn btn-secondary go" onclick={compare}>Comparer</button>{/if}

<style>
	.cmp {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 12px;
	}
	figure {
		margin: 0;
	}
	select {
		width: 100%;
		margin-bottom: 6px;
		padding: 7px 10px;
		border-radius: 8px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-2);
		color: var(--text-primary);
		font: inherit;
	}
	img,
	.wait {
		width: 100%;
		display: block;
		margin: 0 0 6px;
		border-radius: 8px;
	}
	.wait {
		aspect-ratio: 16 / 9;
		display: grid;
		place-items: center;
		background: var(--surface-2);
		color: var(--text-hint);
		font-family: var(--font-mono);
	}
	.go {
		margin: 4px 0 18px;
	}
	.err {
		font-size: 12px;
		color: var(--red);
	}
</style>

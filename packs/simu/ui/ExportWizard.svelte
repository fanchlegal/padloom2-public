<script lang="ts">
	// « Exporter… » : un assistant en trois étapes — quoi, quelles mémoires, point de vue — puis
	// le téléchargement. Le spectacle à emporter saute les deux dernières, les niveaux DMX la
	// dernière. Le point de vue choisi devient le cadrage enregistré du spectacle (celui des
	// images de référence), et la prochaine ouverture le propose d'abord.
	import { simuApi } from '../api';
	import type { Camera, Cue } from '../engine/types';
	import { cueLabel, groups, type Editor } from './editor.svelte';
	import { dmx, give, pdf, sheet, showFile, slug, toBlob } from './exports';

	type Shoot = (
		c: Cue,
		onp: (p: number) => void,
		cam?: Camera,
		W?: number,
		N?: number
	) => Promise<HTMLImageElement>;
	let { ed, shoot }: { ed: Editor; shoot: Shoot } = $props();

	const WHAT = [
		['pdf', 'Dossier PDF', 'Une page par mémoire, avec son intention.'],
		['img', 'Images', 'Une image par mémoire.'],
		['show', 'Le spectacle', 'Un fichier .json à rouvrir ailleurs.'],
		['dmx', 'Niveaux DMX', 'Les niveaux de chaque mémoire, pour une autre console.']
	] as const;
	type What = (typeof WHAT)[number][0];

	const VIEWS: [string, Camera][] = [
		['Salle', { az: 0, el: 1, d: 11.2, ty: 1.95 }],
		['Côté jardin', { az: -32, el: 4, d: 11, ty: 1.8 }],
		['Plongée', { az: 0, el: 24, d: 11, ty: 1.2 }]
	];
	const same = (a: Camera, b: Camera) => JSON.stringify(a) === JSON.stringify(b);

	let dialog = $state<HTMLDialogElement>();
	let step = $state(1);
	let what = $state<What>('pdf');
	let picked = $state<string[]>([]);
	/** Les points de vue : les trois de la maquette, puis le cadrage de la Vue 3D. */
	let views = $state<[string, Camera][]>([]);
	let view = $state(0);
	let preview = $state('');
	let progress = $state<number | null>(null);
	let out = $state<{ files: [string, Blob][]; previews: string[] } | null>(null);
	let error = $state('');

	const list = $derived(groups(ed.P).flatMap((g, i) => g.map((c) => ({ c, n: i + 1 }))));
	const last = $derived(what === 'show' ? 1 : what === 'dmx' ? 2 : 3);
	const chosen = () => list.map((l) => l.c).filter((c) => picked.includes(c.id));

	export function open() {
		step = 1;
		out = null;
		error = '';
		progress = null;
		picked = ed.P.cues.filter((c) => !c.br).map((c) => c.id);
		views = [...VIEWS, ['Cadrage actuel', { ...ed.V }]];
		const k = views.findIndex(([, v]) => same(v, ed.P.cam));
		view = k < 0 ? views.length - 1 : k;
		dialog?.showModal();
	}

	/** Aperçu du point de vue, sur la première mémoire choisie (vite fait : 16 images). */
	let asked = 0;
	async function look() {
		const n = ++asked,
			c = chosen()[0] ?? ed.C;
		preview = '';
		try {
			const im = await shoot(c, () => {}, views[view][1], 640, 16);
			if (n === asked) preview = im.src;
		} catch (e) {
			error = (e as Error).message;
		}
	}

	const json = (o: unknown) => new Blob([JSON.stringify(o, null, 1)], { type: 'application/json' });

	function next() {
		if (step < last) {
			step++;
			if (step === 3) look();
		} else run();
	}

	async function run() {
		error = '';
		if (what === 'show' || what === 'dmx') {
			try {
				if (what === 'show') give(slug(ed.P.nom) + '.json', json(await showFile(ed.pid, ed.P)));
				else give(slug(ed.P.nom) + '-dmx.json', json(dmx(ed.P, chosen())));
				dialog?.close();
			} catch (e) {
				error = (e as Error).message;
			}
			return;
		}
		const cues = chosen(),
			cam = views[view][1];
		progress = 0;
		try {
			// Le point de vue devient le cadrage enregistré ; l'image est rattachée à une version :
			// l'état doit d'abord être enregistré.
			if (!same(ed.P.cam, cam)) ed.P.cam = { ...cam };
			await ed.flush();
			if (ed.save === 'erreur') throw new Error(ed.saveError);
			await document.fonts?.ready;
			const sheets: HTMLCanvasElement[] = [];
			for (const [i, c] of cues.entries())
				sheets.push(sheet(ed.P, await shoot(c, (q) => (progress = (i + q) / cues.length), cam), c));
			const files: [string, Blob][] = [];
			if (what === 'pdf') {
				const js: Uint8Array[] = [];
				for (const k of sheets)
					js.push(new Uint8Array(await (await toBlob(k, 'image/jpeg', 0.93)).arrayBuffer()));
				files.push([slug(ed.P.nom) + '.pdf', pdf(js)]);
			} else
				for (const [i, k] of sheets.entries())
					files.push([slug(cues[i].n + '-' + cues[i].v) + '.png', await toBlob(k, 'image/png')]);
			for (const [name, blob] of files) await simuApi.saveRender(ed.pid, name, blob);
			out = { files, previews: sheets.map((k) => k.toDataURL('image/jpeg', 0.6)) };
		} catch (e) {
			error = (e as Error).message;
		} finally {
			progress = null;
		}
	}
</script>

<dialog
	bind:this={dialog}
	class="wizard"
	onclick={(e) => {
		if (e.target === dialog && progress === null) dialog?.close();
	}}
>
	<div class="head">
		<h3>Exporter</h3>
		<button class="icon-btn" aria-label="Fermer" onclick={() => dialog?.close()}>×</button>
	</div>

	{#if out}
		<div class="done">
			<button class="btn btn-primary" onclick={() => out!.files.forEach(([n, b]) => give(n, b))}
				>{what === 'pdf' ? 'Télécharger le PDF' : `Télécharger ${out.files.length} images`}</button
			>
		</div>
		<div class="thumbs">
			{#each out.previews as src, i (i)}<img {src} alt="Planche {i + 1}" />{/each}
		</div>
	{:else if progress !== null}
		<div class="bar"><i style:width="{progress * 100}%"></i></div>
		<p class="pct">{Math.round(progress * 100)} %</p>
	{:else}
		<ol class="steps">
			{#each ['Quoi', 'Quelles mémoires', 'Cadrage'].slice(0, last) as s, i (s)}
				<li class:on={i < step}>{i + 1} · {s}</li>
			{/each}
		</ol>

		{#if step === 1}
			<div class="cards">
				{#each WHAT as [k, t, d] (k)}
					<button class="card" aria-pressed={what === k} onclick={() => (what = k)}>
						<b>{t}</b><span>{d}</span>
					</button>
				{/each}
			</div>
		{:else if step === 2}
			<div class="cues">
				{#each list as { c, n } (c.id)}
					<label class="check" class:br={c.br}>
						<input type="checkbox" value={c.id} bind:group={picked} />
						{n} · {cueLabel(ed.P, c)}{#if c.br}&nbsp;— brouillon{/if}
					</label>
				{/each}
			</div>
		{:else}
			<div class="views" role="group" aria-label="Point de vue">
				{#each views as [n], i (n)}
					<button
						class="btn btn-secondary"
						aria-pressed={view === i}
						onclick={() => {
							view = i;
							look();
						}}>{n}</button
					>
				{/each}
			</div>
			<div class="pv">
				{#if preview}<img src={preview} alt="Aperçu" />{/if}
			</div>
		{/if}

		<div class="foot">
			{#if step > 1}
				<button class="btn btn-secondary" onclick={() => step--}>← Retour</button>
			{/if}
			<span class="grow"></span>
			<button
				class="btn btn-primary"
				disabled={step >= 2 && what !== 'show' && picked.length === 0}
				onclick={next}>{step < last ? 'Suivant →' : 'Exporter'}</button
			>
		</div>
	{/if}
	{#if error}<p class="err" role="alert">{error}</p>{/if}
</dialog>

<style>
	.wizard {
		width: min(600px, 94vw);
		max-height: 90vh;
		overflow: auto;
		padding: 24px;
		border-radius: 16px;
		border: 1px solid var(--border-visible);
		background: var(--surface-1);
		color: var(--text-primary);
		box-shadow: var(--shadow-card);
	}
	.wizard::backdrop {
		background: rgba(10, 9, 14, 0.66);
	}
	.head {
		display: flex;
		align-items: center;
		justify-content: space-between;
		margin-bottom: 14px;
	}
	h3 {
		margin: 0;
		font-family: var(--font-display);
		font-size: 22px;
		font-weight: 800;
	}
	.icon-btn {
		background: none;
		border: none;
		color: var(--text-secondary);
		font-size: 20px;
		cursor: pointer;
	}
	.steps {
		display: flex;
		gap: 8px;
		list-style: none;
		margin: 0 0 18px;
		padding: 0;
	}
	.steps li {
		flex: 1;
		padding-top: 8px;
		border-top: 3px solid var(--surface-3);
		font-size: 12px;
		color: var(--text-hint);
	}
	.steps li.on {
		border-color: var(--accent);
		color: var(--text-primary);
	}
	.cards {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 10px;
	}
	.card {
		display: flex;
		flex-direction: column;
		gap: 4px;
		padding: 14px;
		border-radius: 10px;
		border: 1px solid var(--border-visible);
		background: transparent;
		color: var(--text-primary);
		text-align: left;
		cursor: pointer;
	}
	.card span {
		font-size: 12px;
		color: var(--text-secondary);
	}
	.card[aria-pressed='true'] {
		border-color: var(--accent);
		background: var(--accent-soft);
	}
	.cues {
		display: flex;
		flex-direction: column;
		gap: 10px;
	}
	.check {
		display: flex;
		align-items: center;
		gap: 10px;
		font-size: 14px;
	}
	.check input {
		accent-color: var(--accent);
		width: 16px;
		height: 16px;
	}
	.check.br {
		color: var(--text-secondary);
	}
	.views {
		display: flex;
		flex-wrap: wrap;
		gap: 6px;
		margin-bottom: 12px;
	}
	.views .btn[aria-pressed='true'] {
		border-color: var(--accent);
		background: var(--accent-soft);
	}
	.pv {
		aspect-ratio: 16 / 9;
		border-radius: 10px;
		background: var(--surface-2);
		overflow: hidden;
	}
	.pv img,
	.thumbs img {
		width: 100%;
		display: block;
	}
	.foot {
		display: flex;
		gap: 8px;
		margin-top: 20px;
	}
	.grow {
		flex: 1;
	}
	.bar {
		height: 6px;
		border-radius: 3px;
		background: var(--surface-3);
		overflow: hidden;
	}
	.bar i {
		display: block;
		height: 100%;
		background: var(--accent);
	}
	.pct {
		font-family: var(--font-mono);
		color: var(--text-secondary);
	}
	.done {
		margin-bottom: 14px;
	}
	.thumbs {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 8px;
	}
	.thumbs img {
		border-radius: 6px;
	}
	.err {
		font-size: 12px;
		color: var(--red);
	}
</style>

<script lang="ts">
	import type { PageProps } from '$lib/pages/registry';
	import { onMount } from 'svelte';
	import { projectStore } from '$lib/project-store.svelte';
	import { simuApi } from '../../api';
	import type { Renderer } from '../../engine/renderer';
	import type { Camera, Cue } from '../../engine/types';
	import CueInspector from '../../ui/CueInspector.svelte';
	import { Feed, playing } from '../../ui/direct.svelte';
	import { clone, Editor } from '../../ui/editor.svelte';
	import ExportWizard from '../../ui/ExportWizard.svelte';
	import FixtureInspector from '../../ui/FixtureInspector.svelte';
	import GarlandInspector from '../../ui/GarlandInspector.svelte';
	import ItemInspector from '../../ui/ItemInspector.svelte';
	import Memories from '../../ui/Memories.svelte';
	import Palette from '../../ui/Palette.svelte';
	import { width } from '../../ui/patch';
	import { Patch } from '../../ui/patch.svelte';
	import RoomMenu from '../../ui/RoomMenu.svelte';
	import StageInspector from '../../ui/StageInspector.svelte';
	import Versions from '../../ui/Versions.svelte';
	import View from '../../ui/View.svelte';

	let {}: PageProps = $props();

	// L'éditeur du simulateur, bâti comme l'éditeur de vues : la barre, la palette à gauche, le
	// plan (ou la Vue 3D) au centre avec la rangée des mémoires, l'inspecteur à droite quand
	// quelque chose est choisi. Un projet padloom2 est un spectacle : la page ouvre celui du
	// projet choisi en haut, et l'enregistre tout seul.

	const ed = new Editor();
	// Le patch du projet dont le spectacle est ouvert (pas celui qu'on vient de choisir en haut,
	// tant que son spectacle n'est pas chargé).
	const patch = new Patch(ed, () => ed.pid || null);
	onMount(() => patch.start());
	// Ce que padloom2 envoie aux projecteurs (Art-Net en boucle locale) : l'éditeur ne le montre
	// pas (c'est la page de régie, Direct ↗), il sait seulement le garder comme mémoire.
	const feed = new Feed();
	onMount(() => feed.start());
	let renderer = $state<Renderer | null>(null);
	let error = $state<string | null>(null);
	let busy = $state('');
	let exporter = $state<ExportWizard>();
	let versions = $state<Versions>();

	/** Ce que montre l'inspecteur quand aucun objet n'est choisi : la mémoire, le plateau. */
	let side = $state<'cue' | 'stage' | null>(null);
	$effect(() => {
		if (ed.held) side = null;
	});
	const gi = $derived(ed.held?.[0] == 'g' ? ed.sG : -1);
	const item = $derived(ed.P?.it.find((i) => i.id === ed.sI));

	async function openShow(pid: number) {
		try {
			await ed.flush();
			ed.open(pid, await simuApi.readShow(pid));
			// Tout de suite : à la première lecture le projet fait foi, et une retouche faite avant
			// elle serait perdue.
			void patch.sync();
			side = null;
			error = null;
		} catch (e) {
			error = (e as Error).message;
		}
	}

	$effect(() => {
		const pid = projectStore.currentProjectId;
		if (pid && pid !== ed.pid) openShow(pid);
	});

	onMount(() => {
		const exit = () => ed.flushOnExit();
		window.addEventListener('pagehide', exit);
		return () => {
			window.removeEventListener('pagehide', exit);
			ed.flush();
		};
	});

	// Un seul moteur : les images (export, comparer, référence) se calculent l'une après l'autre.
	let shots = Promise.resolve();

	/** Image d'une mémoire vue de `cam` (le cadrage enregistré par défaut), `N` images moyennées. */
	function shoot(
		c: Cue,
		onp: (p: number) => void,
		cam?: Camera,
		W = 1920,
		N = 64
	): Promise<HTMLImageElement> {
		const r = shots.then(async () => {
			if (!renderer) throw new Error('La 3D n’est pas disponible sur ce navigateur.');
			const im = new Image();
			im.src = await renderer.shot(c, W, N, onp, cam);
			await im.decode();
			return im;
		});
		shots = r.then(
			() => {},
			() => {}
		);
		return r;
	}

	/** Les niveaux reçus deviennent une mémoire neuve, jouée. */
	function record() {
		if (!patch.fixtures) return;
		const n = clone(playing(ed.P, ed.C, patch.fixtures, patch.devices, feed.frames));
		let k = ed.P.cues.length + 1;
		while (ed.P.cues.some((q) => q.id === 't' + k)) k++;
		Object.assign(n, {
			id: 't' + k,
			de: null,
			n: 'Direct ' + new Date().toLocaleTimeString('fr-FR'),
			v: 'A',
			txt: ''
		});
		for (const f of ['br', 'scene_id', 'sm'] as const) delete n[f];
		ed.P.cues.push(n);
		ed.go(ed.P.cues.length - 1);
		ed.commit();
	}

	// Une étape d'annulation par geste fini : saisie validée, glissé relâché, bouton.
	const settle = () => setTimeout(() => ed.commit());

	function keys(e: KeyboardEvent) {
		if (!(e.metaKey || e.ctrlKey) || e.key.toLowerCase() !== 'z') return;
		const t = e.target as HTMLElement;
		if (t.matches?.('input[type=text], textarea')) return;
		e.preventDefault();
		if (e.shiftKey) ed.redo();
		else ed.undo();
	}

	/** Deux appareils qui se partagent un circuit : pour chacun (`f7`, `gA`), les noms des autres.
	 * Une pastille le dit sur le plan et dans l'inspecteur. */
	const clash = $derived.by(() => {
		const out = new Map<string, string[]>();
		if (!ed.P) return out;
		const used = new Map<number, [string, string]>();
		const add = (k: string, n: string) => {
			const l = out.get(k) ?? [];
			if (!l.includes(n)) out.set(k, [...l, n]);
		};
		const take = (a: number, n: number, key: string, who: string) => {
			for (let i = 0; i < n; i++) {
				const o = used.get(a + i);
				if (o && o[0] !== key) {
					add(key, o[1]);
					add(o[0], who);
				}
				used.set(a + i, [key, who]);
			}
		};
		// Par les rôles de la fixture quand il y en a une (un autre mode DMX), sinon par défaut.
		const n = (f: Parameters<typeof width>[0]) => {
			const p = patch.byId(f.fixture_id);
			return p ? Math.max(0, ...Object.values(p.roles)) + 1 : width(f);
		};
		for (const f of ed.P.fx) take(f.ad, n(f), 'f' + f.id, `${f.id}. ${f.n}`);
		for (const g of ed.P.gu) take(g.ad, n(g), 'g' + g.id, g.n);
		return out;
	});
</script>

<svelte:window onkeydown={keys} />

<div class="simu" onchange={settle} onpointerup={settle} onclick={settle} role="presentation">
	<header>
		<a class="back" href="/">← Construire</a>
		<span class="name">Simulateur</span>
		<div class="seg" role="group" aria-label="Affichage">
			<button aria-pressed={ed.plan} onclick={() => ed.setView(true)}>Plan</button>
			<button aria-pressed={!ed.plan} onclick={() => ed.setView(false)}>Vue 3D</button>
		</div>
		{#if ed.P}
			<RoomMenu
				{ed}
				{patch}
				{shoot}
				onstage={() => {
					ed.clearSelection();
					side = 'stage';
				}}
				onbusy={(w) => (busy = w)}
				onerror={(m) => (error = m)}
			/>
		{/if}
		<span class="grow"></span>
		<button class="btn btn-secondary" disabled={!ed.canUndo} title="⌘Z" onclick={() => ed.undo()}
			>↶ Annuler</button
		>
		<button class="btn btn-secondary" disabled={!ed.canRedo} title="⇧⌘Z" onclick={() => ed.redo()}
			>↷ Rétablir</button
		>
		<button class="btn btn-secondary" disabled={!ed.P} onclick={() => versions?.open()}
			>Versions</button
		>
		<button class="btn btn-secondary" disabled={!ed.P} onclick={() => exporter?.open()}
			>Exporter…</button
		>
		<a class="btn btn-secondary" href="/p/simu/direct" target="_blank">Direct ↗</a>
	</header>

	{#if error || ed.save === 'erreur' || patch.error || busy}
		<div class="banners">
			{#if busy}<div class="banner warn" role="status">{busy}</div>{/if}
			{#if error}<div class="banner error" role="alert">{error}</div>{/if}
			{#if ed.save === 'erreur'}
				<div class="banner error" role="alert">Non enregistré : {ed.saveError}</div>
			{/if}
			{#if patch.error}<div class="banner error" role="alert">{patch.error}</div>{/if}
		</div>
	{/if}

	{#if ed.P}
		<div class="work">
			<Palette {ed} {patch} />
			<section class="center">
				<div class="stage">
					<View {ed} bind:renderer shared={clash} />
				</div>
				<Memories
					{ed}
					onopen={() => (side = 'cue')}
					onrecord={feed.signal && patch.fixtures ? record : null}
				/>
			</section>
			{#if ed.sF != null && ed.F}
				<aside class="insp">
					<FixtureInspector {ed} {patch} f={ed.F} shared={clash.get('f' + ed.F.id)} />
				</aside>
			{:else if item}
				<aside class="insp"><ItemInspector {ed} i={item} /></aside>
			{:else if gi >= 0 && ed.P.gu[gi]}
				<aside class="insp">
					<GarlandInspector
						{ed}
						{patch}
						g={ed.P.gu[gi]}
						{gi}
						shared={clash.get('g' + ed.P.gu[gi].id)}
					/>
				</aside>
			{:else if side == 'cue'}
				<aside class="insp"><CueInspector {ed} {patch} {shoot} /></aside>
			{:else if side == 'stage'}
				<aside class="insp"><StageInspector {ed} /></aside>
			{/if}
		</div>

		<ExportWizard bind:this={exporter} {ed} {shoot} />
		<Versions bind:this={versions} {ed} />
	{:else if !error}
		<p class="wait" role="status">Ouverture du spectacle…</p>
	{/if}
</div>

<style>
	/* La carte de l'éditeur de vues (maquette SIMU-UX). */
	.simu {
		flex: 1;
		min-height: 0;
		display: flex;
		flex-direction: column;
		margin: 22px 32px 0;
		background: var(--surface-1);
		border-radius: 14px 14px 0 0;
		overflow: hidden;
	}
	header {
		flex-shrink: 0;
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 10px;
		padding: 14px 18px;
		border-bottom: 1px solid var(--border-subtle);
	}
	.back {
		color: var(--text-secondary);
		text-decoration: none;
		font-size: 14px;
	}
	.back:hover {
		color: var(--text-primary);
	}
	.name {
		font-weight: 700;
		margin-right: 8px;
	}
	.grow {
		flex: 1;
	}
	.seg {
		display: inline-flex;
		padding: 3px;
		border-radius: 999px;
		background: var(--surface-2);
		margin-right: 6px;
	}
	.seg button {
		padding: 6px 14px;
		border: none;
		border-radius: 999px;
		background: none;
		color: var(--text-secondary);
		font-size: 14px;
	}
	.seg button[aria-pressed='true'] {
		background: var(--surface-3);
		color: var(--text-primary);
	}
	.banners {
		padding: 12px 18px 0;
	}
	.banners .banner {
		margin-bottom: 8px;
	}
	.wait {
		margin: auto;
		color: var(--text-secondary);
	}
	.work {
		flex: 1;
		display: flex;
		min-height: 0;
	}
	.center {
		flex: 1;
		min-width: 0;
		display: flex;
		flex-direction: column;
		gap: 12px;
		padding: 16px;
	}
	/* Le plus grand 16:9 qui tient dans la place laissée par la rangée des mémoires. */
	.stage {
		flex: 1;
		min-height: 240px;
		container-type: size;
		display: grid;
		place-items: center;
	}
	.stage :global(.view) {
		width: min(100cqw, 100cqh * 16 / 9);
		border-radius: 10px;
	}

	/* L'inspecteur, celui de l'éditeur de vues ; ses champs servent à tous les inspecteurs. */
	.insp {
		width: 260px;
		flex-shrink: 0;
		overflow-y: auto;
		padding: 18px 16px;
		border-left: 1px solid var(--border-subtle);
	}
	.simu :global {
		h4 {
			margin: 0 0 2px;
			font-size: 15px;
		}
		.sub {
			display: flex;
			align-items: center;
			gap: 6px;
			margin-bottom: 14px;
			font-size: 12px;
			color: var(--text-hint);
		}
		.f {
			display: block;
			margin-bottom: 12px;
			min-width: 0;
		}
		.lb {
			display: block;
			margin-bottom: 5px;
			font-size: 12px;
			color: var(--text-secondary);
		}
		/* Adresse partagée avec un autre appareil. */
		.shared {
			display: inline-block;
			width: 8px;
			height: 8px;
			margin-left: 6px;
			border-radius: 50%;
			background: var(--red);
		}
		.two {
			display: grid;
			grid-template-columns: repeat(auto-fit, minmax(0, 1fr));
			gap: 8px;
		}
		.sep {
			border-top: 1px solid var(--border-subtle);
			margin: 14px 0 12px;
		}
		.sect {
			margin-bottom: 10px;
			font-size: 12px;
			color: var(--text-secondary);
		}
		.sect b {
			color: var(--text-primary);
			font-weight: 600;
		}
		.check {
			display: flex;
			align-items: center;
			gap: 8px;
			margin-bottom: 12px;
			font-size: 13px;
		}
		.actions {
			display: flex;
			flex-wrap: wrap;
			gap: 6px;
			margin-top: 16px;
		}
		.wide {
			width: 100%;
			justify-content: center;
			margin-bottom: 10px;
		}
		.chips {
			display: flex;
			flex-wrap: wrap;
			gap: 6px;
			margin-bottom: 14px;
		}
		.more {
			margin-top: 14px;
			padding-top: 10px;
			border-top: 1px solid var(--border-subtle);
		}
		.more summary {
			margin-bottom: 10px;
			font-size: 12px;
			color: var(--text-secondary);
			cursor: pointer;
			user-select: none;
		}
		.btn[aria-pressed='true'] {
			border-color: var(--accent);
			background: var(--accent-soft);
		}
		.pill-warn {
			background: var(--orange-soft);
			color: var(--orange);
		}
		.pill-muted {
			background: var(--surface-3);
			color: var(--text-secondary);
		}
		input[type='text'],
		input[type='number'],
		select,
		textarea {
			width: 100%;
			padding: 8px 10px;
			border-radius: 8px;
			border: 1px solid var(--border-subtle);
			background: var(--surface-2);
			color: var(--text-primary);
			font: inherit;
			font-size: 14px;
		}
		textarea {
			resize: vertical;
			line-height: 1.45;
		}
		input:focus,
		select:focus,
		textarea:focus {
			outline: none;
			border-color: var(--accent);
		}
		input[type='range'] {
			width: 100%;
			margin: 0;
			accent-color: var(--accent);
		}
		input[type='color'] {
			width: 100%;
			height: 36px;
			padding: 3px;
			border-radius: 8px;
			border: 1px solid var(--border-subtle);
			background: var(--surface-2);
		}
	}
</style>

<script lang="ts">
	import type { PageProps } from '$lib/pages/registry';
	import { onMount } from 'svelte';
	import { request } from '$lib/api';
	import { projectStore } from '$lib/project-store.svelte';
	import type { Device } from '$lib/types';
	import { simuApi } from '../../api';
	import { Renderer } from '../../engine/renderer';
	import type { Project } from '../../engine/types';
	import { cueIndex, Feed, playing } from '../../ui/direct.svelte';
	import { cueKey } from '../../ui/editor.svelte';
	import type { PatchFixture } from '../../ui/patch';

	let {}: PageProps = $props();

	// La page de régie (Direct ↗) : le plateau du projet en Vue 3D, au point de vue enregistré,
	// plein écran, sans bouton ni texte. Elle montre toujours quelque chose : la mémoire choisie
	// dans l'éditeur, puis ce que joue la console dès qu'une trame arrive, et garde le dernier
	// état quand plus rien n'arrive. Les lumières viennent de la console ; la place des
	// personnages et du décor vient de la mémoire choisie dans la rangée du bas (ou par OSC
	// `/simu/tableau`). Elle ne modifie rien. Seul indice : le point en bas à gauche.
	// Plein écran du navigateur : double-clic ou touche F.

	const EVERY_MS = 2000;

	let canvas: HTMLCanvasElement;
	/** Le moteur, puis `renderer` une fois le premier spectacle chargé dedans. */
	let engine = $state.raw<Renderer | null>(null);
	let renderer = $state.raw<Renderer | null>(null);
	let P = $state.raw<Project | null>(null);
	let fixtures = $state.raw<PatchFixture[]>([]);
	let devices = $state.raw<Device[]>([]);
	let cur = $state(0);
	let read = '';

	const pid = $derived(projectStore.currentProjectId);
	const name = $derived(projectStore.projects.find((p) => p.id === pid)?.name ?? '');

	const feed = new Feed((address, args) => {
		if (address !== '/simu/tableau' || !P) return;
		const i = cueIndex(P.cues, args[0]);
		if (i >= 0) cur = i;
	});

	/** La mémoire choisie dans l'éditeur, sur ce poste. */
	function chosen() {
		if (!P || !pid) return;
		const i = P.cues.findIndex((c) => c.id === localStorage.getItem(cueKey(pid)));
		if (i >= 0) cur = i;
	}

	/** Relit le spectacle et le patch ; une erreur (serveur arrêté) garde ce qu'on a. */
	async function load() {
		const id = pid;
		if (!id || document.hidden) return;
		try {
			const [show, list, devs] = await Promise.all([
				simuApi.readShow(id),
				request<PatchFixture[]>(`/api/entities/fixture?project_id=${id}`),
				request<Device[]>(`/api/devices?project_id=${id}`)
			]);
			if (id !== pid) return;
			// Seulement s'il a changé : le réaffecter relancerait le calcul de l'image (BUG-089).
			if (JSON.stringify(list) !== JSON.stringify(fixtures)) fixtures = list;
			if (JSON.stringify(devs) !== JSON.stringify(devices)) devices = devs;
			const j = JSON.stringify(show);
			if (j === read) return;
			const first = !read;
			read = j;
			P = show;
			if (first) chosen();
			renderer?.load(show);
		} catch {
			// ponytail: silence voulu, on réessaie au tour suivant
		}
	}

	$effect(() => {
		if (!pid) return;
		read = '';
		load();
		const t = setInterval(load, EVERY_MS);
		return () => clearInterval(t);
	});

	// Ce que montre le moteur : la mémoire, avec les niveaux reçus s'il y en a.
	$effect(() => {
		const r = renderer,
			p = P,
			frames = feed.frames;
		if (!r || !p?.cues.length) return;
		const c = p.cues[Math.min(cur, p.cues.length - 1)];
		r.P = {
			...p,
			cues: [Object.keys(frames).length ? playing(p, c, fixtures, devices, frames) : c]
		};
		r.cur = 0;
		r.touch();
	});

	// Les objets importés (`.glb`) du spectacle.
	$effect(() => {
		const id = pid;
		if (renderer && P && id) renderer.need(P, (m) => simuApi.readModel(id, m)).catch(() => {}); // sans lui, le reste joue
	});

	// Le moteur dessine en 16:9 : l'image couvre l'écran, rognée sur le côté qui dépasse.
	const fit = () => renderer?.fit(Math.max(innerWidth, (innerHeight * 16) / 9));

	function fullscreen() {
		if (document.fullscreenElement) document.exitFullscreen();
		else document.documentElement.requestFullscreen().catch(() => {});
	}

	function keys(e: KeyboardEvent) {
		if (e.key.toLowerCase() === 'f' && !e.metaKey && !e.ctrlKey && !e.altKey) fullscreen();
	}

	function storage(e: StorageEvent) {
		if (pid && e.key === cueKey(pid)) chosen();
	}

	onMount(() => {
		const stop = feed.start();
		try {
			engine = new Renderer(canvas);
		} catch {
			// Sans WebGL2 : l'écran reste noir, le point dit toujours si la console parle.
		}
		return () => {
			stop();
			engine?.destroy();
			engine = renderer = null;
		};
	});

	$effect(() => {
		if (!engine || !P || renderer) return;
		engine.load(P);
		renderer = engine;
		fit();
		engine.start();
	});
</script>

<svelte:window onkeydown={keys} onresize={fit} onstorage={storage} />

<div class="direct" ondblclick={fullscreen} role="presentation">
	<canvas bind:this={canvas}></canvas>
	{#if P}
		<nav class="mems" aria-label="Mémoires" ondblclick={(e) => e.stopPropagation()}>
			{#each P.cues as c, i (c.id)}
				{#if !c.br}
					<button class="chip" aria-pressed={i === cur} onclick={() => (cur = i)}>{c.n}</button>
				{/if}
			{/each}
		</nav>
	{/if}
	<div class="badge">
		<span class="dot" class:ok={feed.signal}></span>{name}
	</div>
</div>

<style>
	.direct {
		position: fixed;
		inset: 0;
		z-index: 1000;
		background: #000;
		overflow: hidden;
	}
	canvas {
		width: 100%;
		height: 100%;
		display: block;
		object-fit: cover;
	}
	.badge {
		position: absolute;
		left: 16px;
		bottom: 14px;
		display: flex;
		align-items: center;
		gap: 8px;
		color: rgba(255, 255, 255, 0.4);
		font: 11px var(--font-mono);
		pointer-events: none;
	}
	.mems {
		position: absolute;
		left: 50%;
		bottom: 10px;
		transform: translateX(-50%);
		max-width: calc(100% - 320px);
		display: flex;
		gap: 6px;
		overflow-x: auto;
		opacity: 0.35;
		transition: opacity 0.2s;
	}
	.mems:hover {
		opacity: 1;
	}
	.chip {
		flex: none;
		padding: 6px 12px;
		border-radius: 10px;
		border: 1px solid var(--border-visible);
		background: rgba(18, 17, 24, 0.7);
		color: var(--text-primary);
		font-size: 13px;
		white-space: nowrap;
	}
	.chip[aria-pressed='true'] {
		background: var(--accent-soft);
		border-color: var(--accent);
	}
	.dot {
		width: 7px;
		height: 7px;
		border-radius: 50%;
		background: rgba(255, 255, 255, 0.3);
	}
	.dot.ok {
		background: var(--green);
	}
</style>

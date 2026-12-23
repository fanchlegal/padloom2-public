<script lang="ts">
	import type { PageProps } from '$lib/pages/registry';
	import { onMount } from 'svelte';
	import { BackdropLayer, type Backdrop } from '../../ui/backdrop';
	import { readQuad, transform, type Quad } from '../../ui/keystone';
	import { follow } from '../../ui/link';
	import { keep, keyOf, read } from '../../ui/settings';
	import Setup from '../../ui/Setup.svelte';
	import Surtitle from '../../ui/Surtitle.svelte';
	import TestCard from '../../ui/TestCard.svelte';

	let {}: PageProps = $props();

	// Ce que voit le public : noir, sans texte ni bouton ni curseur, par-dessus le menu de
	// l'application. Ne montre que ce que les blocs du pack demandent ; ce n'est pas un Player, donc
	// « Changer de vue » n'y fait rien. Plein écran : double-clic ou touche F. Réglage de l'écran (coins de
	// l'image, caméra) : touche C tenue, pour qu'un appui malheureux ne l'ouvre pas devant le public.
	const HOLD_MS = 2000;

	let backdrop: HTMLDivElement;
	let layer: BackdropLayer;
	let link: ReturnType<typeof follow>;

	let width = $state(0);
	let height = $state(0);
	let quad = $state.raw<Quad>(readQuad(read('calage')));
	let kept = $state(true);
	let setup = $state(false);
	let card = $state(true);
	let holding: ReturnType<typeof setTimeout>;

	function change(next: Quad) {
		if (next === quad) return;
		quad = next;
		kept = keep('calage', next);
	}

	function setUp(on: boolean) {
		setup = on;
		card = true;
		link.tell(); // la régie sait que la mire est à l'écran
	}

	interface Shown {
		liste: number | null;
		n: number;
		texte: string | null;
		taille: number;
		hauteur: number;
	}
	let surtitle = $state<Shown | null>(null);

	onMount(() => {
		layer = new BackdropLayer(backdrop, () => link.tell());
		link = follow<{ fond: Backdrop | null; surtitre: Shown | null }>(
			'/ws/projection',
			({ fond, surtitre }, first) => {
				// Rien encore demandé (serveur relancé) : on garde ce qui est à l'écran. Au chargement et
				// après une coupure, on retrouve l'état d'un coup, sans rejouer le fondu.
				if (fond) layer.show(fond, first);
				layer.check();
				if (surtitre) surtitle = surtitre;
			},
			// Le surtitre affiché : un serveur relancé y retrouve sa place.
			() => ({
				...layer.report(),
				reglage: setup,
				surtitre: surtitle && {
					liste: surtitle.liste,
					n: surtitle.n,
					visible: surtitle.texte !== null
				}
			})
		);
		// La touche « lecture / pause » d'un clavier ou d'un casque figerait la vidéo.
		navigator.mediaSession?.setActionHandler('pause', () => {});
		return () => {
			clearTimeout(holding);
			link.stop();
			layer.clear();
		};
	});

	// L'écran ne se met pas en veille. Refusé hors HTTPS ou localhost : c'est alors au réglage de
	// l'ordinateur de s'en charger (dit dans le guide).
	function stayAwake() {
		if (!document.hidden) navigator.wakeLock?.request('screen').catch(() => {});
	}
	onMount(stayAwake);

	// Dans une petite fenêtre, le menu caché dessous dépasse : ses barres de défilement passeraient
	// par-dessus l'image.
	onMount(() => {
		const { style } = document.documentElement;
		const before = style.overflow;
		style.overflow = 'hidden';
		return () => (style.overflow = before);
	});

	function fullscreen() {
		if (document.fullscreenElement) document.exitFullscreen();
		else document.documentElement.requestFullscreen().catch(() => {});
	}

	function keys(e: KeyboardEvent) {
		layer.allowSound(); // une touche vaut un clic
		// Les raccourcis du navigateur passent ; le reste ne doit ni défiler, ni atteindre avec Tab
		// le menu caché dessous.
		if (e.metaKey || e.ctrlKey || e.altKey || e.key === 'Escape' || /^F\d+$/.test(e.key)) return;
		e.preventDefault();
		if (e.repeat) return;
		if (e.key.toLowerCase() === 'f') fullscreen();
		if (e.key.toLowerCase() === 'c' && !setup) {
			clearTimeout(holding);
			holding = setTimeout(() => setUp(true), HOLD_MS);
		}
	}
</script>

<!-- `storage` : la même adresse ouverte dans une autre fenêtre de ce navigateur vient d'être calée. -->
<svelte:window
	onkeydown={keys}
	onkeyup={() => clearTimeout(holding)}
	onblur={() => clearTimeout(holding)}
	onstorage={(e) => {
		if (e.key === keyOf('calage')) quad = readQuad(read('calage'));
	}}
/>
<svelte:document onvisibilitychange={stayAwake} />

<div
	class="screen"
	class:setup
	role="presentation"
	bind:clientWidth={width}
	bind:clientHeight={height}
	onclick={() => layer.allowSound()}
	ondblclick={() => !setup && fullscreen()}
	oncontextmenu={(e) => e.preventDefault()}
	onmousedown={(e) => e.preventDefault()}
>
	<!-- Toutes les couches dans la même boîte : le trapèze les redresse ensemble. Elle est toujours là :
	     déplacer une vidéo dans la page la mettrait en pause. -->
	<div class="frame" style:transform={transform(quad, width, height)}>
		<div class="backdrop" bind:this={backdrop}></div>
		{#if surtitle}
			<Surtitle text={surtitle.texte ?? ''} size={surtitle.taille} height={surtitle.hauteur} />
		{/if}
		{#if setup && card}<TestCard {width} {height} />{/if}
	</div>
	{#if setup}
		<Setup
			{quad}
			{kept}
			{width}
			{height}
			bind:card
			{change}
			cameraChanged={() => layer.changeCamera()}
			done={() => setUp(false)}
		/>
	{/if}
</div>

<style>
	.screen {
		position: fixed;
		inset: 0;
		z-index: 1000;
		overflow: hidden;
		background: #000;
		cursor: none;
	}
	.screen.setup {
		cursor: default;
	}
	.frame {
		transform-origin: 0 0;
	}
	.frame,
	.backdrop,
	.backdrop :global(.layer) {
		position: absolute;
		inset: 0;
	}
	.backdrop :global(.layer) {
		background: #000;
	}
	.backdrop :global(img),
	.backdrop :global(video),
	.backdrop :global(canvas) {
		width: 100%;
		height: 100%;
		display: block;
		object-fit: contain;
	}
</style>

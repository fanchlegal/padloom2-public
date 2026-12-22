<script lang="ts">
	// Un surtitre par-dessus ce qui est projeté, à la mesure de la boîte où il est posé : l'écran
	// entier, ou l'aperçu de la page de saisie. Il passe à la ligne, puis rétrécit, plutôt que sortir
	// de l'image. `size` : hauteur des lettres en % de l'écran ; `height` : 0 en haut, 100 en bas.
	/** Part de l'écran que le texte peut occuper : le bord de l'image déborde souvent de l'écran. */
	const ROOM = 0.92;

	let { text, size, height }: { text: string; size: number; height: number } = $props();

	let width = $state(0);
	let room = $state(0);
	let box = $state<HTMLElement>();

	$effect(() => {
		if (!box || !width || !room) return;
		// Jamais de HTML : ce que contient le texte s'affiche tel quel.
		box.textContent = text;
		const screen = room / ROOM;
		let px = (screen * size) / 100;
		box.style.fontSize = `${px}px`;
		while (px > 2 && (box.offsetHeight > room || box.scrollWidth > width)) {
			px *= 0.94;
			box.style.fontSize = `${px}px`;
		}
	});
</script>

<div
	class="surtitle"
	style:inset="{((1 - ROOM) / 2) * 100}%"
	bind:clientWidth={width}
	bind:clientHeight={room}
>
	{#if text}
		<p bind:this={box} style:top="{height}%" style:transform="translate(-50%, -{height}%)"></p>
	{/if}
</div>

<style>
	.surtitle {
		position: absolute;
		pointer-events: none;
	}
	p {
		position: absolute;
		left: 50%;
		box-sizing: border-box;
		width: max-content;
		max-width: 100%;
		margin: 0;
		padding: 0.15em 0.5em 0.2em;
		border-radius: 0.15em;
		/* Le bandeau tient le contraste sur une image claire comme sur une vidéo qui change. */
		background: rgb(0 0 0 / 0.7);
		color: #fff;
		font-family: system-ui, 'Segoe UI', Roboto, 'Noto Sans', Arial, sans-serif;
		font-weight: 600;
		line-height: 1.25;
		text-align: center;
		white-space: pre-wrap;
		overflow-wrap: anywhere;
		/* Chaque ligne dans son sens : l'arabe et l'hébreu de droite à gauche. */
		unicode-bidi: plaintext;
	}
</style>

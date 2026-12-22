<script lang="ts">
	import { onMount } from 'svelte';
	import { cameras, chosen, choose, openCamera, stop } from './camera';
	import { CameraError, type Camera, type Trouble } from './camera';
	import { STRAIGHT, isStraight, moveCorner, type Point, type Quad } from './keystone';
	import { TROUBLES } from './troubles';

	// Le réglage de l'écran, fait devant lui avant l'arrivée du public : les quatre coins de l'image, et
	// la caméra. Posé par-dessus l'image, jamais déformé avec elle. Chaque changement est gardé tout de
	// suite : rien à enregistrer. Les clics et les touches ne prennent jamais le focus (cf. la page).

	interface Props {
		quad: Quad;
		/** Un réglage que le navigateur refuse de garder est à refaire à chaque ouverture. */
		kept: boolean;
		width: number;
		height: number;
		card: boolean;
		change: (quad: Quad) => void;
		cameraChanged: () => void;
		done: () => void;
	}
	let {
		quad,
		kept,
		width,
		height,
		card = $bindable(),
		change,
		cameraChanged,
		done
	}: Props = $props();

	const CORNERS = ['en haut à gauche', 'en haut à droite', 'en bas à droite', 'en bas à gauche'];
	let corner = $state(0);

	// Un coin se prend de n'importe où : le plus proche du pointeur, qu'on déplace d'autant.
	let grip: { x: number; y: number; from: Point } | null = null;

	function grab(e: PointerEvent & { currentTarget: HTMLElement }) {
		if (e.button !== 0) return;
		const far = quad.map(([x, y]) => Math.hypot(x * width - e.clientX, y * height - e.clientY));
		corner = far.indexOf(Math.min(...far));
		grip = { x: e.clientX, y: e.clientY, from: quad[corner] };
		e.currentTarget.setPointerCapture(e.pointerId);
	}

	function drag(e: PointerEvent) {
		if (!grip) return;
		const { x, y, from } = grip;
		const to: Point = [from[0] + (e.clientX - x) / width, from[1] + (e.clientY - y) / height];
		change(moveCorner(quad, corner, to));
	}

	/** Le calage d'avant « Remettre droite », pour qu'un appui de trop ne coûte pas le travail fait. */
	let before = $state<Quad | null>(null);
	const straight = $derived(isStraight(quad));

	function straighten() {
		if (!straight) {
			before = quad;
			change(STRAIGHT);
		} else if (before) change(before);
	}

	const ARROWS: Record<string, Point> = {
		ArrowLeft: [-1, 0],
		ArrowRight: [1, 0],
		ArrowUp: [0, -1],
		ArrowDown: [0, 1]
	};

	function keys(e: KeyboardEvent) {
		if (e.metaKey || e.ctrlKey || e.altKey) return;
		const arrow = ARROWS[e.key];
		if (arrow) {
			const step = e.shiftKey ? 10 : 1;
			const [x, y] = quad[corner];
			const to: Point = [x + (arrow[0] * step) / width, y + (arrow[1] * step) / height];
			change(moveCorner(quad, corner, to));
		} else if (e.key === 'Tab') corner = (corner + (e.shiftKey ? 3 : 1)) % 4;
		else if (e.repeat) return;
		else if (e.key === 'Enter' || e.key === 'Escape') done();
		else if (e.key.toLowerCase() === 'm') card = !card;
		else if (e.key.toLowerCase() === 'r') straighten();
	}

	// La caméra ne s'allume que si on la demande, et s'éteint avec le réglage.
	let all = $state<Camera[]>([]);
	let current = $state<string | null>(null);
	let trouble = $state<Trouble | null>(null);
	let opening = $state(false);
	let preview = $state<HTMLVideoElement>();
	let stream: MediaStream | null = null;
	let gone = false;

	function off() {
		if (stream) stop(stream);
		stream = null;
		if (preview) preview.srcObject = null;
	}

	async function openPreview(camera?: Camera) {
		if (opening) return;
		opening = true;
		trouble = null;
		off();
		if (camera) choose(camera);
		try {
			stream = await openCamera(true);
			if (gone) return off();
			if (preview) preview.srcObject = stream;
			const [track] = stream.getVideoTracks();
			track.onended = unplugged;
			current = track.getSettings().deviceId ?? null;
		} catch (e) {
			current = null;
			trouble = e instanceof CameraError ? e.why : 'muette';
		}
		// La liste même en cas d'échec : la caméra retenue est peut-être restée à la maison.
		all = (await cameras().catch(() => [])).filter((c) => c.name);
		opening = false;
		if (camera && current) cameraChanged();
	}

	function unplugged() {
		current = null;
		trouble = 'absente';
	}

	onMount(() => () => {
		gone = true;
		off();
	});
</script>

<svelte:window onkeydown={keys} />

<div
	class="corners"
	role="presentation"
	onpointerdown={grab}
	onpointermove={drag}
	onpointerup={() => (grip = null)}
	onpointercancel={() => (grip = null)}
>
	{#each quad as [x, y], i (i)}
		<div
			class="corner"
			class:on={i === corner}
			style:left="{x * 100}%"
			style:top="{y * 100}%"
		></div>
	{/each}
</div>

<div class="panel" role="dialog" aria-label="Réglage de l’écran">
	<h1>Réglage de l’écran</h1>
	<p>
		En plein écran (touche <kbd>F</kbd>), glisse chaque coin de la mire jusqu’au coin de l’écran de
		la salle.
	</p>
	<p>
		Au clavier : <kbd>Tab</kbd> passe au coin suivant, les flèches le déplacent d’un point,
		<kbd>Maj</kbd> + flèche de dix.
	</p>
	<p class="now" role="status">Coin choisi : {CORNERS[corner]}</p>
	{#if !kept}<p class="warn" role="alert">Ce navigateur ne gardera pas ce réglage.</p>{/if}
	<div class="row">
		<button type="button" class="btn btn-secondary" onclick={() => (card = !card)}>
			{card ? 'Voir l’image' : 'Voir la mire'} <kbd>M</kbd>
		</button>
		<button
			type="button"
			class="btn btn-secondary"
			disabled={straight && !before}
			onclick={straighten}
		>
			{straight && before ? 'Reprendre le réglage' : 'Remettre l’image droite'} <kbd>R</kbd>
		</button>
	</div>

	<h2>Caméra</h2>
	<!-- svelte-ignore a11y_media_has_caption -->
	<video bind:this={preview} class:live={current !== null} autoplay muted playsinline></video>
	{#if trouble}<p class="warn" role="alert">{TROUBLES[trouble]}</p>{/if}
	{#if trouble === 'refusee'}
		<p>
			Clique sur l’icône à gauche de l’adresse du navigateur et autorise la caméra. Vérifie aussi
			les réglages de confidentialité de l’ordinateur.
		</p>
	{/if}
	{#if all.length && (all.length > 1 || trouble)}
		<div class="row" role="group" aria-label="Caméra à projeter">
			{#each all as camera (camera.id)}
				<button
					type="button"
					class="btn {camera.id === current ? 'btn-primary' : 'btn-secondary'}"
					aria-pressed={camera.id === current}
					disabled={opening}
					onclick={() => openPreview(camera)}>{camera.name}</button
				>
			{/each}
		</div>
	{:else if current}
		<p>{chosen()?.name}</p>
	{/if}
	{#if current === null}
		<button type="button" class="btn btn-secondary" disabled={opening} onclick={() => openPreview()}
			>{opening ? 'Ouverture…' : 'Préparer la caméra'}</button
		>
	{/if}

	<button type="button" class="btn btn-primary done" onclick={done}>
		Terminer <kbd>Entrée</kbd>
	</button>
</div>

<style>
	.corners {
		position: absolute;
		inset: 0;
		cursor: move;
		touch-action: none;
	}
	.corner {
		position: absolute;
		width: 44px;
		height: 44px;
		margin: -22px;
		box-sizing: border-box;
		border: 4px solid #fff;
		border-radius: 50%;
		background: rgb(0 0 0 / 0.5);
		/* Au-dessus du panneau : un coin amené derrière lui doit rester attrapable. */
		z-index: 1;
	}
	.corner.on {
		border-color: var(--orange);
		box-shadow: 0 0 0 6px rgb(0 0 0 / 0.6);
	}
	.panel {
		position: absolute;
		top: 50%;
		left: 50%;
		transform: translate(-50%, -50%);
		box-sizing: border-box;
		width: min(420px, 80%);
		max-height: 90%;
		overflow: auto;
		display: flex;
		flex-direction: column;
		gap: 10px;
		padding: 18px 20px;
		border-radius: var(--radius);
		background: var(--surface-1);
		box-shadow: var(--shadow-raised);
		color: var(--text-secondary);
		font-size: 14px;
		cursor: default;
	}
	h1,
	h2,
	p {
		margin: 0;
	}
	h1,
	h2 {
		color: var(--text-primary);
		font-size: 17px;
	}
	h2 {
		margin-top: 6px;
		font-size: 14px;
	}
	.now {
		color: var(--orange);
	}
	.warn {
		color: var(--red);
	}
	.row {
		display: flex;
		flex-wrap: wrap;
		gap: 8px;
	}
	.panel > .btn {
		align-self: flex-start;
	}
	.panel > .done {
		align-self: stretch;
		justify-content: center;
		margin-top: 6px;
	}
	kbd {
		padding: 1px 6px;
		border: 1px solid currentcolor;
		border-radius: 5px;
		font-family: inherit;
		font-size: 11px;
		opacity: 0.8;
	}
	video {
		display: none;
		width: 100%;
		max-height: 180px;
		background: #000;
		border-radius: 8px;
	}
	video.live {
		display: block;
	}
</style>

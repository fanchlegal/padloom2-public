<script lang="ts">
	import { newId, type Link } from './link';
	import { PROBLEM, problemFate, settled, vanished, type Attempt, type PhoneView } from './phone';
	import { ago } from './signal';

	// Le seul envoi du téléphone. Il faut garder le doigt posé : un frôlement, ou une poche, ne l'envoie pas et
	// ne le retire pas. « Retirer » n'est pas là où était « Problème » : insister n'annule rien.
	let { live, lost, link }: { live: PhoneView | null; lost: boolean; link: Link } = $props();

	const HOLD_MS = 1000;
	const CONFIRM_MS = 2000;
	/** Un doigt posé tremble ; un frottement va plus loin. */
	const SLIDE_PX = 30;

	let attempt = $state.raw<Attempt | null>(null);
	let holding = $state(false);
	let note = $state('');
	let holdTimer: ReturnType<typeof setTimeout> | undefined;
	let confirmTimer: ReturnType<typeof setTimeout> | undefined;
	let start = { id: 0, x: 0, y: 0 };
	let before: PhoneView | null = null;
	let withdrawn = '';

	const placed = $derived(!!live?.moi?.message);
	const fate = $derived(live ? problemFate(live) : null);
	const ready = $derived(!!live && !lost && (!attempt || attempt.failed));

	function fail() {
		if (attempt && !attempt.failed) attempt = { ...attempt, failed: true };
	}

	$effect(() => {
		if (!live) return;
		const why = vanished(before, live, withdrawn);
		before = live;
		if (why === 'efface') note = 'padloom2 a redémarré : « Problème » est effacé';
		if (why === 'retire') note = '« Problème » retiré depuis un autre téléphone';
		if (placed) note = '';
		if (attempt && settled(attempt, live.moi)) {
			clearTimeout(confirmTimer);
			attempt = null;
		}
	});
	// Le bouton change ou la liaison tombe pendant qu'un doigt appuie : il ne fera pas l'autre geste.
	$effect(() => {
		void placed;
		if (lost) fail();
		return release;
	});
	$effect(() => () => clearTimeout(confirmTimer));

	function send() {
		const vise = placed ? live!.moi!.geste : '';
		note = '';
		attempt = { geste: newId(), vise, failed: false };
		if (vise) withdrawn = attempt.geste;
		clearTimeout(confirmTimer);
		confirmTimer = setTimeout(fail, CONFIRM_MS);
		link.send({ message: vise ? '' : 'probleme', geste: attempt.geste, t: link.now(), vise });
	}

	function press() {
		if (!ready || holding) return;
		holding = true;
		holdTimer = setTimeout(() => {
			holding = false;
			send();
		}, HOLD_MS);
	}
	function release() {
		clearTimeout(holdTimer);
		holding = false;
	}

	const hold = {
		onpointerdown: (e: PointerEvent) => {
			if (holding || e.button) return;
			start = { id: e.pointerId, x: e.clientX, y: e.clientY };
			press();
		},
		onpointermove: (e: PointerEvent) => {
			if (
				e.pointerId === start.id &&
				Math.hypot(e.clientX - start.x, e.clientY - start.y) > SLIDE_PX
			)
				release();
		},
		onpointerup: release,
		onpointercancel: release,
		onpointerleave: release,
		onkeydown: (e: KeyboardEvent) => {
			if (!e.repeat && (e.key === 'Enter' || e.key === ' ')) press();
		},
		onkeyup: release,
		onblur: release,
		oncontextmenu: (e: Event) => e.preventDefault()
	};
</script>

<svelte:document onvisibilitychange={release} />

{#if placed}
	<div class="bar">
		<button type="button" class="withdraw" class:holding disabled={!ready} {...hold}>
			<span>Retirer</span>
			<small>garde appuyé</small>
		</button>
		<div class="state" role="status">
			<strong>« {PROBLEM} » envoyé</strong>
			{#if attempt?.failed}
				<span class="bad">Pas retiré : recommence</span>
			{:else if lost}
				<span class="bad">Sans liaison, on ne sait pas s’il est vu</span>
			{:else if fate}
				<span class={fate.tone}>{fate.text}</span>
			{/if}
		</div>
		<span class="age">{lost ? '' : ago(live!.moi!.depuis)}</span>
	</div>
{:else if live?.ecrans || attempt || note}
	<div class="bar">
		<div class="state" role="status">
			{#if attempt?.failed}
				<span class="bad">« {PROBLEM} » n’est pas parti</span>
			{:else if note}
				<span class="bad">{note}</span>
			{:else}
				<span>Garde appuyé une seconde</span>
			{/if}
		</div>
		<button type="button" class="problem" class:holding disabled={!ready} {...hold}>
			<span>{attempt && !attempt.failed ? 'Envoi…' : PROBLEM}</span>
		</button>
	</div>
{/if}

<style>
	/* Toujours sur du noir, à l'écart de la couleur du signal : ce n'est pas l'écran à toucher. */
	.bar {
		flex-shrink: 0;
		display: flex;
		align-items: center;
		gap: 12px;
		padding: 12px max(16px, env(safe-area-inset-right)) max(12px, env(safe-area-inset-bottom))
			max(16px, env(safe-area-inset-left));
		border-top: 4px solid #000;
		background: #000;
		color: #8a8a8a;
		font-size: 14px;
		line-height: 1.25;
	}
	.state {
		flex: 1;
		min-width: 0;
		min-height: 36px;
		display: flex;
		flex-direction: column;
		justify-content: center;
		overflow-wrap: anywhere;
	}
	strong {
		font-size: 16px;
		color: #f2837a;
	}
	button {
		position: relative;
		overflow: hidden;
		flex-shrink: 0;
		height: 56px;
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		border: 2px solid #b91c1c;
		border-radius: 12px;
		background: #1c0a0a;
		color: #f2837a;
		font-weight: 600;
		touch-action: none;
		-webkit-touch-callout: none;
		-webkit-tap-highlight-color: transparent;
	}
	button:focus-visible {
		outline: 2px solid #f2837a;
		outline-offset: 2px;
	}
	button:disabled {
		opacity: 0.5;
	}
	button > * {
		position: relative;
		pointer-events: none;
	}
	/* L'appui se voit se remplir. */
	button::before {
		content: '';
		position: absolute;
		inset: 0;
		background: #b91c1c;
		transform: scaleX(0);
		transform-origin: left;
	}
	.holding {
		color: #fff;
	}
	.holding::before {
		transform: none;
		transition: transform 1s linear;
	}
	.problem {
		width: 52%;
		max-width: 320px;
		font-size: 22px;
	}
	.withdraw {
		width: 104px;
		border-color: #555;
		background: #141414;
		color: #c8c8c8;
		font-size: 16px;
	}
	small {
		font-size: 12px;
		font-weight: 400;
	}
	.age {
		flex-shrink: 0;
	}
	.bien {
		color: #4ade80;
	}
	.alerte {
		color: #f59e0b;
	}
	.bad {
		color: #f2837a;
	}
</style>

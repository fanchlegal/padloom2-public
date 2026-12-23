<script lang="ts">
	import type { PageProps } from '$lib/pages/registry';
	import { lockApi } from '../../api';

	let {}: PageProps = $props();

	const HOLD_MS = 2000;

	let locked = $state<boolean | null>(null);
	let error = $state('');
	let unreachable = $state(false);
	let holding = $state(false);
	let timer: ReturnType<typeof setTimeout> | undefined;

	async function read() {
		try {
			locked = (await lockApi.read()).verrouille;
			unreachable = false;
		} catch {
			unreachable = true;
		}
	}

	// Un autre écran peut verrouiller ou déverrouiller : la page le montre sans rechargement.
	$effect(() => {
		read();
		const every = setInterval(read, 2000);
		return () => {
			clearInterval(every);
			release();
		};
	});

	async function write(value: boolean) {
		error = '';
		try {
			await lockApi.write(value);
		} catch (e) {
			error = (e as Error).message;
		}
		// Relu dans tous les cas : le verrou peut avoir changé même quand il signale un souci.
		await read();
	}

	function hold() {
		if (holding) return;
		holding = true;
		timer = setTimeout(() => {
			release();
			write(false);
		}, HOLD_MS);
	}

	function release() {
		clearTimeout(timer);
		holding = false;
	}

	/** Le bouton touché garde le doigt pour lui : `pointerleave` n'arrive alors qu'au lever, même loin de là. */
	function slide(e: PointerEvent & { currentTarget: HTMLButtonElement }) {
		const box = e.currentTarget.getBoundingClientRect();
		const across = e.clientX >= box.left && e.clientX <= box.right;
		if (!across || e.clientY < box.top || e.clientY > box.bottom) release();
	}

	const isHoldKey = (e: KeyboardEvent) => e.key === ' ' || e.key === 'Enter';
</script>

<svelte:window onblur={release} />

<div class="page">
	<div class="page-header"><h1>Verrou de spectacle</h1></div>

	{#if unreachable}<p class="error" role="alert">padloom2 ne répond pas.</p>{/if}
	{#if error}<p class="error" role="alert">{error}</p>{/if}

	{#if locked !== null}
		<p class="state" class:locked role="status">
			{locked ? '🔒 Spectacle verrouillé' : '🔓 Déverrouillé'}
		</p>
		{#if locked}
			<p>Les vues, les blocs, les mémoires et les fichiers ne peuvent plus être modifiés.</p>
			<button
				type="button"
				class="btn btn-secondary hold"
				class:holding
				style:--hold="{HOLD_MS}ms"
				onpointerdown={(e) => e.button === 0 && hold()}
				onpointermove={slide}
				onpointerup={release}
				onpointerleave={release}
				onpointercancel={release}
				oncontextmenu={(e) => e.preventDefault()}
				onkeydown={(e) => isHoldKey(e) && (e.preventDefault(), hold())}
				onkeyup={(e) => isHoldKey(e) && release()}
				onblur={release}
			>
				<span>Garder appuyé 2 secondes pour déverrouiller</span>
			</button>
		{:else}
			<p>
				Verrouille avant la représentation : plus personne ne peut modifier ou effacer quoi que ce
				soit par accident.
			</p>
			<button type="button" class="btn btn-primary" onclick={() => write(true)}
				>Verrouiller le spectacle</button
			>
		{/if}
		<p class="hint">
			Tout ce qui se joue continue de marcher : le Player, les contrôleurs, les séquences, et un pad
			qui enregistre une mémoire. Le verrou vaut pour tous les projets et tous les écrans, et reste
			en place si padloom2 redémarre.
		</p>
	{/if}
</div>

<style>
	.page {
		flex: 1;
		max-width: 560px;
		padding: 24px;
		font-size: 14px;
	}
	.state {
		padding: 12px 14px;
		border: 1px solid var(--border-subtle);
		border-radius: 8px;
		background: var(--surface-1);
		font-size: 16px;
		font-weight: 600;
	}
	.state.locked {
		border-color: var(--accent);
	}
	.hint {
		margin-top: 20px;
		font-size: 13px;
		color: var(--text-hint);
	}
	.error {
		font-size: 13px;
		color: var(--red);
	}
	/* Au doigt, un appui long ouvrirait le menu du navigateur ou sélectionnerait le texte. */
	.hold {
		position: relative;
		overflow: hidden;
		touch-action: none;
		user-select: none;
		-webkit-user-select: none;
		-webkit-touch-callout: none;
	}
	.hold span {
		position: relative;
	}
	.hold::before {
		content: '';
		position: absolute;
		inset: 0;
		background: var(--accent);
		opacity: 0.5;
		transform: scaleX(0);
		transform-origin: left;
	}
	.hold.holding::before {
		transform: scaleX(1);
		transition: transform var(--hold) linear;
	}
</style>

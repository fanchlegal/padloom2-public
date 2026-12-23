<script lang="ts">
	import { request } from '$lib/api';
	import type { WidgetProps } from '$lib/widgets/contract';
	import { clock, elapsedAt, sync, type Anchor, type ChronoState } from './time';

	// Depuis combien de temps la représentation dure. Le serveur tient le temps, un par projet ; chaque
	// écran le relit et le fait avancer sur sa propre horloge entre deux lectures.
	let { widget, interactive = false }: WidgetProps = $props();

	const READ_MS = 2000;
	const TIMEOUT_MS = 5000;
	const HOLD_MS = 2000;
	/** Un doigt qui rebondit sur Démarrer toucherait Arrêter, qui prend sa place. */
	const BOUNCE_MS = 500;

	const label = $derived(widget.style.label ?? '');
	const viewId = $derived(widget.view_id);

	let anchor = $state.raw<Anchor | null>(null);
	let now = $state(performance.now());
	let busy = $state(false);
	let holding = $state(false);
	let lost = $state(false);
	let error = $state('');
	let holdTimer: ReturnType<typeof setTimeout> | undefined;
	let asked = 0;

	const running = $derived(anchor?.en_marche ?? false);
	const seconds = $derived(anchor ? elapsedAt(anchor, now) : 0);
	const text = $derived(anchor || !interactive ? clock(seconds) : '–:––:––');
	const stopped = $derived(anchor !== null && !running && seconds > 0);
	const trouble = $derived(error || (lost ? 'padloom2 ne répond pas' : ''));

	async function ask(action?: 'start' | 'stop' | 'reset') {
		const mine = ++asked;
		const sent = performance.now();
		const state = await request<ChronoState>(
			`/api/chronometre/${viewId}${action ? `/${action}` : ''}`,
			{ method: action ? 'POST' : 'GET', signal: AbortSignal.timeout(TIMEOUT_MS) }
		);
		// Une lecture partie avant un geste ne doit pas en effacer le résultat.
		if (mine !== asked) return;
		now = performance.now();
		anchor = sync(anchor, state, sent, now);
		lost = false;
	}

	const read = () => ask().catch(() => (lost = true));

	async function act(action: 'start' | 'stop' | 'reset') {
		if (busy) return;
		busy = true;
		error = '';
		const bounce = new Promise((done) => setTimeout(done, BOUNCE_MS));
		try {
			await ask(action);
		} catch (e) {
			await read();
			// Serveur éteint : `lost` le dit, et s'efface tout seul. Sinon, c'est lui qui a refusé.
			if (!lost) error = (e as Error).message;
		}
		await bounce;
		busy = false;
	}

	$effect(() => {
		if (!interactive) return;
		void viewId;
		let gone = false;
		let timer: ReturnType<typeof setTimeout>;
		async function follow() {
			if (!busy) await read();
			if (!gone) timer = setTimeout(follow, READ_MS);
		}
		follow();
		return () => {
			gone = true;
			clearTimeout(timer);
			release();
		};
	});

	$effect(() => {
		if (!running) return;
		const tick = setInterval(() => (now = performance.now()), 100);
		return () => clearInterval(tick);
	});

	function hold() {
		if (holding) return;
		holding = true;
		holdTimer = setTimeout(() => {
			release();
			act('reset');
		}, HOLD_MS);
	}

	function release() {
		clearTimeout(holdTimer);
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

<div class="chrono" class:running class:stopped>
	{#if label}<span class="label">{label}</span>{/if}
	<div class="time" role="timer">{text}</div>
	{#if trouble}<span class="trouble" role="alert" title={trouble}>{trouble}</span>{/if}
	<div class="buttons">
		{#if running}
			<button type="button" disabled={busy} aria-label="Arrêter" onclick={() => act('stop')}>
				<span aria-hidden="true">■</span><span class="word">Arrêter</span>
			</button>
		{:else}
			<button
				type="button"
				disabled={!interactive || !anchor || busy}
				aria-label={stopped ? 'Reprendre' : 'Démarrer'}
				onclick={() => act('start')}
			>
				<span aria-hidden="true">▶</span>
				<span class="word">{stopped ? 'Reprendre' : 'Démarrer'}</span>
			</button>
		{/if}
		{#if stopped}
			<button
				type="button"
				class="hold"
				class:holding
				style:--hold="{HOLD_MS}ms"
				disabled={busy}
				aria-label="Remettre à zéro : garder appuyé 2 secondes"
				title="Garder appuyé 2 secondes"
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
				<span aria-hidden="true">↺</span><span class="word">tenir 2 s</span>
			</button>
		{/if}
	</div>
</div>

<style>
	.chrono {
		container-type: size;
		width: 100%;
		height: 100%;
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		gap: 4px;
		padding: 6px;
		border-radius: 8px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-3);
		overflow: hidden;
		box-sizing: border-box;
		user-select: none;
		-webkit-user-select: none;
	}
	.running {
		border-color: var(--accent);
	}
	.stopped {
		border-color: var(--orange);
	}
	.label,
	.trouble {
		flex-shrink: 0;
		max-width: 100%;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
		font-size: 11px;
		color: var(--text-hint);
	}
	.trouble {
		color: var(--red);
	}
	.time {
		flex: 1;
		min-height: 0;
		display: flex;
		align-items: center;
		font-size: min(22cqw, 40cqh);
		line-height: 1;
		font-weight: 600;
		font-variant-numeric: tabular-nums;
		white-space: nowrap;
	}
	.stopped .time {
		color: var(--orange);
	}
	.buttons {
		flex-shrink: 0;
		align-self: stretch;
		display: flex;
		gap: 4px;
	}
	button {
		flex: 1;
		min-width: 0;
		min-height: 30px;
		display: flex;
		align-items: center;
		justify-content: center;
		gap: 6px;
		padding: 4px 6px;
		border: 1px solid var(--border-subtle);
		border-radius: 6px;
		background: var(--surface-2);
		color: var(--text-primary);
		font: inherit;
		font-size: 12px;
		white-space: nowrap;
		cursor: pointer;
		touch-action: manipulation;
	}
	button:disabled {
		cursor: default;
	}
	/* Au doigt, un appui long ouvrirait le menu du navigateur ou sélectionnerait le texte. */
	.hold {
		position: relative;
		overflow: hidden;
		touch-action: none;
		-webkit-touch-callout: none;
	}
	.hold span {
		position: relative;
	}
	.hold::before {
		content: '';
		position: absolute;
		inset: 0;
		background: var(--orange);
		opacity: 0.5;
		transform: scaleX(0);
		transform-origin: left;
	}
	.hold.holding::before {
		transform: scaleX(1);
		transition: transform var(--hold) linear;
	}
	@container (max-width: 150px) {
		.word {
			display: none;
		}
	}
	@container (min-height: 160px) {
		button {
			min-height: 44px;
		}
	}
</style>

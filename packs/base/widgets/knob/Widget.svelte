<script lang="ts">
	import { EMPTY_LIVE, type WidgetProps } from '$lib/widgets/contract';

	let { widget, interactive = false, live = EMPTY_LIVE, onChange }: WidgetProps = $props();
	const liveValue = $derived(live.value);
	const command = $derived(live.command);

	const label = $derived(widget.style.label ?? 'Knob');

	let value = $state(0.5);
	let dragging = $state(false);
	let dragStartY = 0;
	let dragStartValue = 0.5;
	let lastSent = 0;
	let wheelIdleTimer: ReturnType<typeof setTimeout>;

	// Rotation entre -135° (valeur 0) et +135° (valeur 1), convention DAW classique.
	const angle = $derived(-135 + value * 270);

	// Un knob physique lié bouge ce widget même quand personne ne le tourne à
	// l'écran — jamais pendant un glisser local en cours.
	$effect(() => {
		if (liveValue !== undefined && !dragging) {
			value = liveValue;
		}
	});

	// Commande "set_value" (bloc "Commande widget") : même effet qu'un contrôle
	// physique lié (liveValue ci-dessus), mais poussé depuis un flow.
	$effect(() => {
		if (command?.command !== 'set_value' || dragging) return;
		const v = Number((command.payload as { v?: number } | undefined)?.v);
		if (Number.isFinite(v)) value = Math.max(0, Math.min(1, v));
	});

	// Un contrôleur physique est retenu (bloc « Reprise douce d'un fader ») : où il est, et par où
	// aller pour le rejoindre. `null` : il a repris la main.
	let heldAt = $state<number | null>(null);
	$effect(() => {
		if (command?.command !== 'fader_held') return;
		const v = (command.payload as { v?: number | null } | undefined)?.v;
		heldAt = typeof v === 'number' ? v : null;
	});

	function emit(force = false) {
		if (!onChange) return;
		const now = performance.now();
		if (!force && now - lastSent < 30) return;
		lastSent = now;
		onChange({ v: value });
	}

	function handlePointerDown(e: PointerEvent) {
		if (!interactive) return;
		dragging = true;
		(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
		dragStartY = e.clientY;
		dragStartValue = value;
		emit(true);
	}

	function handlePointerMove(e: PointerEvent) {
		if (!interactive || e.buttons === 0) return;
		// Glisser verticalement (haut = augmente), 150px de course pour 0→1.
		value = Math.max(0, Math.min(1, dragStartValue - (e.clientY - dragStartY) / 150));
		emit();
	}

	function handlePointerUp() {
		if (!interactive) return;
		dragging = false;
		emit(true);
	}

	function handleWheel(e: WheelEvent) {
		if (!interactive) return;
		e.preventDefault();
		value = Math.max(0, Math.min(1, value - Math.sign(e.deltaY) * 0.02));
		emit();
		clearTimeout(wheelIdleTimer);
		wheelIdleTimer = setTimeout(() => emit(true), 80);
	}
</script>

<div
	class="knob"
	class:interactive
	role="slider"
	aria-valuenow={value}
	aria-valuemin={0}
	aria-valuemax={1}
	tabindex="-1"
	onpointerdown={handlePointerDown}
	onpointermove={handlePointerMove}
	onpointerup={handlePointerUp}
	onwheel={handleWheel}
>
	<svg
		class="dial"
		viewBox="0 0 24 24"
		fill="none"
		stroke="var(--text-secondary)"
		stroke-width="1.6"
	>
		<circle cx="12" cy="12" r="9" />
		<line
			x1="12"
			y1="12"
			x2="12"
			y2="6.3"
			stroke="var(--accent)"
			stroke-width="2.2"
			stroke-linecap="round"
			transform="rotate({angle} 12 12)"
		/>
		{#if heldAt !== null}
			<line
				x1="12"
				y1="5.6"
				x2="12"
				y2="1.4"
				stroke="var(--orange)"
				stroke-width="2"
				stroke-linecap="round"
				transform="rotate({-135 + heldAt * 270} 12 12)"
			/>
		{/if}
	</svg>
	<span class="label">{label}</span>
	{#if heldAt !== null}<span class="held">{heldAt < value ? '▲ Monte' : '▼ Descends'}</span>{/if}
</div>

<style>
	.knob {
		width: 100%;
		height: 100%;
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		gap: 6px;
		padding: 8px;
		border-radius: 8px;
		background: var(--surface-3);
		user-select: none;
		touch-action: none;
	}
	.knob.interactive {
		cursor: ns-resize;
	}
	.dial {
		flex: 1;
		width: 100%;
		min-height: 0;
		max-width: 220px;
		max-height: 220px;
	}
	.label {
		font-size: 11px;
		color: var(--text-secondary);
	}
	.held {
		font-size: 11px;
		color: var(--orange);
	}
</style>

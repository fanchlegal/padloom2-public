<script lang="ts">
	import { EMPTY_LIVE, type WidgetProps } from '$lib/widgets/contract';

	let { widget, interactive = false, live = EMPTY_LIVE, onChange }: WidgetProps = $props();
	const liveValue = $derived(live.value);
	const command = $derived(live.command);

	// Libellé poussé par un flow (commande "set_label") : un fader dont le rôle change avec la
	// sélection doit dire ce qu'il règle en ce moment, pas ce qu'on a écrit en posant la vue.
	// Non persisté : au rechargement, le libellé configuré revient.
	let pushedLabel = $state<string | null>(null);
	const label = $derived(pushedLabel ?? widget.style.label ?? 'Slider');

	let value = $state(0.5);
	let dragging = $state(false);
	let trackEl: HTMLDivElement;
	let lastSent = 0;
	let wheelIdleTimer: ReturnType<typeof setTimeout>;

	// Un fader physique lié bouge ce widget même quand personne ne le glisse à
	// l'écran — mais jamais pendant un glisser local en cours (on ne veut pas
	// que la souris et le contrôleur physique se disputent l'affichage).
	$effect(() => {
		if (liveValue !== undefined && !dragging) {
			value = liveValue;
		}
	});

	// Commande "set_value" (bloc "Commande widget") : même effet qu'un fader
	// physique lié (liveValue ci-dessus), mais poussé depuis un flow.
	$effect(() => {
		if (command?.command !== 'set_value' || dragging) return;
		const v = Number((command.payload as { v?: number } | undefined)?.v);
		if (Number.isFinite(v)) value = Math.max(0, Math.min(1, v));
	});

	$effect(() => {
		if (command?.command !== 'set_label') return;
		const pushed = (command.payload as { label?: string } | undefined)?.label;
		pushedLabel = typeof pushed === 'string' ? pushed : null;
	});

	// Un contrôleur physique est retenu (bloc « Reprise douce d'un fader ») : où il est, et par où
	// aller pour le rejoindre. `null` : il a repris la main.
	let heldAt = $state<number | null>(null);
	$effect(() => {
		if (command?.command !== 'fader_held') return;
		const v = (command.payload as { v?: number | null } | undefined)?.v;
		heldAt = typeof v === 'number' ? v : null;
	});

	function valueFromPointer(clientY: number): number {
		const rect = trackEl.getBoundingClientRect();
		return Math.max(0, Math.min(1, 1 - (clientY - rect.top) / rect.height));
	}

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
		value = valueFromPointer(e.clientY);
		emit(true);
	}

	function handlePointerMove(e: PointerEvent) {
		if (!interactive || e.buttons === 0) return;
		value = valueFromPointer(e.clientY);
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
		// Garantit l'envoi de la valeur finale même si la dernière molette d'une
		// rafale tombe dans la fenêtre de throttle (pas de "pointerup" au clavier/molette).
		clearTimeout(wheelIdleTimer);
		wheelIdleTimer = setTimeout(() => emit(true), 80);
	}
</script>

<div class="slider">
	<span class="label">{label}</span>
	<div
		class="track"
		class:interactive
		role="slider"
		aria-valuenow={value}
		aria-valuemin={0}
		aria-valuemax={1}
		tabindex="-1"
		bind:this={trackEl}
		onpointerdown={handlePointerDown}
		onpointermove={handlePointerMove}
		onpointerup={handlePointerUp}
		onwheel={handleWheel}
	>
		<div class="fill" style:height="{value * 100}%"></div>
		{#if heldAt !== null}<div class="held-mark" style:bottom="{heldAt * 100}%"></div>{/if}
	</div>
	{#if heldAt !== null}<span class="held">{heldAt < value ? '▲ Monte' : '▼ Descends'}</span>{/if}
</div>

<style>
	.slider {
		width: 100%;
		height: 100%;
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		gap: 8px;
		border-radius: 8px;
		background: var(--surface-3);
		padding: 10px 0;
		user-select: none;
	}
	.label {
		font-size: 11px;
		color: var(--text-secondary);
	}
	.track {
		flex: 1;
		width: 18%;
		min-width: 10px;
		max-width: 48px;
		border-radius: 6px;
		background: var(--surface-1);
		position: relative;
		touch-action: none;
	}
	.track.interactive {
		width: 28%;
		min-width: 28px;
		max-width: 64px;
		cursor: ns-resize;
	}
	.fill {
		position: absolute;
		bottom: 0;
		left: 0;
		right: 0;
		border-radius: 6px;
		background: var(--accent);
	}
	.held {
		font-size: 11px;
		color: var(--orange);
	}
	.held-mark {
		position: absolute;
		left: -6px;
		right: -6px;
		height: 3px;
		transform: translateY(50%);
		border-radius: 2px;
		background: var(--orange);
	}
</style>

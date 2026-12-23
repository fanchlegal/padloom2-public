<script lang="ts">
	import { EMPTY_LIVE, type WidgetProps } from '$lib/widgets/contract';

	// Même geste que le Fader (`../slider`), mais n'envoie sa valeur QU'au relâchement — jamais
	// pendant le glisser. Pour une cible où chaque valeur coûte cher (un aller-retour réseau, un
	// sous-processus déclenché en bout de chaîne), pas pour un DMX/MIDI où l'envoi continu ne
	// coûte qu'un paquet. Widget à part plutôt qu'un mode sur `slider` — l'invariant du cahier
	// des charges interdit un champ qui changerait ce qu'une brique FAIT.
	let { widget, interactive = false, live = EMPTY_LIVE, onChange }: WidgetProps = $props();
	const liveValue = $derived(live.value);
	const command = $derived(live.command);

	let pushedLabel = $state<string | null>(null);
	const label = $derived(pushedLabel ?? widget.style.label ?? 'Fader');

	let value = $state(0.5);
	let dragging = $state(false);
	let trackEl: HTMLDivElement;
	let wheelIdleTimer: ReturnType<typeof setTimeout>;

	$effect(() => {
		if (liveValue !== undefined && !dragging) {
			value = liveValue;
		}
	});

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

	function emit() {
		onChange?.({ v: value });
	}

	function handlePointerDown(e: PointerEvent) {
		if (!interactive) return;
		dragging = true;
		(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
		value = valueFromPointer(e.clientY);
		// Pas d'emit ici : seul le relâchement envoie, même pour un simple clic sans glisser.
	}

	function handlePointerMove(e: PointerEvent) {
		if (!interactive || e.buttons === 0) return;
		value = valueFromPointer(e.clientY); // suit le doigt à l'écran, n'envoie rien
	}

	function handlePointerUp() {
		if (!interactive || !dragging) return;
		dragging = false;
		emit();
	}

	function handleWheel(e: WheelEvent) {
		if (!interactive) return;
		e.preventDefault();
		value = Math.max(0, Math.min(1, value - Math.sign(e.deltaY) * 0.02));
		// Molette : pas de pointerup pour marquer la fin, donc on envoie à l'arrêt (silence de
		// 200ms) plutôt qu'à chaque cran — même logique que le glisser, juste un autre signal
		// de "fini".
		clearTimeout(wheelIdleTimer);
		wheelIdleTimer = setTimeout(emit, 200);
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

<script lang="ts">
	import { EMPTY_LIVE, type WidgetProps } from '$lib/widgets/contract';

	let { widget, interactive = false, live = EMPTY_LIVE, onChange }: WidgetProps = $props();
	const command = $derived(live.command);

	const label = $derived(widget.style.label ?? 'XY');

	let x = $state(0.6);
	let y = $state(0.65);
	let padEl: HTMLDivElement;
	let lastSent = 0;
	let dragging = false;

	// Commande "set_value" (bloc "Commande widget") : XY n'a pas de liaison
	// physique existante (pas de "liveValue" à réutiliser), donc c'est ici le
	// seul chemin pour piloter ce widget depuis un flow.
	$effect(() => {
		if (command?.command !== 'set_value' || dragging) return;
		const payload = command.payload as { x?: number; y?: number } | undefined;
		if (Number.isFinite(payload?.x)) x = Math.max(0, Math.min(1, payload!.x as number));
		if (Number.isFinite(payload?.y)) y = Math.max(0, Math.min(1, payload!.y as number));
	});

	function fromPointer(clientX: number, clientY: number) {
		const rect = padEl.getBoundingClientRect();
		x = Math.max(0, Math.min(1, (clientX - rect.left) / rect.width));
		y = Math.max(0, Math.min(1, 1 - (clientY - rect.top) / rect.height));
	}

	function emit(force = false) {
		if (!onChange) return;
		const now = performance.now();
		if (!force && now - lastSent < 30) return;
		lastSent = now;
		onChange({ x, y });
	}

	function handlePointerDown(e: PointerEvent) {
		if (!interactive) return;
		dragging = true;
		(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
		fromPointer(e.clientX, e.clientY);
		emit(true);
	}

	function handlePointerMove(e: PointerEvent) {
		if (!interactive || e.buttons === 0) return;
		fromPointer(e.clientX, e.clientY);
		emit();
	}

	function handlePointerUp() {
		dragging = false;
		if (!interactive) return;
		emit(true);
	}
</script>

<div class="xy">
	<div
		class="pad"
		class:interactive
		role="slider"
		aria-valuenow={x}
		aria-valuemin={0}
		aria-valuemax={1}
		tabindex="-1"
		bind:this={padEl}
		onpointerdown={handlePointerDown}
		onpointermove={handlePointerMove}
		onpointerup={handlePointerUp}
	>
		<div class="dot" style:left="{x * 100}%" style:top="{(1 - y) * 100}%"></div>
	</div>
	<span class="label">{label}</span>
</div>

<style>
	.xy {
		width: 100%;
		height: 100%;
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		gap: 6px;
		border-radius: 8px;
		background: var(--surface-3);
		padding: 8px;
		user-select: none;
	}
	.pad {
		flex: 1;
		width: 100%;
		border-radius: 6px;
		border: 1px dashed var(--border-visible);
		position: relative;
		touch-action: none;
	}
	.pad.interactive {
		cursor: crosshair;
	}
	.dot {
		position: absolute;
		width: 8px;
		height: 8px;
		margin: -4px;
		border-radius: 50%;
		background: var(--accent);
	}
	.label {
		font-size: 11px;
		color: var(--text-secondary);
	}
</style>

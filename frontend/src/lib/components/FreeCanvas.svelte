<script lang="ts">
	import { goto } from '$app/navigation';
	import type { FreeCanvasConfig, FreeLayout, Widget } from '$lib/types';
	import { widgetOf } from '$lib/widgets/registry';
	import WidgetRenderer from './WidgetRenderer.svelte';

	// Canevas libre : une surface en pixels, les widgets posés où on veut, chevauchement
	// autorisé. Le pendant de `GridCanvas`, qui reste seul à gérer le mode grille — les deux
	// modèles ne se mélangent pas dans un même fichier.
	//
	// Pas de rotation ici, et c'est délibéré : un `transform` sur le conteneur d'un widget
	// crée un contexte d'empilement, ce qui isole le `mix-blend-mode` de ce qu'il contient.
	// Un faisceau de lumière cesserait de s'additionner à ceux qu'il croise. Le widget qui a
	// besoin de tourner porte son propre angle (cf. .dev/DECISIONS.md).
	//
	// ponytail: l'ordre d'empilement est l'ordre de création — le dernier posé passe devant.
	// Un champ d'ordre explicite viendra si « passer devant » se met à manquer.

	let {
		config,
		widgets,
		selectedId = $bindable(null),
		canPaste,
		onCopy,
		onPaste,
		onPlace,
		onMove,
		onResize
	}: {
		config: FreeCanvasConfig;
		widgets: Widget[];
		selectedId?: number | null;
		canPaste: boolean;
		onCopy: (widgetId: number) => void;
		onPaste: (x: number, y: number) => void;
		onPlace: (kind: string, layout: FreeLayout) => void;
		onMove: (widgetId: number, x: number, y: number) => void;
		onResize: (widgetId: number, w: number, h: number) => void;
	} = $props();

	const MIN_SIZE = 16;

	function box(widget: Widget): FreeLayout {
		const l = widget.layout as Partial<FreeLayout>;
		return { x: l.x ?? 0, y: l.y ?? 0, w: l.w ?? 96, h: l.h ?? 96 };
	}

	const clampX = (x: number, w: number) => Math.max(0, Math.min(x, config.width - w));
	const clampY = (y: number, h: number) => Math.max(0, Math.min(y, config.height - h));

	let surface = $state<HTMLDivElement>();

	/** Position du pointeur dans la surface, quel que soit le défilement ou l'échelle. */
	function pointIn(e: { clientX: number; clientY: number }): { x: number; y: number } {
		const r = surface!.getBoundingClientRect();
		return { x: Math.round(e.clientX - r.left), y: Math.round(e.clientY - r.top) };
	}

	// Un seul geste à la fois : déplacement OU redimensionnement. `live` porte la valeur
	// affichée pendant le geste, pour ne pas écrire en base à chaque pixel.
	let gesture = $state<{
		widgetId: number;
		mode: 'move' | 'resize';
		originX: number;
		originY: number;
		start: FreeLayout;
		live: FreeLayout;
	} | null>(null);

	const shown = (widget: Widget): FreeLayout =>
		gesture?.widgetId === widget.id ? gesture.live : box(widget);

	function start(e: PointerEvent, widget: Widget, mode: 'move' | 'resize') {
		if (e.button !== 0) return;
		e.stopPropagation();
		(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
		selectedId = widget.id;
		const b = box(widget);
		gesture = {
			widgetId: widget.id,
			mode,
			originX: e.clientX,
			originY: e.clientY,
			start: b,
			live: b
		};
	}

	function move(e: PointerEvent, widget: Widget) {
		if (gesture?.widgetId !== widget.id) return;
		// Delta depuis le point de départ FIXE, jamais depuis la dernière valeur appliquée :
		// sinon les mouvements s'additionnent et le geste dérive (même piège que BUG-006).
		const dx = e.clientX - gesture.originX;
		const dy = e.clientY - gesture.originY;
		const s = gesture.start;
		gesture = {
			...gesture,
			live:
				gesture.mode === 'move'
					? { ...s, x: clampX(Math.round(s.x + dx), s.w), y: clampY(Math.round(s.y + dy), s.h) }
					: {
							...s,
							w: Math.max(MIN_SIZE, Math.min(Math.round(s.w + dx), config.width - s.x)),
							h: Math.max(MIN_SIZE, Math.min(Math.round(s.h + dy), config.height - s.y))
						}
		};
	}

	function end(widget: Widget) {
		if (gesture?.widgetId !== widget.id) return;
		const { mode, start: s, live } = gesture;
		gesture = null;
		if (mode === 'move') {
			if (live.x !== s.x || live.y !== s.y) onMove(widget.id, live.x, live.y);
		} else if (live.w !== s.w || live.h !== s.h) {
			onResize(widget.id, live.w, live.h);
		}
	}

	// Dépose depuis la palette. Déplacer un widget déjà posé se fait au pointeur, pas en
	// glisser-déposer HTML5 : on veut le pixel, pas la case.
	function drop(e: DragEvent) {
		e.preventDefault();
		const kind = e.dataTransfer?.getData('application/x-padloom2-widget-type');
		if (!kind) return;
		const span = widgetOf(kind)?.meta.defaultSpan;
		const w = (span?.colspan ?? 2) * 48;
		const h = (span?.rowspan ?? 1) * 48;
		const p = pointIn(e);
		// Déposé sous le curseur, pas à côté : on centre la boîte dessus.
		onPlace(kind, {
			x: clampX(p.x - Math.round(w / 2), w),
			y: clampY(p.y - Math.round(h / 2), h),
			w,
			h
		});
	}

	let menu = $state<{ x: number; y: number; at: { x: number; y: number }; widget?: Widget } | null>(
		null
	);

	function openMenu(e: MouseEvent, widget?: Widget) {
		e.preventDefault();
		e.stopPropagation();
		if (widget) selectedId = widget.id;
		if (widget || canPaste) menu = { x: e.clientX, y: e.clientY, at: pointIn(e), widget };
	}
</script>

<div class="canvas">
	<div
		bind:this={surface}
		class="surface"
		role="application"
		aria-label="Surface libre"
		tabindex="-1"
		style:width="{config.width}px"
		style:height="{config.height}px"
		ondragover={(e) => e.preventDefault()}
		ondrop={drop}
		onpointerdown={() => (selectedId = null)}
		oncontextmenu={(e) => openMenu(e)}
	>
		{#each widgets as widget (widget.id)}
			{@const b = shown(widget)}
			<div
				class="placed"
				class:selected={selectedId === widget.id}
				class:busy={gesture?.widgetId === widget.id}
				role="button"
				tabindex="0"
				style:left="{b.x}px"
				style:top="{b.y}px"
				style:width="{b.w}px"
				style:height="{b.h}px"
				onpointerdown={(e) => start(e, widget, 'move')}
				onpointermove={(e) => move(e, widget)}
				onpointerup={() => end(widget)}
				onpointercancel={() => end(widget)}
				oncontextmenu={(e) => openMenu(e, widget)}
				ondblclick={() => goto(`/widgets/${widget.id}/blocks`)}
				onkeydown={(e) => {
					if (e.key === 'Enter' || e.key === ' ') selectedId = widget.id;
				}}
			>
				<WidgetRenderer {widget} />
				<span
					class="widget-id"
					title="Numéro du widget dans cette vue — utile pour pl.call_local(local_no, ...)"
					>#{widget.local_no}</span
				>
				{#if selectedId === widget.id}
					<div
						class="resize-handle"
						role="slider"
						aria-valuenow={b.w}
						aria-valuemin={MIN_SIZE}
						tabindex="-1"
						onpointerdown={(e) => start(e, widget, 'resize')}
						onpointermove={(e) => move(e, widget)}
						onpointerup={() => end(widget)}
						onpointercancel={() => end(widget)}
					></div>
				{/if}
			</div>
		{/each}
	</div>
</div>

<svelte:window
	onclick={() => (menu = null)}
	onkeydown={(e) => e.key === 'Escape' && (menu = null)}
/>

{#if menu}
	{@const m = menu}
	<div class="menu" role="menu" style:left="{m.x}px" style:top="{m.y}px">
		{#if m.widget}
			<button type="button" role="menuitem" onclick={() => onCopy(m.widget!.id)}>Copier</button>
		{:else}
			<button type="button" role="menuitem" onclick={() => onPaste(m.at.x, m.at.y)}>Coller</button>
		{/if}
	</div>
{/if}

<style>
	.canvas {
		overflow: auto;
		padding: 12px;
	}
	.surface {
		position: relative;
		flex-shrink: 0;
		background: var(--surface-1);
		border: 1px solid var(--border-subtle);
		border-radius: 8px;
	}
	.placed {
		all: unset;
		position: absolute;
		cursor: grab;
		touch-action: none;
		/* Pas de `transform` ni d'`opacity` ici : ça isolerait le `mix-blend-mode` des
		   widgets qui s'additionnent (les faisceaux de lumière). Le contour de sélection
		   passe donc par `outline`, qui ne crée pas de contexte d'empilement. */
	}
	.placed.busy {
		cursor: grabbing;
	}
	.placed.selected {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}
	.widget-id {
		position: absolute;
		top: 2px;
		right: 4px;
		font-size: 9px;
		color: var(--text-hint);
		pointer-events: none;
	}
	.resize-handle {
		position: absolute;
		right: -4px;
		bottom: -4px;
		width: 12px;
		height: 12px;
		border-radius: 3px;
		background: var(--accent);
		cursor: nwse-resize;
		touch-action: none;
	}
	.menu {
		position: fixed;
		z-index: 40;
		background: var(--surface-2);
		border: 1px solid var(--border-visible);
		border-radius: 6px;
		padding: 4px;
		display: flex;
		flex-direction: column;
	}
	.menu button {
		all: unset;
		padding: 6px 14px;
		font-size: 13px;
		cursor: pointer;
		border-radius: 4px;
	}
	.menu button:hover {
		background: var(--surface-3);
	}
</style>

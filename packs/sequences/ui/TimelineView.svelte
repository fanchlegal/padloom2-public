<script lang="ts">
	import type { SequenceBlock, SequenceTrack } from '../types';
	import {
		blocksInRect,
		formatTime,
		snap,
		tickStep,
		wouldCycle
	} from '$packs/sequences/ui/timeline';
	import { PlayheadFollower } from '$packs/sequences/ui/follow';

	const HEADER_W = 176;
	const RULER_H = 28;
	const LANE_H = 47; // 46 px de piste + 1 px de bordure
	const SNAP_PX = 8; // distance (en pixels) à laquelle un bord s'aimante à celui d'un autre bloc
	const BLOCK_TOP = 6; // marge au-dessus d'un bloc dans sa piste
	const MIN_BLOCK_PX = 14; // un bloc instantané (durée 0) reste attrapable

	let {
		tracks,
		blocks,
		selectedIds,
		playhead,
		playing,
		pxPerSec,
		duration,
		firedIds,
		waveforms,
		blockLabel,
		blockColor,
		onSelect,
		onSelectMany,
		onMove,
		onResize,
		onChangeTrack,
		onSeek,
		onAddAt,
		onTrackRename,
		onTrackToggleMute,
		onTrackDelete
	}: {
		tracks: SequenceTrack[];
		blocks: SequenceBlock[];
		selectedIds: Set<string>;
		playhead: number;
		// Lecture en cours (ni arrêtée ni en pause) : la timeline défile pour garder la tête visible.
		playing: boolean;
		pxPerSec: number;
		// Durée affichée (secondes) : la fin de la séquence + de la marge pour poser la suite.
		duration: number;
		firedIds: Set<string>;
		// Pics normalisés (0..1) par fichier audio, pour dessiner la forme d'onde des blocs audio.
		waveforms: Record<string, number[]>;
		blockLabel: (block: SequenceBlock) => string;
		blockColor: (block: SequenceBlock, track: SequenceTrack) => string;
		// `additive` (Maj/⌘) : ajoute ou retire le bloc de la sélection au lieu de la remplacer.
		onSelect: (id: string | null, additive?: boolean) => void;
		onSelectMany: (ids: string[]) => void;
		onMove: (id: string, start: number) => void;
		onResize: (id: string, duration: number) => void;
		onChangeTrack: (id: string, trackId: string) => void;
		onSeek: (seconds: number) => void;
		onAddAt: (trackId: string, seconds: number) => void;
		onTrackRename: (trackId: string, name: string) => void;
		onTrackToggleMute: (trackId: string) => void;
		onTrackDelete: (trackId: string) => void;
	} = $props();

	const width = $derived(Math.ceil(duration * pxPerSec));
	const ticks = $derived.by(() => {
		const step = tickStep(pxPerSec);
		return Array.from({ length: Math.floor(duration / step) + 1 }, (_, i) => i * step);
	});

	let layerEl = $state<HTMLDivElement>();
	let rootEl = $state<HTMLDivElement>();

	// Le défilement est celui du parent (le conteneur de la page qui accueille la timeline).
	$effect(() => {
		const scroller = rootEl?.parentElement;
		if (!scroller) return;
		const follower = new PlayheadFollower(scroller);
		$effect(() => follower.update(HEADER_W + playhead * pxPerSec, HEADER_W, playing));
		return () => follower.dispose();
	});
	let drag: {
		id: string;
		mode: 'move' | 'resize';
		startX: number;
		orig: number;
		moved: boolean;
		additive: boolean;
	} | null = null;

	function startDrag(e: PointerEvent, block: SequenceBlock, mode: 'move' | 'resize') {
		e.stopPropagation();
		(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
		const additive = e.shiftKey || e.metaKey || e.ctrlKey;
		// Un bloc déjà sélectionné garde la sélection (pour déplacer le groupe) ; elle se réduit à lui
		// seulement si on relâche sans avoir bougé (cf. endDrag).
		if (additive || !selectedIds.has(block.id)) onSelect(block.id, additive);
		drag = {
			id: block.id,
			mode,
			startX: e.clientX,
			orig: mode === 'move' ? block.start : block.duration,
			moved: false,
			additive
		};
	}

	/** Aimante `edge` (secondes) au bord d'un autre bloc s'il est à moins de SNAP_PX pixels. */
	function snapToEdges(edge: number, others: SequenceBlock[]): number | null {
		let best: number | null = null;
		let bestDistance = SNAP_PX / pxPerSec;
		for (const other of others) {
			for (const candidate of [other.start, other.start + other.duration]) {
				const distance = Math.abs(candidate - edge);
				if (distance <= bestDistance) {
					best = candidate;
					bestDistance = distance;
				}
			}
		}
		return best;
	}

	function moveDrag(e: PointerEvent) {
		if (!drag) return;
		const block = blocks.find((b) => b.id === drag!.id);
		if (!block) return;
		const raw = Math.max(0, drag.orig + (e.clientX - drag.startX) / pxPerSec);
		// Alt maintenu : pas d'aimantation aux autres blocs (seulement au pas de 0,05 s).
		// Sans les blocs qui dépendent de celui-ci (« après un autre bloc ») : ils bougent avec lui, leur bord
		// fuirait pendant qu'on s'en approche.
		const draggedId = drag.id;
		drag.moved ||= Math.abs(e.clientX - drag.startX) > 3;
		// Les autres blocs de la sélection bougent avec lui : ils ne servent pas de repère.
		const group = selectedIds.has(draggedId) ? selectedIds : new Set([draggedId]);
		const others = e.altKey
			? []
			: blocks.filter((b) => !group.has(b.id) && !wouldCycle(blocks, draggedId, b.id));
		if (drag.mode === 'move') {
			const startSnap = snapToEdges(raw, others);
			const endSnap = snapToEdges(raw + block.duration, others);
			const value =
				startSnap !== null ? startSnap : endSnap !== null ? endSnap - block.duration : snap(raw);
			onMove(drag.id, Math.max(0, value));
			// Changement de piste : la couche unique des blocs garde l'élément (donc la capture du pointeur).
			if (layerEl && tracks.length > 0 && group.size === 1) {
				const index = Math.floor((e.clientY - layerEl.getBoundingClientRect().top) / LANE_H);
				const target = tracks[Math.min(Math.max(index, 0), tracks.length - 1)];
				if (target.id !== block.track_id) onChangeTrack(block.id, target.id);
			}
		} else {
			const endSnap = snapToEdges(block.start + raw, others);
			onResize(drag.id, Math.max(0, endSnap !== null ? endSnap - block.start : snap(raw)));
		}
	}

	function endDrag() {
		if (drag && !drag.moved && !drag.additive && selectedIds.size > 1) onSelect(drag.id);
		drag = null;
	}

	// Sélection au lasso : glisser sur le fond d'une piste trace un rectangle ; les blocs qu'il touche
	// sont sélectionnés (Maj/⌘ : ajoutés à la sélection existante).
	let lasso = $state<{ x0: number; y0: number; x1: number; y1: number } | null>(null);
	let lassoBase: string[] = [];
	let lassoMoved = $state(false);

	function pointInLayer(e: PointerEvent) {
		const rect = layerEl!.getBoundingClientRect();
		return { x: e.clientX - rect.left, y: e.clientY - rect.top };
	}

	function startLasso(e: PointerEvent) {
		if (e.button !== 0 || !layerEl) return;
		(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
		const { x, y } = pointInLayer(e);
		lasso = { x0: x, y0: y, x1: x, y1: y };
		lassoBase = e.shiftKey || e.metaKey || e.ctrlKey ? [...selectedIds] : [];
		lassoMoved = false;
	}

	function moveLasso(e: PointerEvent) {
		if (!lasso || !layerEl) return;
		const { x, y } = pointInLayer(e);
		lasso = { ...lasso, x1: x, y1: y };
		if (!lassoMoved && Math.hypot(x - lasso.x0, y - lasso.y0) < 4) return;
		lassoMoved = true;
		const [left, right] = [Math.min(lasso.x0, x), Math.max(lasso.x0, x)];
		const [top, bottom] = [Math.min(lasso.y0, y), Math.max(lasso.y0, y)];
		const hit = blocksInRect(
			blocks,
			tracks,
			{ left, right, top, bottom },
			{ pxPerSec, laneHeight: LANE_H, minBlockPx: MIN_BLOCK_PX, blockTop: BLOCK_TOP }
		);
		onSelectMany([...new Set([...lassoBase, ...hit])]);
	}

	function endLasso() {
		lasso = null;
	}

	function clickLane() {
		// Le clic qui suit un lasso ne doit pas vider la sélection qu'il vient de faire.
		if (!lassoMoved) onSelect(null);
		lassoMoved = false;
	}

	function timeAt(e: MouseEvent): number {
		const rect = (e.currentTarget as HTMLElement).getBoundingClientRect();
		return Math.max(0, snap((e.clientX - rect.left) / pxPerSec));
	}
</script>

<div class="timeline" bind:this={rootEl} role="application" aria-label="Timeline de la séquence">
	<div class="row ruler-row">
		<div class="header corner">Pistes</div>
		<div
			class="ruler"
			style:width="{width}px"
			role="slider"
			tabindex="-1"
			aria-label="Position de lecture"
			aria-valuenow={playhead}
			onclick={(e) => onSeek(timeAt(e))}
			onkeydown={() => {}}
		>
			{#each ticks as t (t)}
				<span class="tick" style:left="{t * pxPerSec}px">{formatTime(t)}</span>
			{/each}
		</div>
	</div>

	{#each tracks as track (track.id)}
		<div class="row">
			<div class="header" class:muted={track.muted}>
				<input
					class="track-name"
					value={track.name}
					aria-label="Nom de la piste"
					oninput={(e) => onTrackRename(track.id, e.currentTarget.value)}
				/>
				<button
					type="button"
					class="mini"
					class:on={track.muted}
					title={track.muted ? 'Piste muette : réactiver' : 'Rendre la piste muette'}
					onclick={() => onTrackToggleMute(track.id)}>M</button
				>
				<button
					type="button"
					class="mini"
					title={blocks.some((b) => b.track_id === track.id)
						? 'Supprime d’abord les blocs de cette piste'
						: 'Supprimer la piste'}
					disabled={blocks.some((b) => b.track_id === track.id)}
					onclick={() => onTrackDelete(track.id)}>✕</button
				>
			</div>
			<div
				class="lane"
				class:muted={track.muted}
				style:width="{width}px"
				role="presentation"
				onpointerdown={startLasso}
				onpointermove={moveLasso}
				onpointerup={endLasso}
				onclick={clickLane}
				ondblclick={(e) => onAddAt(track.id, timeAt(e))}
			></div>
		</div>
	{/each}

	<!-- Une couche unique pour tous les blocs (pas un conteneur par piste) : glisser un bloc vers une
	     autre piste ne recrée pas son élément, donc la capture du pointeur tient. -->
	<div
		class="layer"
		bind:this={layerEl}
		style:left="{HEADER_W}px"
		style:top="{RULER_H}px"
		style:width="{width}px"
		style:height="{tracks.length * LANE_H}px"
	>
		{#each blocks as block (block.id)}
			{@const trackIndex = tracks.findIndex((t) => t.id === block.track_id)}
			{#if trackIndex >= 0}
				{@const track = tracks[trackIndex]}
				{@const wave =
					block.type === 'audio_output' ? waveforms[String(block.config.file ?? '')] : undefined}
				<div
					class="block"
					class:selected={selectedIds.has(block.id)}
					class:fired={firedIds.has(block.id)}
					class:instant={block.duration === 0}
					class:relative={block.timing_mode === 'relative'}
					class:muted={track.muted}
					style:left="{block.start * pxPerSec}px"
					style:top="{trackIndex * LANE_H + BLOCK_TOP}px"
					style:width="{Math.max(block.duration * pxPerSec, MIN_BLOCK_PX)}px"
					style:--block-color={blockColor(block, track)}
					role="button"
					tabindex="0"
					title="{blockLabel(block)} — {formatTime(block.start)}"
					onpointerdown={(e) => startDrag(e, block, 'move')}
					onpointermove={moveDrag}
					onpointerup={endDrag}
					onclick={(e) => e.stopPropagation()}
					ondblclick={(e) => e.stopPropagation()}
					onkeydown={(e) => e.key === 'Enter' && onSelect(block.id)}
				>
					{#if wave && block.duration > 0}
						<svg
							class="wave"
							viewBox="0 0 {wave.length} 2"
							preserveAspectRatio="none"
							aria-hidden="true"
						>
							{#each wave as peak, i (i)}
								<rect x={i} y={1 - peak} width="0.8" height={Math.max(peak * 2, 0.06)} />
							{/each}
						</svg>
					{/if}
					<span class="label">{blockLabel(block)}</span>
					{#if block.duration > 0}
						<span
							class="resize"
							role="separator"
							aria-label="Ajuster la durée"
							onpointerdown={(e) => startDrag(e, block, 'resize')}
							onpointermove={moveDrag}
							onpointerup={endDrag}
						></span>
					{/if}
				</div>
			{/if}
		{/each}
	</div>

	{#if lasso && lassoMoved}
		<div
			class="lasso"
			style:left="{HEADER_W + Math.min(lasso.x0, lasso.x1)}px"
			style:top="{RULER_H + Math.min(lasso.y0, lasso.y1)}px"
			style:width="{Math.abs(lasso.x1 - lasso.x0)}px"
			style:height="{Math.abs(lasso.y1 - lasso.y0)}px"
		></div>
	{/if}

	<div
		class="playhead"
		style:left="{HEADER_W + playhead * pxPerSec}px"
		style:height="calc(100% - 0px)"
	></div>
</div>

<style>
	.timeline {
		position: relative;
		display: inline-block;
		min-width: 100%;
		background: var(--surface-1);
	}
	.row {
		display: flex;
		border-bottom: 1px solid var(--border-subtle);
	}
	.header {
		position: sticky;
		left: 0;
		z-index: 3;
		flex: 0 0 176px;
		/* min-width:auto (défaut d'un item flex) laisserait la largeur intrinsèque du champ de nom élargir la cellule. */
		min-width: 0;
		overflow: hidden;
		display: flex;
		align-items: center;
		gap: 4px;
		padding: 0 8px;
		background: var(--surface-2);
		border-right: 1px solid var(--border-visible);
	}
	.header.muted {
		opacity: 0.55;
	}
	.corner {
		font-size: 11px;
		text-transform: uppercase;
		letter-spacing: 0.06em;
		color: var(--text-hint);
	}
	.track-name {
		flex: 1;
		min-width: 0;
		width: 0;
		background: transparent;
		border: 1px solid transparent;
		border-radius: 4px;
		color: var(--text-primary);
		font-size: 13px;
		padding: 3px 4px;
	}
	.track-name:hover,
	.track-name:focus {
		border-color: var(--border-visible);
		outline: none;
	}
	.mini {
		width: 22px;
		height: 22px;
		padding: 0;
		border: 1px solid var(--border-visible);
		border-radius: 4px;
		background: var(--surface-3);
		color: var(--text-secondary);
		font-size: 11px;
	}
	.mini.on {
		background: var(--orange-soft);
		color: var(--orange);
		border-color: var(--orange);
	}
	.mini:disabled {
		opacity: 0.35;
		cursor: not-allowed;
	}
	.ruler-row .header {
		height: 28px;
	}
	.ruler {
		position: relative;
		height: 28px;
		cursor: pointer;
		background: var(--surface-2);
	}
	.tick {
		position: absolute;
		top: 0;
		bottom: 0;
		padding-left: 4px;
		border-left: 1px solid var(--border-visible);
		font: 11px/28px var(--font-mono);
		color: var(--text-hint);
		pointer-events: none;
	}
	.lane {
		position: relative;
		height: 46px; /* + 1 px de bordure de ligne = LANE_H */
		background-image: linear-gradient(to right, var(--border-subtle) 1px, transparent 1px);
		background-size: 70px 100%;
	}
	.lane.muted {
		opacity: 0.45;
	}
	.lasso {
		position: absolute;
		border: 1px solid var(--accent);
		background: var(--accent-soft);
		pointer-events: none;
		z-index: 3;
	}
	.layer {
		position: absolute;
		z-index: 1;
		pointer-events: none; /* seuls les blocs captent le pointeur ; le reste laisse passer vers les pistes */
	}
	.block {
		position: absolute;
		pointer-events: auto;
		height: 34px;
		display: flex;
		align-items: center;
		padding: 0 8px;
		border-radius: 6px;
		background: color-mix(in srgb, var(--block-color) 30%, var(--surface-2));
		border: 1px solid var(--block-color);
		color: var(--text-primary);
		font-size: 12px;
		cursor: grab;
		touch-action: none;
		user-select: none;
		overflow: hidden;
		transition: box-shadow 0.15s;
	}
	.block.muted {
		opacity: 0.45;
	}
	.wave {
		position: absolute;
		inset: 0;
		width: 100%;
		height: 100%;
		fill: color-mix(in srgb, var(--block-color) 70%, white);
		opacity: 0.45;
		pointer-events: none;
	}
	.block.relative {
		border-style: dashed;
	}
	.block.instant {
		padding: 0;
		justify-content: center;
		border-radius: 999px;
	}
	.block.instant .label {
		display: none;
	}
	.block.selected {
		box-shadow:
			0 0 0 2px var(--accent),
			var(--shadow-card);
		z-index: 2;
	}
	.block.fired {
		background: color-mix(in srgb, var(--block-color) 65%, var(--surface-2));
	}
	.label {
		position: relative;
		z-index: 1;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
		pointer-events: none;
	}
	.resize {
		position: absolute;
		top: 0;
		right: 0;
		bottom: 0;
		width: 8px;
		cursor: ew-resize;
		background: color-mix(in srgb, var(--block-color) 55%, transparent);
	}
	.playhead {
		position: absolute;
		top: 0;
		width: 2px;
		margin-left: -1px;
		background: var(--red);
		z-index: 4;
		pointer-events: none;
	}
</style>

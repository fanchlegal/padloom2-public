<script lang="ts">
	import type { SequencesLive } from '../../live';
	import { EMPTY_LIVE, type WidgetProps } from '$lib/widgets/contract';

	// `sequences` absent = éditeur de vue : simple aperçu, sans données de lecture.
	// Séquence affichée : celle du réglage `style.sequence_id`, sinon la dernière qui a émis un tick.
	let { widget, live = EMPTY_LIVE }: WidgetProps = $props();
	// La part de ce pack dans l'état live (cf. `packs/sequences/live.ts`).
	const seq = $derived(
		(live.pack.sequences ?? { list: [], runs: {}, lastId: null }) as SequencesLive
	);
	const sequences = $derived(seq.list);
	const sequenceRuns = $derived(seq.runs);
	const lastSequenceId = $derived(seq.lastId);

	const TRACK_COLORS = ['#00e5ff', '#b06cff', '#ff6c3e', '#39e07a', '#ffd93d'];

	const fixedId = $derived((widget.style.sequence_id as number | undefined) ?? null);
	const shownId = $derived(
		fixedId ?? (lastSequenceId !== null && sequenceRuns[lastSequenceId] ? lastSequenceId : null)
	);
	const sequence = $derived(sequences?.find((s) => s.id === shownId));
	const run = $derived(shownId !== null ? sequenceRuns[shownId] : undefined);
	const duration = $derived(
		run?.total || sequence?.blocks.reduce((max, b) => Math.max(max, b.start + b.duration), 0) || 0
	);
	const position = $derived(run?.position ?? 0);

	const pct = (seconds: number) => (duration > 0 ? Math.min(100, (seconds / duration) * 100) : 0);

	function fmt(seconds: number): string {
		const s = Math.max(0, Math.floor(seconds));
		return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
	}
</script>

<div class="seqmonitor" class:running={run && !run.paused}>
	{#if !sequences}
		<div class="empty">{widget.style.label || 'Moniteur de séquence'}</div>
	{:else if !sequence}
		<div class="empty">Aucune séquence en cours</div>
	{:else}
		<div class="header">
			<span class="dot" class:live={run && !run.paused}></span>
			<span class="name">{sequence.name}</span>
			<span class="time">{run?.paused ? '⏸ ' : ''}{fmt(position)} / {fmt(duration)}</span>
		</div>
		<div class="tracks">
			{#each sequence.tracks as track, i (track.id)}
				<div
					class="lane"
					class:muted={track.muted}
					style="--c: {track.color || TRACK_COLORS[i % TRACK_COLORS.length]}"
				>
					<span class="lane-name">{track.name}</span>
					{#each sequence.blocks.filter((b) => b.track_id === track.id) as block (block.id)}
						<div
							class="block"
							class:fired={block.id === run?.fired}
							style="left: {pct(block.start)}%; width: {Math.max(0.6, pct(block.duration))}%"
							title={block.name}
						></div>
					{/each}
				</div>
			{/each}
			{#if run}<div class="playhead" style="left: {pct(position)}%"></div>{/if}
		</div>
	{/if}
</div>

<style>
	.seqmonitor {
		width: 100%;
		height: 100%;
		background: var(--surface-1);
		border: 1px solid var(--border-subtle);
		border-radius: 8px;
		display: flex;
		flex-direction: column;
		padding: 6px 8px;
		box-sizing: border-box;
		overflow: hidden;
		user-select: none;
	}
	.seqmonitor.running {
		border-color: color-mix(in srgb, var(--red) 50%, transparent);
	}
	.empty {
		flex: 1;
		display: flex;
		align-items: center;
		justify-content: center;
		font-size: 11px;
		color: var(--text-hint);
		text-align: center;
	}
	.header {
		display: flex;
		align-items: center;
		gap: 6px;
		font-size: 10px;
		color: var(--text-secondary);
		flex-shrink: 0;
		margin-bottom: 4px;
	}
	.dot {
		width: 6px;
		height: 6px;
		border-radius: 50%;
		background: var(--text-hint);
		flex-shrink: 0;
	}
	.dot.live {
		background: var(--red);
		animation: blink 1.2s ease-in-out infinite;
	}
	@keyframes blink {
		50% {
			opacity: 0.2;
		}
	}
	.name {
		flex: 1;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
		color: var(--text-primary);
	}
	.time {
		font-family: var(--font-mono);
		flex-shrink: 0;
	}
	.tracks {
		position: relative;
		flex: 1;
		min-height: 0;
		display: flex;
		flex-direction: column;
		gap: 2px;
		overflow-y: auto;
	}
	.lane {
		position: relative;
		flex-shrink: 0;
		height: 16px;
		background: var(--surface-2);
		border-radius: 2px;
	}
	.lane.muted {
		opacity: 0.35;
	}
	.lane-name {
		position: absolute;
		top: 1px;
		left: 4px;
		font-size: 8px;
		color: var(--text-secondary);
		z-index: 1;
		white-space: nowrap;
		pointer-events: none;
	}
	.block {
		position: absolute;
		top: 2px;
		bottom: 2px;
		border-radius: 2px;
		background: color-mix(in srgb, var(--c) 55%, transparent);
		border-left: 2px solid var(--c);
	}
	.block.fired {
		box-shadow: 0 0 6px var(--c);
		filter: brightness(2);
	}
	.playhead {
		position: absolute;
		top: 0;
		bottom: 0;
		width: 2px;
		background: var(--red);
		pointer-events: none;
	}
</style>

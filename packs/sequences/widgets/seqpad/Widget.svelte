<script lang="ts">
	import type { SequencesLive } from '../../live';
	import { EMPTY_LIVE, type WidgetProps } from '$lib/widgets/contract';
	import { padState } from './state';

	// Un pad comme celui du pack `base` (son flow tourne à l'appui), qui s'allume tant que SA
	// séquence (`style.sequence_id`) figure dans les lectures en cours de ce pack. Fin naturelle,
	// Stop, Panic, autre acte : la séquence quitte `runs` (`sequence_finished`), le pad s'éteint
	// sans qu'aucun bloc n'ait à le remettre. Après rechargement, il se rallume au tick suivant.
	let { widget, live = EMPTY_LIVE }: WidgetProps = $props();
	const runs = $derived(
		((live.pack.sequences as SequencesLive | undefined)?.runs ?? {}) as SequencesLive['runs']
	);
	const shown = $derived(padState(runs, widget.style.sequence_id as number | undefined));
	const color = $derived(
		shown.state === 'playing'
			? ((widget.style.color_playing as string | undefined) ?? '#22c55e')
			: shown.state === 'paused'
				? '#f59e0b'
				: (widget.style.color as string | undefined)
	);
</script>

<div class="pad" class:on={shown.state !== 'idle'} style:background={color ?? null}>
	{widget.style.label ?? 'Pad de séquence'}
	{#if shown.state !== 'idle'}
		<span class="progress" style:width="{shown.progress * 100}%"></span>
	{/if}
</div>

<style>
	.pad {
		position: relative;
		width: 100%;
		height: 100%;
		display: flex;
		align-items: center;
		justify-content: center;
		border-radius: 8px;
		background: var(--surface-3);
		font-size: 12px;
		font-weight: 600;
		text-align: center;
		padding: 6px;
		user-select: none;
		overflow: hidden;
	}
	.pad.on {
		color: #111;
		box-shadow: 0 0 0 2px #fff inset;
	}
	.progress {
		position: absolute;
		left: 0;
		bottom: 0;
		height: 4px;
		background: rgba(0, 0, 0, 0.45);
	}
</style>

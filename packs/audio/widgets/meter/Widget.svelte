<script lang="ts">
	import type { AudioLive } from '../../live';
	import { EMPTY_LIVE, type WidgetProps } from '$lib/widgets/contract';
	import { onDestroy, onMount } from 'svelte';

	// Repris de padloom v1 (VU-mètre) — surveille le canal audio (style.channel,
	// "principal" par défaut) plutôt qu'un widget précis : plus simple, et c'est
	// déjà le nom que l'utilisateur donne aux canaux dans les blocs audio_output.
	let { widget, live = EMPTY_LIVE }: WidgetProps = $props();

	// Meter surveille un GROUPE de lecture (style.channel, « principal » par défaut) plutôt qu'un
	// widget précis : il affiche le dernier niveau connu sur ce groupe, peu importe quel widget a
	// déclenché la lecture. Résolu ici et plus dans le composant de rendu générique (R2) — c'est
	// une règle propre à ce widget, le noyau n'a pas à la connaître.
	// La part de ce pack dans l'état live (cf. `packs/audio/live.ts`) — c'est le pack qui en
	// connaît la forme, pas le noyau.
	const audio = $derived((live.pack.audio ?? { progress: {}, stack: [] }) as AudioLive);

	const level = $derived(
		Object.values(audio.progress).find(
			(p) => p.channel === ((widget.style.channel as string) ?? 'principal') && !p.finished
		)?.level ?? 0
	);

	const orientation = $derived((widget.style.orientation as string) ?? 'vertical');
	const isVertical = $derived(orientation !== 'horizontal');
	const label = $derived(widget.style.label ?? '');
	const color = $derived((widget.style.color as string) || 'var(--accent)');

	// Lissage attaque rapide / relâche lente + tenue du pic, comme v1. L'attaque n'est pas
	// instantanée : à 60 images par seconde pour 20 valeurs reçues, sauter d'un coup se voit
	// comme un clignotement. 0,5 par image = 87 % atteints en 3 images, soit une montée qui se
	// lit comme immédiate sans marche d'escalier.
	const ATTACK = 0.5;
	const RELEASE = 0.88;

	let displayLevel = $state(0);
	let peakLevel = $state(0);
	let peakTimer: ReturnType<typeof setTimeout> | undefined;
	let frame = 0;

	function tick() {
		if (level > displayLevel) {
			displayLevel += (level - displayLevel) * ATTACK;
		} else if (displayLevel > 0.001) {
			displayLevel *= RELEASE;
		} else {
			displayLevel = 0;
		}
		if (level > peakLevel) {
			peakLevel = level;
			clearTimeout(peakTimer);
			peakTimer = setTimeout(() => (peakLevel = 0), 1200);
		}
		frame = requestAnimationFrame(tick);
	}

	onMount(() => {
		frame = requestAnimationFrame(tick);
	});
	onDestroy(() => {
		cancelAnimationFrame(frame);
		clearTimeout(peakTimer);
	});

	function levelColor(l: number): string {
		if (l > 0.85) return 'var(--red)';
		if (l > 0.6) return 'var(--orange, var(--accent))';
		return color;
	}
</script>

<div class="meter" class:horizontal={!isVertical}>
	<div class="track">
		{#if isVertical}
			<div
				class="fill vertical"
				style:height="{displayLevel * 100}%"
				style:background={levelColor(displayLevel)}
			></div>
			{#if peakLevel > 0}
				<div
					class="peak vertical"
					style:bottom="{peakLevel * 100}%"
					style:background={levelColor(peakLevel)}
				></div>
			{/if}
		{:else}
			<div
				class="fill horizontal"
				style:width="{displayLevel * 100}%"
				style:background={levelColor(displayLevel)}
			></div>
			{#if peakLevel > 0}
				<div
					class="peak horizontal"
					style:left="{peakLevel * 100}%"
					style:background={levelColor(peakLevel)}
				></div>
			{/if}
		{/if}
	</div>
	{#if label}
		<div class="label">{label}</div>
	{/if}
</div>

<style>
	.meter {
		width: 100%;
		height: 100%;
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 4px;
		background: var(--surface-3);
		border: 1px solid var(--border-subtle);
		border-radius: 8px;
		padding: 6px;
		box-sizing: border-box;
		overflow: hidden;
	}
	.meter.horizontal {
		justify-content: center;
	}
	.track {
		flex: 1;
		width: 100%;
		background: var(--surface-1);
		border: 1px solid var(--border-subtle);
		border-radius: 3px;
		position: relative;
		overflow: hidden;
		min-height: 0;
	}
	.meter.horizontal .track {
		height: 24px;
		flex: none;
	}
	.fill.vertical {
		position: absolute;
		bottom: 0;
		left: 0;
		right: 0;
		transition:
			height 0.04s linear,
			background 0.1s;
	}
	.fill.horizontal {
		position: absolute;
		top: 0;
		bottom: 0;
		left: 0;
		transition:
			width 0.04s linear,
			background 0.1s;
	}
	.peak.vertical {
		position: absolute;
		left: 0;
		right: 0;
		height: 2px;
		opacity: 0.9;
	}
	.peak.horizontal {
		position: absolute;
		top: 0;
		bottom: 0;
		width: 2px;
		opacity: 0.9;
	}
	.label {
		font-size: 10px;
		color: var(--text-hint);
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
		flex-shrink: 0;
	}
</style>

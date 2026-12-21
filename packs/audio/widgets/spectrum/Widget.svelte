<script lang="ts">
	import { groupBands, BAND_COUNT, type AudioLive } from '../../live';
	import { EMPTY_LIVE, type WidgetProps } from '$lib/widgets/contract';
	import { onDestroy, onMount } from 'svelte';

	// Même principe que le Vumètre, plusieurs fois : il surveille un GROUPE de lecture
	// (style.channel, « principal » par défaut) et affiche le dernier spectre connu sur ce
	// groupe. Volontairement un widget distinct plutôt qu'une option du Vumètre — un vumètre
	// et un spectre ne se lisent pas de la même façon et ne se dimensionnent pas pareil.
	//
	// ATTENTION, à une colonne ce widget RESSEMBLE au Vumètre sans dire la même chose : le
	// Vumètre lit le pic réel des échantillons, mesuré dans le callback audio, là où une
	// colonne de spectre lit l'énergie d'une FFT passée par un plancher en dB et une
	// inclinaison. Les deux widgets restent nécessaires.
	let { widget, live = EMPTY_LIVE }: WidgetProps = $props();

	const audio = $derived((live.pack.audio ?? { progress: {}, stack: [] }) as AudioLive);

	const bands = $derived(
		Object.values(audio.progress).find(
			(p) => p.channel === ((widget.style.channel as string) ?? 'principal') && !p.finished
		)?.bands ?? []
	);

	const columns = $derived(
		Math.min(BAND_COUNT, Math.max(1, Math.round(Number(widget.style.columns ?? 10))))
	);

	// Le serveur mesure 30 tiers d'octave ; on les regroupe en `columns` barres. Le regroupement
	// vit dans `live.ts` parce que les pads en font autant, côté serveur.
	const grouped = $derived(groupBands(bands, columns));

	const label = $derived(widget.style.label ?? '');
	const color = $derived((widget.style.color as string) || 'var(--accent)');

	// Attaque rapide, relâche lente, et tenue du pic — sans ça le spectre clignote au lieu de
	// danser. Repris du Vumètre, par colonne. L'attaque n'est pas instantanée : l'écran redessine
	// à 60 images par seconde pour 20 valeurs reçues, et sauter d'un coup se voit.
	const ATTACK = 0.5;
	const RELEASE = 0.86;

	let displayed = $state<number[]>([]);
	let peaks = $state<number[]>([]);
	let peakAge: number[] = [];
	let frame = 0;

	function tick() {
		const targets = grouped;
		if (displayed.length !== targets.length) {
			// Le nombre de colonnes vient de changer dans l'inspecteur : on repart de zéro.
			displayed = targets.map(() => 0);
			peaks = targets.map(() => 0);
			peakAge = targets.map(() => 0);
		}
		const next = [...displayed];
		const nextPeaks = [...peaks];
		for (let i = 0; i < next.length; i++) {
			const target = targets[i] ?? 0;
			next[i] =
				target > next[i]
					? next[i] + (target - next[i]) * ATTACK
					: next[i] > 0.001
						? next[i] * RELEASE
						: 0;
			if (next[i] >= nextPeaks[i]) {
				nextPeaks[i] = next[i];
				peakAge[i] = 0;
			} else if (++peakAge[i] > 25) {
				nextPeaks[i] = Math.max(0, nextPeaks[i] - 0.02);
			}
		}
		displayed = next;
		peaks = nextPeaks;
		frame = requestAnimationFrame(tick);
	}

	onMount(() => {
		frame = requestAnimationFrame(tick);
	});
	onDestroy(() => cancelAnimationFrame(frame));

	function levelColor(l: number): string {
		if (l > 0.85) return 'var(--red)';
		if (l > 0.6) return 'var(--orange, var(--accent))';
		return color;
	}
</script>

<div class="spectrum">
	<!-- L'espace entre les barres se resserre quand elles se multiplient : à 30 colonnes dans un
	     widget étroit, 2 px d'écart prennent plus de place que les barres elles-mêmes. -->
	<div class="bars" style:gap="{columns > 16 ? 1 : 2}px">
		{#each displayed as level, i (i)}
			<div class="track">
				<div class="fill" style:height="{level * 100}%" style:background={levelColor(level)}></div>
				{#if peaks[i] > 0}
					<div
						class="peak"
						style:bottom="{peaks[i] * 100}%"
						style:background={levelColor(peaks[i])}
					></div>
				{/if}
			</div>
		{/each}
	</div>
	{#if label}
		<div class="label">{label}</div>
	{/if}
</div>

<style>
	.spectrum {
		width: 100%;
		height: 100%;
		display: flex;
		flex-direction: column;
		gap: 4px;
		background: var(--surface-3);
		border: 1px solid var(--border-subtle);
		border-radius: 8px;
		padding: 6px;
		box-sizing: border-box;
		overflow: hidden;
	}
	/* Les barres sont séparées par un espace, pas par une bordure : le fond noir de `.bars`
	   apparaît entre elles. Une bordure par colonne faisait trente petits vumètres encadrés côte
	   à côte ; sans aucun écart, les barres se collaient en un seul pâté. */
	.bars {
		flex: 1;
		min-height: 0;
		display: flex;
		background: #000;
		border-radius: 3px;
		overflow: hidden;
	}
	.track {
		flex: 1;
		min-width: 0;
		position: relative;
		background: var(--surface-1);
		overflow: hidden;
	}
	.fill {
		position: absolute;
		bottom: 0;
		left: 0;
		right: 0;
		transition:
			height 0.04s linear,
			background 0.1s;
	}
	.peak {
		position: absolute;
		left: 0;
		right: 0;
		height: 2px;
		opacity: 0.9;
	}
	.label {
		font-size: 10px;
		color: var(--text-hint);
		text-align: center;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
		flex-shrink: 0;
	}
</style>

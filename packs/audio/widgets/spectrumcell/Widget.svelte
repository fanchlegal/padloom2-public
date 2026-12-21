<script lang="ts">
	import { groupBands, type AudioLive } from '../../live';
	import { EMPTY_LIVE, type WidgetProps } from '$lib/widgets/contract';

	// Une case d'un spectre en barres : elle regarde UNE colonne et s'allume à partir d'UN palier.
	// Huit cases empilées font une barre, dix colonnes font le spectre. Volontairement bête —
	// c'est la pose sur la grille qui dessine, pas un réglage caché.
	//
	// À l'écran, la case se peint toute seule depuis l'état live. Sur le contrôleur physique,
	// c'est `packs/audio/pads.py` qui pousse la même couleur, en un seul message pour toute la
	// grille : un envoi par case ferait décrocher l'appareil.
	let { widget, live = EMPTY_LIVE }: WidgetProps = $props();

	const audio = $derived((live.pack.audio ?? { progress: {}, stack: [] }) as AudioLive);

	const bands = $derived(
		Object.values(audio.progress).find(
			(p) => p.channel === ((widget.style.channel as string) ?? 'principal') && !p.finished
		)?.bands ?? []
	);

	const columns = $derived(Number(widget.style.columns ?? 8));
	const column = $derived(Number(widget.style.column ?? 1));
	const step = $derived(Number(widget.style.step ?? 1));
	// Même regroupement que le widget Spectre, et que `pads.py` pour la LED : le serveur mesure
	// 30 tiers d'octave, la grille en montre `columns`.
	const lit = $derived((groupBands(bands, columns)[column - 1] ?? 0) >= step / 8);
	const background = $derived(
		lit
			? (widget.style.on_color as string) || '#22c55e'
			: (widget.style.color as string) || '#1a1a1a'
	);
</script>

<div class="cell" style:background></div>

<style>
	.cell {
		width: 100%;
		height: 100%;
		border: 1px solid var(--border-subtle);
		border-radius: 4px;
		box-sizing: border-box;
		transition: background 0.06s linear;
	}
</style>

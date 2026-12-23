<script lang="ts">
	import { EMPTY_LIVE, type WidgetProps } from '$lib/widgets/contract';

	let { widget, live = EMPTY_LIVE }: WidgetProps = $props();
	const liveColor = $derived(live.color);
	// Diffusions `audio_progress` (DEC-39), indexées par widget_id — un pad `audio_bank_play`
	// (AUDIO-BANK-01) diffuse toujours SON PROPRE widget_id en jouant, donc `audioProgress[widget.id]`
	// suffit à savoir si CE pad joue/est en pause, sans nouveau canal de diffusion.
	// Le pad lit la part du pack audio S'IL y en a une : sans ce pack, il retombe simplement
	// sur sa couleur configurée. Un pack n'importe pas un autre pack, mais une part d'état est
	// une donnée, pas du code — la lire quand elle existe reste sans dépendance.
	const audioProgress = $derived(
		((live.pack.audio as { progress?: Record<number, { paused: boolean; finished?: boolean }> })
			?.progress ?? {}) as Record<number, { paused: boolean; finished?: boolean }>
	);

	const label = $derived(widget.style.label ?? 'Pad');
	// Un pad "banque de chansons" (bloc `audio_bank_play`) n'a pas de champ dédié dans `style` : il
	// se reconnaît juste au fait que SON PROPRE widget_id apparaît dans `audioProgress` (il ne peut
	// y apparaître que via son propre bloc, cf. AUDIO-BANK-01/DEC-73). Rouge en lecture, orange en
	// pause ; sinon retombe sur sa couleur configurée ("assignée", ex. bleu clair), comme les autres pads.
	const bankProgress = $derived(audioProgress[widget.id]);
	const bankState = $derived(
		bankProgress && !bankProgress.finished
			? bankProgress.paused
				? 'paused'
				: 'playing'
			: undefined
	);
	const color = $derived(
		liveColor ??
			(bankState === 'playing'
				? '#ef4444'
				: bankState === 'paused'
					? '#f59e0b'
					: widget.style.color)
	);
</script>

<div class="pad" style:--fond={color ?? null}>
	{label}
</div>

<style>
	.pad {
		width: 100%;
		height: 100%;
		display: flex;
		align-items: center;
		justify-content: center;
		border-radius: 8px;
		--fond: var(--surface-3);
		background: var(--fond);
		/* Texte sombre sur un fond clair, clair sinon : 65 est la clarté du fond (0 à 100) où l'on bascule.
		   Un navigateur d'avant 2024 ignore la règle et garde le texte d'avant. */
		color: lab(from var(--fond) clamp(7, (65 - l) * 1000, 94) 0 0);
		font-size: 12px;
		font-weight: 600;
		text-align: center;
		padding: 6px;
		user-select: none;
	}
</style>

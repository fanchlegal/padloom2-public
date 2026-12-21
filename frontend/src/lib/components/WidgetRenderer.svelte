<script lang="ts">
	import { EMPTY_LIVE, type LiveState } from '$lib/widgets/contract';
	import { widgetOf } from '$lib/widgets/registry';
	import type { Widget } from '$lib/types';

	// Résolution par registre, plus une branche par sorte de widget (cf. tâche R2).
	// Ce composant ne sait plus ce qu'est un pad, une fixture ou un canal audio : il
	// passe le même jeu de props à tout le monde et chaque widget y prend son dû.
	// Avant R2 il portait 14 props dont 7 purement domaine, qu'il fallait faire
	// descendre depuis chaque page pour les widgets qui en avaient besoin.
	let {
		widget,
		interactive = false,
		live = EMPTY_LIVE,
		onChange,
		onTrigger
	}: {
		widget: Widget;
		interactive?: boolean;
		live?: LiveState;
		onChange?: (payload: Record<string, unknown>) => void;
		onTrigger?: () => void;
	} = $props();

	const registered = $derived(widgetOf(widget.kind));
</script>

{#if registered}
	{@const Widget = registered.component}
	<Widget {widget} {interactive} {live} {onChange} {onTrigger} />
{:else}
	<!-- Sorte inconnue : widget posé par une version plus récente, ou dossier de pack
	     retiré. On le montre plutôt que de laisser un trou silencieux dans la vue. -->
	<div class="unsupported">{widget.kind}</div>
{/if}

<style>
	.unsupported {
		width: 100%;
		height: 100%;
		display: flex;
		align-items: center;
		justify-content: center;
		font-size: 11px;
		color: var(--text-hint);
		border: 1px dashed var(--border-visible);
		border-radius: 8px;
	}
</style>

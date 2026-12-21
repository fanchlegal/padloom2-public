<script lang="ts">
	import { onDestroy } from 'svelte';
	import { EMPTY_LIVE, type WidgetProps } from '$lib/widgets/contract';

	// Widget ajouté pour prouver l'invariant 2 (cf. tâche R2) : un dossier, deux fichiers,
	// zéro ligne modifiée dans le noyau — ni enum, ni migration, ni branche de rendu, ni
	// branche d'inspecteur, ni entrée de palette.
	//
	// ponytail: pas d'attribut `sandbox`. Le seul « allow-scripts allow-same-origin » qui
	// laisserait fonctionner un flux de caméra ou un tableau de bord n'isole plus rien de
	// toute façon, et l'opérateur tape lui-même l'adresse sur un outil de régie en LAN qui
	// exécute déjà du Python de confiance sans bac à sable (DEC-01). À revoir le jour où
	// padloom2 est exposé plus largement.

	let { widget, live = EMPTY_LIVE }: WidgetProps = $props();

	const url = $derived((widget.style.url as string) ?? '');
	const label = $derived((widget.style.label as string) ?? '');

	// Rechargement périodique : on force le remontage de l'iframe via une clé plutôt que
	// de toucher à son `src`, qui empilerait des entrées dans l'historique du navigateur.
	let tick = $state(0);
	let timer: ReturnType<typeof setInterval> | undefined;

	$effect(() => {
		const seconds = Number(widget.style.refresh ?? 0);
		clearInterval(timer);
		if (seconds > 0) timer = setInterval(() => (tick += 1), seconds * 1000);
	});

	onDestroy(() => clearInterval(timer));
</script>

<div class="web">
	{#if url}
		{#key `${url}:${tick}`}
			<iframe src={url} title={label || 'Page web'}></iframe>
		{/key}
	{:else}
		<span class="empty">{label || 'Page web'} — aucune adresse</span>
	{/if}
</div>

<style>
	.web {
		width: 100%;
		height: 100%;
		border-radius: 8px;
		overflow: hidden;
		background: var(--surface-3);
		display: flex;
		align-items: center;
		justify-content: center;
	}
	iframe {
		width: 100%;
		height: 100%;
		border: 0;
	}
	.empty {
		font-size: 11px;
		color: var(--text-hint);
		text-align: center;
		padding: 0 8px;
	}
</style>

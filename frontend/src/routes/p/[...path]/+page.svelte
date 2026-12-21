<script lang="ts">
	import { page } from '$app/state';
	import { resolvePage } from '$lib/pages/registry';

	// Route attrape-tout des pages apportées par les packs. SvelteKit ne lit ses routes que dans
	// un seul dossier ; c'est ce qui permet malgré tout à un pack de rester UN dossier contenant
	// tout ce qu'il apporte (cf. lib/pages/registry.ts).
	const segments = $derived((page.params.path ?? '').split('/').filter(Boolean));
	const match = $derived(resolvePage(segments));
</script>

<svelte:head><title>{match?.page.meta.label ?? 'Page inconnue'} — padloom2</title></svelte:head>

{#if match}
	{@const PackPage = match.page.component}
	<PackPage params={match.params} />
{:else}
	<div class="missing">
		<h1>Page introuvable</h1>
		<p>
			Aucun pack installé ne sert « {segments.join('/')} ». Le pack qui l'apportait a peut-être été retiré.
		</p>
	</div>
{/if}

<style>
	.missing {
		padding: 24px;
		max-width: 620px;
	}
	h1 {
		font-size: 18px;
		margin: 0 0 8px;
	}
	p {
		font-size: 13px;
		color: var(--text-hint);
		line-height: 1.5;
	}
</style>

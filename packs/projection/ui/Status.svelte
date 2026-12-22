<script lang="ts">
	import { onMount } from 'svelte';
	import { projectionApi, type Screens } from '../api';
	import { TROUBLES } from './troubles';

	// Ce que la régie doit savoir de l'écran du public, qui n'affiche jamais rien lui-même. Relu
	// toutes les deux secondes : l'écran est une page à part, parfois sur un autre ordinateur.

	let screens = $state<Screens | null>(null);
	let lost = $state(false);

	onMount(() => {
		let timer: ReturnType<typeof setTimeout>;
		let gone = false;
		async function read() {
			try {
				screens = await projectionApi.screens();
				lost = false;
			} catch {
				lost = true;
			}
			if (!gone) timer = setTimeout(read, 2000);
		}
		read();
		return () => {
			gone = true;
			clearTimeout(timer);
		};
	});

	const open = $derived(screens?.ecrans ?? []);
	const has = (etat: string) => open.some((e) => e.etat === etat);
	const content = $derived(
		!screens?.projete
			? 'Rien demandé'
			: ({ noir: 'Noir', camera: 'Caméra' }[screens.projete] ?? screens.projete)
	);
	const alerts = $derived(
		lost
			? ['Serveur injoignable']
			: !screens
				? []
				: open.length === 0
					? ['Aucun écran ouvert']
					: [
							open.some((e) => e.reglage) && 'Réglage en cours : le public le voit',
							...new Set(open.map((e) => e.camera && TROUBLES[e.camera])),
							open.some((e) => e.etat === 'illisible' && !e.camera) &&
								'Fichier illisible : l’écran garde ce qu’il montrait',
							open.some((e) => !e.son) && 'Son coupé : clique dans la page de l’écran'
						].filter((a) => !!a)
	);
</script>

<div class="status" class:alert={alerts.length > 0} role="status">
	<div class="what">
		<span class="dot"></span>
		<span class="name" title={content}>{content}</span>
		{#if has('charge')}<span class="more">chargement…</span>
		{:else if has('fini')}<span class="more">terminée</span>{/if}
		{#if open.length > 1}<span class="more">{open.length} écrans</span>{/if}
	</div>
	{#each alerts as alert (alert)}<div class="warn">{alert}</div>{/each}
</div>

<style>
	.status {
		display: flex;
		flex-direction: column;
		gap: 4px;
		min-width: 0;
		font-size: 13px;
	}
	.what {
		display: flex;
		align-items: center;
		gap: 6px;
		min-width: 0;
	}
	.dot {
		flex-shrink: 0;
		width: 8px;
		height: 8px;
		border-radius: 50%;
		background: var(--green);
	}
	.alert .dot {
		background: var(--orange);
	}
	.name {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
		color: var(--text-primary);
	}
	.more {
		flex-shrink: 0;
		font-size: 11px;
		color: var(--text-hint);
	}
	.warn {
		font-size: 12px;
		color: var(--orange);
	}
</style>

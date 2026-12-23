<script lang="ts">
	import { onMount } from 'svelte';
	import type { DeviceConfigProps } from '$lib/packs/components';

	// Configuration d'un univers Art-Net. Apportée par ce pack : le noyau ne sait pas ce qu'est
	// un univers, il rend le formulaire du pack qui gère ce `kind` (R4b).
	let { config, onChange }: DeviceConfigProps = $props();

	const set = (patch: Record<string, unknown>) => onChange({ ...config, ...patch });

	// Les valeurs affichées d'office sont enregistrées même si personne n'y touche (BUG-126).
	onMount(() => onChange({ host: '127.0.0.1', universe: 0, ...config }));
</script>

<div class="row">
	<input
		type="text"
		placeholder="Hôte(s) : 10.0.0.5, 127.0.0.1"
		title="Plusieurs adresses séparées par des virgules : chacune reçoit l'univers"
		value={(config.host as string) ?? '127.0.0.1'}
		oninput={(e) => set({ host: e.currentTarget.value })}
	/>
	<input
		type="number"
		placeholder="Univers"
		value={(config.universe as number) ?? 0}
		oninput={(e) => set({ universe: Number(e.currentTarget.value) })}
	/>
</div>

<style>
	.row {
		display: flex;
		gap: 8px;
	}
	.row > * {
		flex: 1;
	}
</style>

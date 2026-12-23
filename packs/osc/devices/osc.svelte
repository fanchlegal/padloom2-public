<script lang="ts">
	import { onMount } from 'svelte';
	import type { DeviceConfigProps } from '$lib/packs/components';

	let { config, onChange }: DeviceConfigProps = $props();

	const set = (patch: Record<string, unknown>) => onChange({ ...config, ...patch });

	// Les valeurs affichées d'office sont enregistrées même si personne n'y touche (BUG-126).
	onMount(() => onChange({ host: '127.0.0.1', port: 53000, ...config }));
</script>

<div class="row">
	<input
		type="text"
		placeholder="Host"
		value={(config.host as string) ?? '127.0.0.1'}
		oninput={(e) => set({ host: e.currentTarget.value })}
	/>
	<input
		type="number"
		placeholder="Port"
		value={(config.port as number) ?? 53000}
		oninput={(e) => set({ port: Number(e.currentTarget.value) })}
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

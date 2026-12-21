<script lang="ts">
	import type { DeviceConfigProps } from '$lib/packs/components';

	let { config, onChange }: DeviceConfigProps = $props();

	const set = (patch: Record<string, unknown>) => onChange({ ...config, ...patch });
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

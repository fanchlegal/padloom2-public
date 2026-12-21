<script lang="ts">
	import { EMPTY_LIVE, type WidgetProps } from '$lib/widgets/contract';

	let { widget }: WidgetProps = $props();
	const label = $derived(widget.style.label ?? '');
	const color = $derived((widget.style.color as string) ?? 'var(--text-primary)');
	const background = $derived((widget.style.background as string) ?? 'var(--surface-3)');
	const radius = $derived((widget.style.radius as number) ?? 8);
</script>

<!-- Purement décoratif : pas de trigger, pas d'interaction (repris de padloom v1). -->
<div class="panel" style:color style:background style:border-radius="{radius}px">
	{#if label}
		<span class="label">{label}</span>
	{/if}
</div>

<style>
	.panel {
		width: 100%;
		height: 100%;
		display: flex;
		align-items: flex-start;
		padding: 8px 10px;
		user-select: none;
	}
	.label {
		font-size: 12px;
		font-weight: 500;
	}
</style>

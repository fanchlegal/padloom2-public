<script lang="ts">
	import { EMPTY_LIVE, type WidgetProps } from '$lib/widgets/contract';

	let { widget, live = EMPTY_LIVE }: WidgetProps = $props();
	const liveColor = $derived(live.color);
	const label = $derived(widget.style.label ?? 'Couleur');
	const color = $derived(liveColor ?? widget.style.color ?? 'var(--orange)');
</script>

<div class="color">
	<div class="swatch" style:background={color}></div>
	<span class="label">{label}</span>
</div>

<style>
	.color {
		width: 100%;
		height: 100%;
		display: flex;
		align-items: center;
		gap: 10px;
		border-radius: 8px;
		background: var(--surface-3);
		padding: 0 12px;
		user-select: none;
	}
	.swatch {
		width: 20px;
		height: 20px;
		border-radius: 5px;
		flex-shrink: 0;
	}
	.label {
		font-size: 12px;
		color: var(--text-secondary);
	}
</style>

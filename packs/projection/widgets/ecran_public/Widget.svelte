<script lang="ts">
	import type { WidgetProps } from '$lib/widgets/contract';
	import Status from '../../ui/Status.svelte';

	// Ce qui est projeté, et ce qui ne va pas : pas d'écran ouvert, son coupé, fichier illisible.
	let { widget }: WidgetProps = $props();
</script>

<div class="ecran">
	<div class="label">{widget.style.label || 'Écran du public'}</div>
	<Status />
</div>

<style>
	.ecran {
		width: 100%;
		height: 100%;
		box-sizing: border-box;
		overflow: auto;
		padding: 8px 10px;
		border: 1px solid var(--border-subtle);
		border-radius: 8px;
		background: var(--surface-1);
		user-select: none;
	}
	.label {
		margin-bottom: 4px;
		font-size: 11px;
		color: var(--text-hint);
	}
</style>

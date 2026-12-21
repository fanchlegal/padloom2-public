<script lang="ts">
	import { EMPTY_LIVE, type WidgetProps } from '$lib/widgets/contract';

	let { widget, interactive = false, live = EMPTY_LIVE, onChange }: WidgetProps = $props();
	const command = $derived(live.command);

	const label = $derived(widget.style.label ?? '');
	let value = $state('');
	$effect(() => {
		value = (widget.style.value as string) ?? '';
	});

	// Commande "set_text" (bloc "Commande widget") : remplace la valeur affichée/
	// éditable, ex. pré-remplir le champ depuis un flow.
	$effect(() => {
		if (command?.command !== 'set_text') return;
		const v = (command.payload as { v?: string } | undefined)?.v;
		if (typeof v === 'string') value = v;
	});

	function handleInput(e: Event) {
		if (!interactive) return;
		value = (e.currentTarget as HTMLInputElement).value;
		onChange?.({ v: value });
	}
</script>

<div class="text-widget">
	{#if label}
		<span class="label">{label}</span>
	{/if}
	<input
		type="text"
		{value}
		readonly={!interactive}
		oninput={handleInput}
		onpointerdown={(e) => interactive && e.stopPropagation()}
	/>
</div>

<style>
	.text-widget {
		width: 100%;
		height: 100%;
		display: flex;
		flex-direction: column;
		justify-content: center;
		gap: 6px;
		padding: 8px 10px;
		border-radius: 8px;
		background: var(--surface-3);
	}
	.label {
		font-size: 11px;
		color: var(--text-secondary);
	}
	input {
		width: 100%;
		font-size: 13px;
		padding: 6px 8px;
		border-radius: 6px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-2);
		color: var(--text-primary);
	}
	input:read-only {
		cursor: default;
		opacity: 0.7;
	}
</style>

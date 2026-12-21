<script lang="ts">
	import { EMPTY_LIVE, type WidgetProps } from '$lib/widgets/contract';

	let { widget, live = EMPTY_LIVE }: WidgetProps = $props();
	const command = $derived(live.command);

	let liveText = $state<string | undefined>(undefined);

	// Commande "set_text" (bloc "Commande widget") : remplace le texte affiché,
	// perdu au rechargement (pas persisté, comme le reste de l'état runtime des
	// widgets pilotés par un bloc — le Label reprend widget.style.label ensuite).
	$effect(() => {
		if (command?.command !== 'set_text') return;
		const text = (command.payload as { text?: string } | undefined)?.text;
		if (typeof text === 'string') liveText = text;
	});

	const text = $derived(liveText ?? (widget.style.label as string | undefined) ?? 'Texte');
</script>

<div class="label">{text}</div>

<style>
	.label {
		width: 100%;
		height: 100%;
		display: flex;
		align-items: center;
		justify-content: center;
		font-size: 13px;
		font-weight: 500;
		color: var(--text-secondary);
		user-select: none;
	}
</style>

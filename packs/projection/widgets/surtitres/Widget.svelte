<script lang="ts">
	import { onMount } from 'svelte';
	import type { WidgetProps } from '$lib/widgets/contract';
	import { follow } from '../../ui/link';

	// Pour la régie : le surtitre que le public lit, et celui que donnera le prochain appui.
	let { widget }: WidgetProps = $props();

	interface Booth {
		/** Le nom de la liste en cours, ou `null` tant qu'aucune n'est lancée. */
		liste: string | null;
		n: number;
		total: number;
		/** À l'écran ; `null` : rien. Vide : un surtitre laissé vide exprès. */
		texte: string | null;
		suivant: string | null;
	}
	let booth = $state<Booth | null>(null);
	let lost = $state(false);

	onMount(
		() =>
			follow<Booth>(
				`/ws/projection/surtitres?vue=${widget.view_id}`,
				(state) => {
					booth = state;
					lost = false;
				},
				undefined,
				() => (lost = true)
			).stop
	);
</script>

<div class="surtitres" class:lost>
	<div class="head">
		<span class="label">{widget.style.label || booth?.liste || 'Surtitres'}</span>
		{#if booth?.liste}<span class="count">{booth.n} / {booth.total}</span>{/if}
	</div>
	{#if lost}
		<div class="warn" role="alert">Serveur injoignable</div>
	{/if}
	{#if booth && !booth.liste}
		<div class="none">Aucune liste lancée</div>
	{:else if booth}
		<div class="now" aria-live="polite">
			{#if booth.texte}<span class="text">{booth.texte}</span>
			{:else}<span class="none">{booth.texte === '' ? '(vide)' : 'Rien à l’écran'}</span>{/if}
		</div>
		<div class="next">
			{#if booth.suivant === null}<span class="none">Fin de la liste</span>
			{:else}
				<span class="number">{booth.n + 1}</span>
				{#if booth.suivant}<span class="text">{booth.suivant}</span>
				{:else}<span class="none">(vide)</span>{/if}
			{/if}
		</div>
	{/if}
</div>

<style>
	.surtitres {
		width: 100%;
		height: 100%;
		box-sizing: border-box;
		display: flex;
		flex-direction: column;
		gap: 6px;
		overflow: auto;
		padding: 8px 10px;
		border: 1px solid var(--border-subtle);
		border-radius: 8px;
		background: var(--surface-1);
		user-select: none;
	}
	.head {
		display: flex;
		justify-content: space-between;
		gap: 8px;
		font-size: 11px;
		color: var(--text-hint);
	}
	.label {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.count {
		flex-shrink: 0;
		font-variant-numeric: tabular-nums;
	}
	.text {
		white-space: pre-wrap;
		overflow-wrap: anywhere;
		unicode-bidi: plaintext;
	}
	.now {
		font-size: 17px;
		font-weight: 600;
		line-height: 1.3;
		color: var(--text-primary);
	}
	.next {
		display: flex;
		gap: 8px;
		padding-top: 6px;
		border-top: 1px solid var(--border-subtle);
		font-size: 14px;
		line-height: 1.3;
		color: var(--text-secondary);
	}
	.number {
		flex-shrink: 0;
		color: var(--text-hint);
		font-variant-numeric: tabular-nums;
	}
	.none {
		font-weight: 400;
		font-size: 13px;
		color: var(--text-hint);
	}
	.lost .now,
	.lost .next {
		opacity: 0.5;
	}
	.warn {
		font-size: 12px;
		color: var(--orange);
	}
</style>

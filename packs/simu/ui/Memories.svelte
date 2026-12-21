<script lang="ts">
	// La rangée « Mémoires » sous le plan : une puce par mémoire (ses variantes comptées à part),
	// « + Nouvelle » (vide). Choisir une puce montre cet état et ouvre la fiche de la mémoire ; la
	// puce choisie porte un × qui supprime la mémoire.
	import { cueId, groups, type Editor } from './editor.svelte';
	import { blankCue } from './cues';

	// `onrecord` : garder ce que joue la console comme mémoire ; `null` quand rien n'arrive.
	let {
		ed,
		onopen,
		onrecord = null
	}: { ed: Editor; onopen: () => void; onrecord?: (() => void) | null } = $props();
	const all = $derived(groups(ed.P));

	function pick(i: number) {
		ed.clearSelection();
		ed.go(i);
		onopen();
	}

	/** Une mémoire neuve, vide : lumières à 0, rien de posé (`blankCue`). */
	function add() {
		let n = all.length + 1; // après une suppression, ce numéro peut être déjà porté
		while (ed.P.cues.some((q) => q.n === 'Mémoire ' + n)) n++;
		ed.P.cues.push(blankCue(ed.P, ed.C, cueId(ed.P), 'Mémoire ' + n));
		pick(ed.P.cues.length - 1);
	}
</script>

<div class="mems" aria-label="Mémoires">
	<span class="eyebrow">Mémoires</span>
	{#each all as g, k (g[0].id)}
		{@const on = g.includes(ed.C)}
		{@const play = g.find((q) => !q.br) ?? g[0]}
		<span class="chip" class:on>
			<button aria-pressed={on} onclick={() => pick(ed.P.cues.indexOf(on ? ed.C : play))}>
				<span class="n">{k + 1}</span>{g[0].n}{#if g.length > 1}<span class="b"
						>+{g.length - 1}</span
					>{/if}
			</button>
			{#if on && all.length > 1}
				<button
					class="x"
					aria-label="Supprimer {g[0].n}"
					title="Supprimer cette mémoire{g.length > 1
						? ' et ses variantes'
						: ''} (Annuler la remet)"
					onclick={() => ed.removeMemory(ed.C)}>×</button
				>
			{/if}
		</span>
	{/each}
	<button class="new" onclick={add}>+ Nouvelle</button>
	{#if onrecord}
		<button class="new" onclick={onrecord}>Enregistrer ce qui joue</button>
	{/if}
</div>

<style>
	.mems {
		display: flex;
		align-items: center;
		gap: 8px;
		overflow-x: auto;
		flex-shrink: 0;
		padding-bottom: 2px;
	}
	.eyebrow {
		font-family: var(--font-mono);
		font-size: 11px;
		letter-spacing: 0.1em;
		text-transform: uppercase;
		color: var(--text-hint);
		margin-right: 6px;
	}
	.chip {
		flex: none;
		display: flex;
		border-radius: 10px;
		border: 1px solid var(--border-visible);
	}
	.chip:hover {
		border-color: var(--text-hint);
	}
	.chip.on {
		background: var(--accent-soft);
		border-color: var(--accent);
	}
	.chip button {
		display: flex;
		align-items: center;
		gap: 8px;
		padding: 8px 12px;
		border: none;
		background: none;
		color: var(--text-primary);
		font-size: 14px;
		white-space: nowrap;
	}
	.chip .x {
		padding: 8px 12px 8px 4px;
		color: var(--text-hint);
	}
	.chip .x:hover {
		color: var(--red);
	}
	.n,
	.b {
		font-family: var(--font-mono);
		font-size: 11px;
		color: var(--text-hint);
	}
	.b {
		border: 1px dashed var(--border-visible);
		border-radius: 5px;
		padding: 0 4px;
	}
	.new {
		flex: none;
		border: none;
		background: none;
		color: var(--text-hint);
		font-size: 14px;
		padding: 8px 10px;
	}
	.new:hover {
		color: var(--text-primary);
	}
</style>

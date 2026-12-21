<script lang="ts">
	import type { NodeKindDef } from '$lib/blocks/node-kinds';
	import { formatTime } from '$packs/sequences/ui/timeline';

	let {
		kindsByCategory,
		addKind = $bindable(),
		canUndo,
		canRedo,
		playhead,
		modificationsPending,
		onAddTrack,
		onAddBlock,
		onUndo,
		onRedo
	}: {
		kindsByCategory: Record<string, NodeKindDef[]>;
		addKind: string;
		canUndo: boolean;
		canRedo: boolean;
		playhead: number;
		// Une séquence en cours de lecture garde l'ancienne version jusqu'au prochain lancement.
		modificationsPending: boolean;
		onAddTrack: () => void;
		onAddBlock: () => void;
		onUndo: () => void;
		onRedo: () => void;
	} = $props();
</script>

<div class="toolbar">
	<button type="button" class="btn" onclick={onAddTrack}>+ Piste</button>
	<select bind:value={addKind} aria-label="Type de bloc à ajouter">
		{#each Object.entries(kindsByCategory) as [category, kinds] (category)}
			<optgroup label={category}>
				{#each kinds as kind (kind.kind)}
					<option value={kind.kind}>{kind.label}</option>
				{/each}
			</optgroup>
		{/each}
	</select>
	<button type="button" class="btn" disabled={!addKind} onclick={onAddBlock}>
		+ Bloc à {formatTime(playhead)}
	</button>
	<button type="button" class="btn" disabled={!canUndo} onclick={onUndo} title="Annuler (⌘Z)">
		↶
	</button>
	<button type="button" class="btn" disabled={!canRedo} onclick={onRedo} title="Rétablir (⇧⌘Z)">
		↷
	</button>
	<span class="tip"
		>Double-clic sur une piste : ajoute le bloc choisi · Espace : lire/pause · Échap : stop · ⌘C /
		⌘V / ⌘D : copier / coller / dupliquer · Alt : sans aimantation</span
	>
	{#if modificationsPending}
		<span class="tip warn">Les modifications s’appliquent au prochain lancement.</span>
	{/if}
</div>

<style>
	.toolbar {
		display: flex;
		align-items: center;
		gap: 8px;
		padding: 8px 16px;
		border-bottom: 1px solid var(--border-subtle);
		flex-wrap: wrap;
	}
	.toolbar select {
		padding: 5px 8px;
		background: var(--surface-2);
		border: 1px solid var(--border-visible);
		border-radius: 6px;
		color: var(--text-primary);
		font-size: 12px;
	}
	.btn {
		padding: 6px 12px;
		border-radius: 6px;
		border: 1px solid var(--border-visible);
		background: var(--surface-3);
		color: var(--text-primary);
		font-size: 12px;
	}
	.btn:disabled {
		opacity: 0.45;
		cursor: not-allowed;
	}
	.tip {
		font-size: 11px;
		color: var(--text-hint);
		margin-left: 8px;
	}
	.tip.warn {
		color: var(--orange);
	}
</style>

<script lang="ts">
	import type { Node } from '@xyflow/svelte';
	import type { SequenceBlock, SequenceTrack } from '../types';
	import ConfigPanel from '$lib/blocks/ConfigPanel.svelte';
	import type { NodeKindDef } from '$lib/blocks/node-kinds';
	import { FADE_FROM_DURATION, formatTime, wouldCycle } from '$packs/sequences/ui/timeline';

	let {
		block,
		selectedCount = 0,
		resolved,
		blocks,
		tracks,
		libraryKinds,
		blockLabel,
		onPatch,
		onConfigChange,
		onDelete
	}: {
		// Le bloc sélectionné (config brute) et la liste résolue (starts des blocs relatifs calculés).
		block: SequenceBlock | null;
		// Nombre de blocs sélectionnés : au-delà de 1, l'inspecteur n'a rien à régler.
		selectedCount?: number;
		resolved: SequenceBlock[];
		blocks: SequenceBlock[];
		tracks: SequenceTrack[];
		libraryKinds: Record<string, NodeKindDef>;
		blockLabel: (block: SequenceBlock) => string;
		onPatch: (id: string, patch: Partial<SequenceBlock>) => void;
		onConfigChange: (blockId: string, data: Record<string, unknown>) => void;
		onDelete: (id: string) => void;
	} = $props();

	const blockResolved = $derived(resolved.find((b) => b.id === block?.id) ?? null);

	// Le champ « Fondu » générique de ConfigPanel ne sait pas dire « absent » (un nombre vide devient
	// 0) : pour les blocs à fondu, l'inspecteur le retire et le remplace par son propre contrôle.
	const inspectorKinds = $derived<Record<string, NodeKindDef>>(
		Object.fromEntries(
			Object.entries(libraryKinds).map(([kind, def]) => [
				kind,
				FADE_FROM_DURATION.has(kind)
					? { ...def, fields: def.fields.filter((f) => f.key !== 'fade') }
					: def
			])
		)
	);
	const inspectorNode = $derived<Node | null>(
		block
			? ({
					id: block.id,
					type: block.type,
					position: { x: 0, y: 0 },
					data: block.config
				} as Node)
			: null
	);
	const parentChoices = $derived(
		block ? blocks.filter((b) => b.id !== block.id && !wouldCycle(blocks, block.id, b.id)) : []
	);
	const hasCustomFade = $derived(block ? block.config.fade != null : false);

	function setFadeMode(custom: boolean) {
		if (!block) return;
		const config = { ...block.config };
		if (custom) config.fade = 0;
		else delete config.fade;
		onPatch(block.id, { config });
	}

	function setTimingMode(mode: 'absolute' | 'relative') {
		if (!block || !blockResolved) return;
		if (mode === 'absolute') {
			onPatch(block.id, {
				timing_mode: 'absolute',
				start: blockResolved.start,
				relative_to: null,
				relative_offset: 0
			});
			return;
		}
		const parent = parentChoices[0];
		if (!parent) return;
		const parentResolved = resolved.find((b) => b.id === parent.id);
		const parentEnd = parentResolved ? parentResolved.start + parentResolved.duration : 0;
		onPatch(block.id, {
			timing_mode: 'relative',
			relative_to: parent.id,
			relative_offset: Math.round((blockResolved.start - parentEnd) * 100) / 100
		});
	}
</script>

<aside class="inspector">
	{#if block && blockResolved}
		<section class="timing">
			<h3>Bloc</h3>
			<label>
				Nom
				<input
					value={block.name}
					placeholder={blockLabel({ ...block, name: '' })}
					oninput={(e) => onPatch(block.id, { name: e.currentTarget.value })}
				/>
			</label>
			<label>
				Piste
				<select
					value={block.track_id}
					onchange={(e) => onPatch(block.id, { track_id: e.currentTarget.value })}
				>
					{#each tracks as track (track.id)}
						<option value={track.id}>{track.name}</option>
					{/each}
				</select>
			</label>
			<label>
				Départ
				<select
					value={block.timing_mode}
					onchange={(e) => setTimingMode(e.currentTarget.value as 'absolute' | 'relative')}
				>
					<option value="absolute">À un instant précis</option>
					<option value="relative" disabled={parentChoices.length === 0}>
						Après un autre bloc
					</option>
				</select>
			</label>
			{#if block.timing_mode === 'absolute'}
				<label>
					Instant (s)
					<input
						type="number"
						step="0.05"
						min="0"
						value={block.start}
						oninput={(e) =>
							onPatch(block.id, { start: Math.max(0, Number(e.currentTarget.value)) })}
					/>
				</label>
			{:else}
				<label>
					Après la fin de
					<select
						value={block.relative_to}
						onchange={(e) => onPatch(block.id, { relative_to: e.currentTarget.value })}
					>
						{#each parentChoices as parent (parent.id)}
							<option value={parent.id}>{blockLabel(parent)}</option>
						{/each}
					</select>
				</label>
				<label>
					Décalage (s)
					<input
						type="number"
						step="0.05"
						value={block.relative_offset}
						oninput={(e) => onPatch(block.id, { relative_offset: Number(e.currentTarget.value) })}
					/>
				</label>
				<p class="derived">Démarre à {formatTime(blockResolved.start)}</p>
			{/if}
			<label>
				Durée (s)
				<input
					type="number"
					step="0.05"
					min="0"
					value={block.duration}
					oninput={(e) =>
						onPatch(block.id, { duration: Math.max(0, Number(e.currentTarget.value)) })}
				/>
			</label>

			{#if FADE_FROM_DURATION.has(block.type)}
				<label>
					Fondu
					<select
						value={hasCustomFade ? 'custom' : 'duration'}
						onchange={(e) => setFadeMode(e.currentTarget.value === 'custom')}
					>
						<option value="duration">Sur toute la durée du bloc</option>
						<option value="custom">Durée personnalisée</option>
					</select>
				</label>
				{#if hasCustomFade}
					<label>
						Durée du fondu (s) — 0 = instantané
						<input
							type="number"
							step="0.1"
							min="0"
							value={Number(block.config.fade)}
							oninput={(e) =>
								onPatch(block.id, {
									config: { ...block.config, fade: Math.max(0, Number(e.currentTarget.value)) }
								})}
						/>
					</label>
				{/if}
			{/if}
		</section>

		<ConfigPanel
			node={inspectorNode}
			libraryKinds={inspectorKinds}
			onChange={onConfigChange}
			{onDelete}
		/>
	{:else}
		<p class="empty">
			{#if selectedCount > 1}
				{selectedCount} blocs sélectionnés : glisse-les ensemble, Suppr pour les supprimer, ⌘C / ⌘V pour
				les copier. Sélectionne un seul bloc pour le régler.
			{:else}
				Sélectionne un bloc pour régler son moment de départ, sa durée et sa configuration.
			{/if}
		</p>
	{/if}
</aside>

<style>
	.inspector {
		flex: 0 0 300px;
		overflow-y: auto;
		border-left: 1px solid var(--border-subtle);
		background: var(--surface-1);
	}
	.timing {
		display: flex;
		flex-direction: column;
		gap: 10px;
		padding: 14px;
		border-bottom: 1px solid var(--border-subtle);
	}
	.timing h3 {
		margin: 0;
		font-size: 13px;
		text-transform: uppercase;
		letter-spacing: 0.06em;
		color: var(--text-hint);
	}
	.timing label {
		display: flex;
		flex-direction: column;
		gap: 4px;
		font-size: 12px;
		color: var(--text-secondary);
	}
	.timing input,
	.timing select {
		padding: 6px 8px;
		background: var(--surface-2);
		border: 1px solid var(--border-visible);
		border-radius: 6px;
		color: var(--text-primary);
		font-size: 13px;
	}
	.derived {
		margin: 0;
		font-size: 12px;
		color: var(--text-secondary);
	}
	.empty {
		padding: 16px;
		color: var(--text-hint);
		font-size: 13px;
	}
</style>

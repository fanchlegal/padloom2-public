<script lang="ts">
	import { getContext } from 'svelte';
	import { Handle, Position, type NodeProps } from '@xyflow/svelte';
	import { NODE_KINDS, type NodeKindDef } from './node-kinds';

	let { data, type, selected }: NodeProps = $props();

	// Catalogue fourni par la page parente via un contexte (natifs + blocs
	// bibliothèque fusionnés, cf. library-kinds.ts) — repli sur NODE_KINDS seul
	// si ce composant est utilisé sans ce contexte.
	const getAllKinds = getContext<(() => Record<string, NodeKindDef>) | undefined>('nodeKinds');
	const kind = $derived(
		(getAllKinds ? getAllKinds() : (NODE_KINDS as Record<string, NodeKindDef>))[type ?? '']
	);

	// UI-04 : un bloc bibliothèque a un fichier Python à montrer ; un point d'entrée natif
	// (Déclencheur, Point d'entrée nommé) n'en a pas — cf. le commentaire de BlockKind.
	const openSource = getContext<((kind: string) => void) | undefined>('openBlockSource');
	const hasSource = $derived(type !== 'trigger' && type !== 'call_entry');
</script>

{#if kind}
	<div
		class="node"
		class:selected
		style:border-left-color={kind.color}
		title={hasSource ? 'Double-clic : voir le code' : undefined}
		role="button"
		tabindex="0"
		ondblclick={(e) => {
			if (!hasSource || !type) return;
			e.stopPropagation();
			openSource?.(type);
		}}
	>
		{#if kind.inputs > 0}
			<Handle type="target" position={Position.Left} />
		{/if}

		<div class="header">
			<span class="dot" style:background={kind.color}></span>
			<div>
				<div class="label">{kind.label}</div>
				<div class="category">{kind.category}</div>
			</div>
		</div>

		<div class="body">{kind.preview(data)}</div>

		{#if kind.outputs.length > 1}
			<div class="outputs">
				{#each kind.outputs as output (output.id)}
					<div class="output-row">
						<span class="output-label">{output.label}</span>
						<Handle type="source" position={Position.Right} id={output.id} />
					</div>
				{/each}
			</div>
		{:else}
			<Handle type="source" position={Position.Right} id={kind.outputs[0]?.id ?? 'default'} />
		{/if}
	</div>
{/if}

<style>
	.node {
		width: 220px;
		background: var(--surface-2);
		border: 1px solid var(--border-visible);
		border-left-width: 3px;
		border-radius: 10px;
		box-shadow: 0 6px 18px rgba(0, 0, 0, 0.35);
		font-size: 12px;
		color: var(--text-primary);
	}
	.node.selected {
		outline: 2px solid var(--accent);
		outline-offset: 1px;
	}
	.header {
		display: flex;
		align-items: center;
		gap: 8px;
		padding: 10px 12px;
	}
	.dot {
		width: 8px;
		height: 8px;
		border-radius: 50%;
		flex-shrink: 0;
	}
	.label {
		font-weight: 600;
	}
	.category {
		font-size: 10px;
		color: var(--text-hint);
	}
	.body {
		padding: 0 12px 10px;
		font-size: 11px;
		color: var(--text-secondary);
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}
	.outputs {
		border-top: 1px solid var(--border-subtle);
		padding: 6px 0;
	}
	.output-row {
		position: relative;
		display: flex;
		justify-content: flex-end;
		padding: 4px 12px;
		font-size: 11px;
		color: var(--text-secondary);
	}
</style>

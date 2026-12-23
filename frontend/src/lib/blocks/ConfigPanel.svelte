<script lang="ts">
	import type { Node } from '@xyflow/svelte';
	import { api } from '$lib/api';
	import type { Binding } from '$lib/types';
	import FieldRenderer from '$lib/fields/FieldRenderer.svelte';
	import { bindingEditor, bindingKinds, triggerExtras } from '$lib/packs/components';
	import { NODE_KINDS, type ConfigField, type NodeKindDef } from './node-kinds';

	// Panneau de réglages du bloc sélectionné. Depuis R1 il ne connaît plus aucun type
	// d'entité : un champ `ref` déclare le `kind` qu'il vise et `FieldRenderer` le charge
	// lui-même (cf. lib/entities.svelte.ts). Les props `devices`/`fixtures`/`scenes`/
	// `sequences`/`views`/`audioChannels` qu'il fallait faire descendre depuis chaque page
	// ont disparu avec.
	let {
		node,
		libraryKinds = {},
		canDeleteTrigger = false,
		widgetId = null,
		bindings = [],
		onBindingSaved,
		onChange,
		onDelete
	}: {
		node: Node | null;
		libraryKinds?: Record<string, NodeKindDef>;
		canDeleteTrigger?: boolean;
		/** Le widget dont on édite le flux — ses déclencheurs externes s'éditent ici. */
		widgetId?: number | null;
		bindings?: Binding[];
		onBindingSaved?: () => void | Promise<void>;
		onChange: (nodeId: string, data: Record<string, unknown>) => void;
		onDelete: (nodeId: string) => void;
	} = $props();

	const allKinds = $derived<Record<string, NodeKindDef>>({ ...NODE_KINDS, ...libraryKinds });
	const kind = $derived(node ? (allKinds[node.type ?? ''] ?? null) : null);

	function isVisible(field: ConfigField): boolean {
		if (!field.showIf) return true;
		// Une clé absente des données vaut la valeur par défaut du bloc (le backend fait pareil) : sans ça,
		// un flux créé sans `target` cachait le device et les canaux d'un bloc Sortie DMX (BUG-035).
		const current = node?.data[field.showIf.field] ?? kind?.defaultData[field.showIf.field];
		return current === field.showIf.equals;
	}
	const visibleFields = $derived(kind ? kind.fields.filter(isVisible) : []);

	function update(key: string, value: unknown) {
		if (!node) return;
		onChange(node.id, { ...node.data, [key]: value });
	}
</script>

<div class="panel">
	{#if node && kind}
		<div class="title">{kind.label}</div>
		<div class="category">{kind.category}</div>

		{#if kind.kind === 'trigger'}
			<!-- Les déclencheurs externes du widget : un éditeur par sorte, apporté par le pack
			     qui la déclare (`packs/<pack>/bindings/<kind>.svelte`). Le noyau ne sait pas ce
			     qu'est « midi » ni « osc » — il rend ce que les packs installés savent éditer. -->
			{#each bindingKinds() as bindingKind (bindingKind)}
				{@const Editor = bindingEditor(bindingKind)}
				{#if Editor && widgetId !== null}
					<Editor
						{widgetId}
						config={bindings.find((b) => b.kind === bindingKind)?.config ?? null}
						onSave={async (config) => {
							const existing = bindings.find((b) => b.kind === bindingKind);
							if (existing) await api.updateBinding(existing.id, { config });
							else await api.createBinding({ widget_id: widgetId, kind: bindingKind, config });
							await onBindingSaved?.();
						}}
						onClear={async () => {
							const existing = bindings.find((b) => b.kind === bindingKind);
							if (existing) await api.deleteBinding(existing.id);
							await onBindingSaved?.();
						}}
					/>
				{/if}
			{/each}

			<!-- Réglages de déclenchement portés par le nœud lui-même (l'adresse OSC écoutée) :
			     même principe, apportés par leur pack. -->
			{#each triggerExtras() as Extra, i (i)}
				<Extra data={node.data} onChange={(data) => onChange(node.id, data)} />
			{/each}
		{:else if visibleFields.length === 0}
			<p class="hint">Aucun paramètre pour ce bloc.</p>
		{/if}

		<!-- Repartir de composants neufs quand on change de bloc : sans ça un brouillon JSON
		     ou une boîte de dialogue Python resterait ouvert d'un bloc sur l'autre. -->
		{#key node.id}
			{#each visibleFields as field (field.key)}
				<!-- Un `<label>` transmet le clic à son premier bouton : le code et les tableaux en ont (BUG-111). -->
				<svelte:element
					this={field.type === 'python' || field.columns ? 'div' : 'label'}
					class="field"
				>
					<span>{field.label}</span>
					<FieldRenderer
						{field}
						value={node.data[field.key]}
						onChange={(value) => update(field.key, value)}
					/>
					{#if field.hint && !field.columns}
						<span class="hint-text">{field.hint}</span>
					{/if}
				</svelte:element>
			{/each}
		{/key}

		{#if kind.kind !== 'trigger' || canDeleteTrigger}
			<button class="delete" onclick={() => onDelete(node.id)}>Supprimer ce bloc</button>
		{/if}
	{:else}
		<p class="hint">Sélectionne un bloc pour le configurer.</p>
	{/if}
</div>

<style>
	.panel {
		width: 260px;
		flex-shrink: 0;
		border-left: 1px solid var(--border-subtle);
		background: var(--surface-1);
		padding: 16px;
		overflow: auto;
	}
	.title {
		font-size: 14px;
		font-weight: 600;
	}
	.category {
		font-size: 11px;
		color: var(--text-hint);
		margin-bottom: 16px;
	}
	.hint {
		font-size: 12px;
		color: var(--text-hint);
	}
	.field {
		display: flex;
		flex-direction: column;
		gap: 6px;
		margin-bottom: 14px;
		font-size: 12px;
		color: var(--text-secondary);
	}
	.hint-text {
		font-size: 11px;
		color: var(--text-hint);
		line-height: 1.4;
	}
	.delete {
		width: 100%;
		margin-top: 8px;
		padding: 9px;
		border-radius: 8px;
		border: 1px solid var(--red);
		background: transparent;
		color: var(--red);
		font-size: 12px;
	}
</style>

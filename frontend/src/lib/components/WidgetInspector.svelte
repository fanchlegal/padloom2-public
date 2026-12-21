<script lang="ts">
	import type { Widget } from '$lib/types';
	import FieldRenderer from '$lib/fields/FieldRenderer.svelte';
	import { widgetOf } from '$lib/widgets/registry';

	// Panneau de réglages du widget sélectionné. Les champs viennent du `meta.ts` de la
	// sorte (registre `lib/widgets/`, R2) et sont rendus par le même `FieldRenderer` que
	// les blocs (R1) — plus une branche par sorte, ici comme ailleurs. Le composant ne
	// modifie jamais `widget` : il propose un nouveau `style` via `onStyle` (la page
	// l'applique et l'enregistre).
	let {
		widget,
		onStyle,
		onDelete
	}: {
		widget: Widget;
		onStyle: (style: Record<string, unknown>) => void;
		onDelete: () => void;
	} = $props();

	// Tout vient du registre : les champs comme l'éditeur dédié éventuel (cf. tâche R2).
	const registered = $derived(widgetOf(widget.kind));
	const fields = $derived(registered?.meta.fields ?? []);
	const Editor = $derived(registered?.editor);

	const setField = (key: string, value: unknown) => onStyle({ ...widget.style, [key]: value });
</script>

<aside class="inspector">
	<div class="kind">{registered?.meta.label ?? widget.kind}</div>

	{#key widget.id}
		{#each fields as field (field.key)}
			<label class="field" class:checkbox={field.type === 'bool'}>
				<span>{field.label}</span>
				<FieldRenderer
					{field}
					value={widget.style[field.key] ?? field.default}
					onChange={(value) => setField(field.key, value)}
				/>
				{#if field.hint}
					<span class="field-label">{field.hint}</span>
				{/if}
			</label>
		{/each}
	{/key}

	<!-- Éditeur dédié, quand la sorte en déclare un (`<kind>/Editor.svelte`) : pour ce qui
	     ne rentre dans aucun des huit types de champs, comme les items d'une Checklist.
	     L'inspecteur ne sait pas de quelle sorte il s'agit, seulement qu'il y en a un. -->
	{#if Editor}
		<Editor {widget} {onStyle} />
	{/if}

	<a class="btn btn-primary configure" href="/widgets/{widget.id}/blocks">Configurer ses blocs</a>
	<button type="button" class="btn btn-danger delete-widget" onclick={() => onDelete()}
		>Supprimer ce widget</button
	>
</aside>

<style>
	.inspector {
		width: 220px;
		flex-shrink: 0;
		border-left: 1px solid var(--border-subtle);
		background: var(--surface-1);
		padding: 16px;
	}
	.kind {
		font-size: 12px;
		font-weight: 600;
		text-transform: capitalize;
		margin-bottom: 12px;
	}
	.field {
		display: flex;
		flex-direction: column;
		gap: 4px;
		font-size: 11px;
		color: var(--text-hint);
		margin-bottom: 12px;
	}
	.field.checkbox {
		flex-direction: row-reverse;
		align-items: center;
		justify-content: flex-end;
		gap: 6px;
	}
	.field-label {
		font-size: 11px;
		color: var(--text-hint);
		line-height: 1.4;
	}
	.configure {
		text-decoration: none;
		justify-content: center;
	}
	.delete-widget {
		width: 100%;
		justify-content: center;
		margin-top: 8px;
	}
</style>

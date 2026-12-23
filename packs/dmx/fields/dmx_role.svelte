<script lang="ts">
	import { entitiesOf, loadEntities } from '$lib/entities.svelte';
	import FieldRenderer from '$lib/fields/FieldRenderer.svelte';
	import type { FieldProps } from '$lib/fields/registry';

	// Le rôle d'un projecteur, choisi parmi ceux des projecteurs du projet au lieu d'être tapé.
	// Sans `columns`, le champ est un rôle ; avec, un tableau dont la colonne `role` devient une liste.
	//
	// Un champ ne connaît pas les autres réglages du bloc : la liste réunit les rôles de tous les
	// projecteurs du projet, pas seulement de ceux que le bloc vise.
	let { field, value, onChange }: FieldProps = $props();

	$effect(() => loadEntities('fixture'));

	// Un rôle déjà enregistré reste dans la liste même si plus aucun projecteur ne l'a.
	const current = $derived.by(() => {
		if (!field.columns) return [value || field.default];
		const rows = value ?? field.default;
		return Array.isArray(rows) ? rows.map((row) => row?.role) : [];
	});
	const roles = $derived([
		...new Set(
			[
				...entitiesOf('fixture').flatMap((fixture) => Object.keys(fixture.roles ?? {})),
				...current
			].filter((role): role is string => typeof role === 'string' && role !== '')
		)
	]);
	const rendered = $derived(
		field.columns
			? {
					...field,
					type: 'json' as const,
					columns: field.columns.map((column) =>
						column.key === 'role' ? { ...column, type: 'select' as const, options: roles } : column
					)
				}
			: { ...field, type: 'select' as const, options: roles }
	);
</script>

<FieldRenderer field={rendered} value={field.columns ? value : value || field.default} {onChange} />

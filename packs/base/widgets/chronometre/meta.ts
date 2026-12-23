import type { WidgetMeta } from '$lib/widgets/contract';

export const meta: WidgetMeta = {
	kind: 'chronometre',
	label: 'Chronomètre de représentation',
	// « continuous » : le canvas lui laisse ses propres clics, sans déclencher de flow.
	interaction: 'continuous',
	fields: [{ key: 'label', label: 'Libellé', type: 'text' }],
	defaultSpan: { colspan: 2, rowspan: 2 }
};

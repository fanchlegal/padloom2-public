import type { WidgetMeta } from '$lib/widgets/contract';

export const meta: WidgetMeta = {
	kind: 'conduite',
	label: 'Conduite',
	// « continuous » : le canvas lui laisse ses propres clics (les cases), sans déclencher de flow.
	interaction: 'continuous',
	fields: [{ key: 'label', label: 'Libellé', type: 'text' }],
	defaultSpan: { colspan: 3, rowspan: 4 }
};

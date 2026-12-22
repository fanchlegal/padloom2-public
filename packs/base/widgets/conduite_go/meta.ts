import type { WidgetMeta } from '$lib/widgets/contract';

export const meta: WidgetMeta = {
	kind: 'conduite_go',
	label: 'Conduite avec GO',
	// « continuous » : le canvas lui laisse ses propres clics (GO, les cases), sans déclencher de flow.
	interaction: 'continuous',
	fields: [{ key: 'label', label: 'Libellé', type: 'text' }],
	defaultSpan: { colspan: 3, rowspan: 5 }
};

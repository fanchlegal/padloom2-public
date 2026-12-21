import type { WidgetMeta } from '$lib/widgets/contract';

export const meta: WidgetMeta = {
	kind: 'xy',
	label: 'XY',
	interaction: 'continuous',
	fields: [{ key: 'label', label: 'Libellé', type: 'text' }]
};

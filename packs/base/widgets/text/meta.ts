import type { WidgetMeta } from '$lib/widgets/contract';

export const meta: WidgetMeta = {
	kind: 'text',
	label: 'Texte',
	interaction: 'continuous',
	fields: [{ key: 'label', label: 'Libellé', type: 'text' }]
};

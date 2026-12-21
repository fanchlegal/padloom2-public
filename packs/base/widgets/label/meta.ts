import type { WidgetMeta } from '$lib/widgets/contract';

export const meta: WidgetMeta = {
	kind: 'label',
	label: 'Étiquette',
	interaction: 'trigger',
	fields: [{ key: 'label', label: 'Libellé', type: 'text' }]
};

import type { WidgetMeta } from '$lib/widgets/contract';

export const meta: WidgetMeta = {
	kind: 'checklist',
	label: 'Liste à cocher',
	interaction: 'continuous',
	fields: [{ key: 'label', label: 'Libellé', type: 'text' }]
};

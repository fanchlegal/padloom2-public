import type { WidgetMeta } from '$lib/widgets/contract';

export const meta: WidgetMeta = {
	kind: 'color',
	label: 'Couleur',
	interaction: 'trigger',
	fields: [
		{ key: 'label', label: 'Libellé', type: 'text' },
		{ key: 'color', label: 'Couleur', type: 'color', default: '#3b82f6' }
	]
};

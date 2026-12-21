import type { WidgetMeta } from '$lib/widgets/contract';

export const meta: WidgetMeta = {
	kind: 'panel',
	label: 'Panneau',
	interaction: 'static',
	fields: [
		{ key: 'label', label: 'Libellé', type: 'text' },
		{ key: 'color', label: 'Couleur', type: 'color', default: '#3b82f6' },
		{
			key: 'background',
			label: 'Fond',
			type: 'text',
			placeholder: 'ex. #1a1a1a ou var(--surface-3)'
		},
		{
			key: 'radius',
			label: 'Rayon des coins (px)',
			type: 'number',
			default: 8,
			min: 0
		}
	]
};

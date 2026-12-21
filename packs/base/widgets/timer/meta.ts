import type { WidgetMeta } from '$lib/widgets/contract';

export const meta: WidgetMeta = {
	kind: 'timer',
	label: 'Minuteur',
	interaction: 'autonomous',
	fields: [
		{ key: 'label', label: 'Libellé', type: 'text' },
		{
			key: 'duration',
			label: 'Durée (secondes)',
			type: 'number',
			default: 60,
			min: 1
		},
		{
			key: 'countdown',
			label: 'Décompte (sinon chronomètre)',
			type: 'bool',
			default: true
		},
		{
			key: 'auto_start',
			label: 'Démarre automatiquement',
			type: 'bool',
			default: false
		}
	]
};

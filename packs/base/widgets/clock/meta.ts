import type { WidgetMeta } from '$lib/widgets/contract';

export const meta: WidgetMeta = {
	kind: 'clock',
	label: 'Horloge',
	interaction: 'autonomous',
	fields: [
		{ key: 'label', label: 'Libellé', type: 'text' },
		{
			key: 'trigger_at',
			label: 'Heure de déclenchement (HH:MM)',
			type: 'text',
			placeholder: 'ex. 20:30'
		},
		{
			key: 'show_seconds',
			label: 'Afficher les secondes',
			type: 'bool',
			default: false
		},
		{
			key: 'repeat',
			label: 'Se répète chaque jour',
			type: 'bool',
			default: true
		}
	]
};

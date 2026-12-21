import type { WidgetMeta } from '$lib/widgets/contract';

export const meta: WidgetMeta = {
	kind: 'seqpad',
	label: 'Pad de séquence',
	interaction: 'trigger',
	fields: [
		{ key: 'label', label: 'Libellé', type: 'text' },
		{
			key: 'sequence_id',
			label: 'Séquence',
			type: 'ref',
			entity: 'sequence',
			hint: 'Le pad s’allume tant que cette séquence joue. Ses blocs la lancent : choisis la même.'
		},
		{ key: 'color', label: 'Couleur au repos', type: 'color' },
		{ key: 'color_playing', label: 'Couleur en lecture', type: 'color', default: '#22c55e' }
	]
};

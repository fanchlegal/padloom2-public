import type { WidgetMeta } from '$lib/widgets/contract';

export const meta: WidgetMeta = {
	kind: 'seqmonitor',
	label: 'Moniteur de séquence',
	interaction: 'static',
	fields: [
		{ key: 'label', label: 'Libellé', type: 'text' },
		{
			key: 'sequence_id',
			label: 'Séquence',
			type: 'ref',
			entity: 'sequence',
			hint: 'Vide = la dernière séquence lancée.'
		}
	]
};

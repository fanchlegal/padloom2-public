import type { WidgetMeta } from '$lib/widgets/contract';

export const meta: WidgetMeta = {
	kind: 'pool',
	label: 'Tache au sol (de dessus)',
	interaction: 'static',
	fields: [
		{ key: 'label', label: 'Libellé', type: 'text' },
		{ key: 'fixture_id', label: 'Projecteur', type: 'ref', entity: 'fixture' }
	],
	defaultSpan: { colspan: 3, rowspan: 3 }
};

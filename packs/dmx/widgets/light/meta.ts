import type { WidgetMeta } from '$lib/widgets/contract';

export const meta: WidgetMeta = {
	kind: 'light',
	label: 'Projecteur',
	interaction: 'trigger',
	fields: [
		{ key: 'label', label: 'Libellé', type: 'text' },
		{ key: 'fixture_id', label: 'Projecteur', type: 'ref', entity: 'fixture' }
	]
};

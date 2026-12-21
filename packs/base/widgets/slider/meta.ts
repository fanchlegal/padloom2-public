import type { WidgetMeta } from '$lib/widgets/contract';

export const meta: WidgetMeta = {
	kind: 'slider',
	label: 'Fader',
	interaction: 'continuous',
	fields: [{ key: 'label', label: 'Libellé', type: 'text' }]
};

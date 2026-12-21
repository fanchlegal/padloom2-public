import type { WidgetMeta } from '$lib/widgets/contract';

export const meta: WidgetMeta = {
	kind: 'slider_release',
	label: 'Fader (au relâchement)',
	interaction: 'continuous',
	fields: [{ key: 'label', label: 'Libellé', type: 'text' }]
};

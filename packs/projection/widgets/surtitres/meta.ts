import type { WidgetMeta } from '$lib/widgets/contract';

export const meta: WidgetMeta = {
	kind: 'surtitres',
	label: 'Surtitres',
	interaction: 'static',
	fields: [{ key: 'label', label: 'Libellé', type: 'text' }],
	defaultSpan: { colspan: 4, rowspan: 2 }
};

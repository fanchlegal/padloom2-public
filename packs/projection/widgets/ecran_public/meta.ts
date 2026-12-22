import type { WidgetMeta } from '$lib/widgets/contract';

export const meta: WidgetMeta = {
	kind: 'ecran_public',
	label: 'Écran du public',
	interaction: 'static',
	fields: [{ key: 'label', label: 'Libellé', type: 'text' }],
	defaultSpan: { colspan: 3, rowspan: 1 }
};

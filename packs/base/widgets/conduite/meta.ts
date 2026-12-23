import type { WidgetMeta } from '$lib/widgets/contract';

export const meta: WidgetMeta = {
	kind: 'conduite',
	label: 'Conduite',
	// « continuous » : le canvas lui laisse ses propres clics (les cases), sans déclencher de flow.
	interaction: 'continuous',
	fields: [
		{ key: 'label', label: 'Libellé', type: 'text' },
		{
			key: 'source_widget_id',
			label: 'Suivre une autre conduite',
			type: 'ref',
			entity: 'widget',
			hint: 'Pour un second écran : montre les passages de cette conduite et suit les pads de sa vue. Vide : ceux de cette vue-ci.'
		}
	],
	defaultSpan: { colspan: 3, rowspan: 4 }
};

import type { WidgetMeta } from '$lib/widgets/contract';

export const meta: WidgetMeta = {
	kind: 'signal',
	label: 'Signal',
	// « continuous » : le canvas lui laisse ses propres clics, sans déclencher de flow.
	interaction: 'continuous',
	fields: [
		{
			key: 'label',
			label: 'Nom du poste',
			type: 'text',
			hint: 'Celui que choisira le téléphone, à la page Déclarer → Signaux. Par exemple « Cour ».'
		}
	],
	defaultSpan: { colspan: 3, rowspan: 2 }
};

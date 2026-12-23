import type { WidgetMeta } from '$lib/widgets/contract';

export const meta: WidgetMeta = {
	kind: 'messages',
	label: 'Messages',
	// « continuous » : le canvas lui laisse ses propres clics, sans déclencher de flow.
	interaction: 'continuous',
	fields: [
		{
			key: 'label',
			label: 'Nom du poste',
			type: 'text',
			hint: 'Qui envoie depuis cet écran, par exemple « Régie ». En face, le même widget avec un autre nom, par exemple « Plateau ». Au moins 4 cases sur 2, ou 3 sur 3.'
		}
	],
	defaultSpan: { colspan: 5, rowspan: 3 }
};

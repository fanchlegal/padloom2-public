import type { WidgetMeta } from '$lib/widgets/contract';

export const meta: WidgetMeta = {
	kind: 'web',
	label: 'Page web',
	interaction: 'static',
	fields: [
		{ key: 'label', label: 'Libellé', type: 'text' },
		{
			key: 'url',
			label: 'Adresse',
			type: 'text',
			placeholder: 'http://camera.local/stream',
			hint: "Affichée telle quelle dans la vue — flux de caméra, tableau de bord, page d'état…"
		},
		{
			key: 'refresh',
			label: 'Rafraîchir toutes les N secondes',
			type: 'number',
			default: 0,
			min: 0,
			hint: '0 = jamais. Utile pour une page qui ne se met pas à jour toute seule.'
		}
	]
};

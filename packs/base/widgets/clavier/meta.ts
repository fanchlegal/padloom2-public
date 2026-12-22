import type { WidgetMeta } from '$lib/widgets/contract';

export const meta: WidgetMeta = {
	kind: 'clavier',
	label: 'Clavier',
	// « continuous » : le canvas ne pose pas de bouton autour, ce widget ne se clique pas. Il reçoit
	// `interactive`, vrai dans le Player seulement (un widget « static » ne le reçoit jamais).
	interaction: 'continuous',
	fields: [{ key: 'label', label: 'Libellé', type: 'text' }],
	defaultSpan: { colspan: 2, rowspan: 2 }
};

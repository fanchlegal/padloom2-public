import type { WidgetMeta } from '$lib/widgets/contract';

export const meta: WidgetMeta = {
	kind: 'beam',
	label: 'Faisceau (de face)',
	interaction: 'static',
	fields: [
		{ key: 'label', label: 'Libellé', type: 'text' },
		{ key: 'fixture_id', label: 'Projecteur', type: 'ref', entity: 'fixture' },
		{
			key: 'angle',
			label: 'Angle (°)',
			type: 'number',
			default: 0,
			min: -360,
			max: 360,
			hint:
				'Où pointe le faisceau, depuis le projecteur : 0 vers le bas, 90 à droite, ' +
				'180 vers le haut, 270 à gauche. Les diagonales sont entre deux — 45 pointe ' +
				'en bas à droite, 135 en haut à droite.'
		}
	],
	defaultSpan: { colspan: 2, rowspan: 4 }
};

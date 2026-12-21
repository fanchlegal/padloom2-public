import type { WidgetMeta } from '$lib/widgets/contract';

export const meta: WidgetMeta = {
	kind: 'spectrumcell',
	label: 'Case de spectre',
	interaction: 'static',
	fields: [
		{
			key: 'channel',
			label: 'Groupe audio surveillé',
			type: 'ref',
			entity: 'audio_channel',
			creatable: true,
			placeholder: 'principal',
			hint: 'Doit correspondre au groupe utilisé par le bloc audio qui joue le son à surveiller.'
		},
		{
			key: 'columns',
			label: 'Colonnes de la grille',
			type: 'number',
			min: 1,
			max: 30,
			default: 8,
			hint: 'Sur combien de colonnes le spectre est étalé — la même valeur sur toutes les cases de la grille. 8 pour une grille 8×8.'
		},
		{
			key: 'column',
			label: 'Colonne (1 = la plus grave)',
			type: 'number',
			min: 1,
			max: 30,
			default: 1
		},
		{
			key: 'step',
			label: 'Palier (1 = bas de la barre … 8 = haut)',
			type: 'number',
			min: 1,
			max: 8,
			default: 1,
			hint: 'La case s’allume quand sa bande atteint ce palier. Une colonne de 8 cases fait une barre.'
		},
		{ key: 'on_color', label: 'Couleur allumée', type: 'color', default: '#22c55e' },
		{
			key: 'color',
			label: 'Couleur éteinte',
			type: 'color',
			default: '#1a1a1a',
			hint: 'Assez sombre, la case est éteinte sur le contrôleur tout en restant visible à l’écran.'
		}
	]
};

import type { WidgetMeta } from '$lib/widgets/contract';

export const meta: WidgetMeta = {
	kind: 'spectrum',
	label: 'Spectre',
	interaction: 'static',
	fields: [
		{ key: 'label', label: 'Libellé', type: 'text' },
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
			key: 'color',
			label: 'Couleur des barres',
			type: 'color',
			hint: 'Les barres passent à l’orange puis au rouge dans le haut, comme un vumètre.'
		},
		{
			key: 'columns',
			label: 'Nombre de colonnes',
			type: 'number',
			min: 1,
			max: 30,
			default: 10,
			hint: 'Trente tiers d’octave sont mesurés, de 22 Hz à 18 kHz ; en dessous de trente ils sont regroupés et chaque barre prend le niveau du plus fort de son groupe. À 1 colonne tu obtiens une seule barre pour tout le spectre — utile, mais ce n’est pas la même mesure que le Vumètre, qui lit le pic réel du signal.'
		}
	]
};

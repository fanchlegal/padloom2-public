import type { WidgetMeta } from '$lib/widgets/contract';

export const meta: WidgetMeta = {
	kind: 'soundlist',
	label: 'Liste de sons',
	interaction: 'continuous',
	defaultSpan: { colspan: 4, rowspan: 4 },
	fields: [
		{ key: 'label', label: 'Libellé', type: 'text' },
		{
			key: 'folder',
			label: 'Dossier de départ',
			type: 'text',
			placeholder: 'musiques/samedi',
			hint: 'Le dossier montré à l’ouverture, dans la bibliothèque de sons. Vide = toute la bibliothèque. On peut entrer dans les autres dossiers en jouant.'
		},
		{ key: 'color', label: 'Couleur du son choisi', type: 'color' }
	]
};

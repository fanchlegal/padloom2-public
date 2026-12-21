import type { WidgetMeta } from '$lib/widgets/contract';

export const meta: WidgetMeta = {
	kind: 'audioplayer',
	label: 'Lecteur audio',
	interaction: 'static',
	fields: [
		{ key: 'label', label: 'Libellé', type: 'text' },
		{
			key: 'source_widget_id',
			label: 'Pad surveillé',
			type: 'ref',
			entity: 'widget',
			hint: "Vide = affiche la dernière lecture en cours, peu importe quel pad l'a déclenchée. Réglé sur un pad précis, n'affiche que SA lecture."
		}
	]
};

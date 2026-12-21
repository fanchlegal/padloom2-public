import type { WidgetMeta } from '$lib/widgets/contract';

export const meta: WidgetMeta = {
	kind: 'meter',
	label: 'Vumètre',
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
			key: 'orientation',
			label: 'Orientation',
			type: 'select',
			options: ['vertical', 'horizontal'],
			optionLabels: { vertical: 'Vertical', horizontal: 'Horizontal' },
			default: 'vertical'
		}
	]
};

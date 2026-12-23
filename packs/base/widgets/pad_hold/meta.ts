import type { WidgetMeta } from '$lib/widgets/contract';
import { DEFAULT_S, MAX_S, MIN_S } from './hold';

export const meta: WidgetMeta = {
	kind: 'pad_hold',
	label: 'Pad (appui long)',
	// « autonomous » : c'est lui qui décide quand partir. Le canvas ne pose donc pas de bouton autour,
	// et les listes de pads du Clavier et des Conduites, qui lancent sans tenir, ne le proposent pas.
	interaction: 'autonomous',
	fields: [
		{ key: 'label', label: 'Libellé', type: 'text' },
		{ key: 'color', label: 'Couleur', type: 'color', default: '#b91c1c' },
		{
			key: 'seconds',
			label: 'Garder appuyé (secondes)',
			type: 'number',
			default: DEFAULT_S,
			min: MIN_S,
			max: MAX_S,
			hint: "Vaut pour un doigt, la souris ou le clavier, dans le Player. Un contrôleur MIDI, un message OSC, un autre flow ou une séquence le lance tout de suite, même d'un appui bref."
		}
	]
};

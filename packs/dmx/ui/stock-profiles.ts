// Les modèles de projecteur livrés avec padloom2, proposés à la création d'un projecteur.
//
// Du code, jamais des entités : rien n'est écrit dans la base de l'utilisateur, et corriger une
// ligne ici suffit à la corriger partout. Ses modèles à lui restent des entités `fixture_profile`.
import type { FixtureProfile } from '../types';

// Nom, catégorie, puis les rôles dans l'ordre des canaux : le décalage d'un rôle est sa place.
const MODELS: [name: string, category: string, roles: string][] = [
	['Gradateur', 'Traditionnel', 'dimmer'],
	['PAR LED RGB', 'PAR LED', 'red green blue'],
	['PAR LED RGB + dimmer', 'PAR LED', 'dimmer red green blue'],
	['PAR LED RGB + dimmer, strobe', 'PAR LED', 'dimmer red green blue strobe'],
	['PAR LED RGB + programmes', 'PAR LED', 'dimmer red green blue strobe mode speed'],
	['PAR LED RGBW', 'PAR LED', 'red green blue white'],
	['PAR LED RGBW + dimmer', 'PAR LED', 'dimmer red green blue white'],
	['PAR LED RGBW + dimmer, strobe', 'PAR LED', 'dimmer red green blue white strobe'],
	['PAR LED RGBW + programmes', 'PAR LED', 'dimmer red green blue white strobe mode speed'],
	['PAR LED RGBWA+UV', 'PAR LED', 'red green blue white amber uv'],
	['PAR LED RGBWA+UV + dimmer', 'PAR LED', 'dimmer red green blue white amber uv'],
	['PAR LED RGBWA+UV + dimmer, strobe', 'PAR LED', 'dimmer red green blue white amber uv strobe'],
	['Stroboscope', 'Stroboscope', 'dimmer strobe']
];

/** Identifiants négatifs : ils ne servent qu'au menu, et ne croisent jamais ceux de la base. */
export const STOCK_PROFILES: FixtureProfile[] = MODELS.map(([name, category, order], i) => {
	const roles = order.split(' ');
	return {
		id: -1 - i,
		name,
		category,
		channel_count: roles.length,
		roles: Object.fromEntries(roles.map((role, offset) => [role, offset]))
	};
});

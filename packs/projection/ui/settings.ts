// Ce qui dépend de l'ordinateur qui projette, pas du spectacle : le calage de l'image, la caméra
// choisie. Gardé par son navigateur, donc rien ne part avec le projet, et deux ordinateurs ont chacun
// le leur. L'adresse entière fait partie du nom : `/p/projection/ecran?2` a ses propres réglages,
// pour deux vidéoprojecteurs sur le même ordinateur.

type Setting = 'calage' | 'camera';

export const keyOf = (setting: Setting): string =>
	`padloom2.projection.${setting}${location.search}`;

/** `null` si rien n'est gardé, ou si le navigateur ne garde rien. */
export function read(setting: Setting): unknown {
	try {
		return JSON.parse(localStorage.getItem(keyOf(setting)) ?? 'null');
	} catch {
		return null;
	}
}

/** Faux si le navigateur refuse de garder quoi que ce soit. */
export function keep(setting: Setting, value: unknown): boolean {
	try {
		localStorage.setItem(keyOf(setting), JSON.stringify(value));
		return true;
	} catch {
		return false;
	}
}

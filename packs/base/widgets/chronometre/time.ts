/** Ce que dit le serveur. */
export interface ChronoState {
	en_marche: boolean;
	secondes: number;
}

/** Le même temps, rattaché à l'horloge interne de la page : `at`, en ms (`performance.now()`). */
export interface Anchor extends ChronoState {
	at: number;
}

/** En dessous, c'est le trajet de la réponse qui varie : se recaler ferait reculer l'affichage. */
const TOLERANCE_S = 0.5;

export const elapsedAt = (a: Anchor, now: number) =>
	a.en_marche ? a.secondes + Math.max(0, now - a.at) / 1000 : a.secondes;

/** Une réponse demandée à `sent`, reçue à `received` : le serveur a lu l'heure entre les deux. */
export function sync(
	prev: Anchor | null,
	state: ChronoState,
	sent: number,
	received: number
): Anchor {
	const next = { ...state, at: (sent + received) / 2 };
	const close =
		prev?.en_marche &&
		next.en_marche &&
		Math.abs(elapsedAt(prev, next.at) - next.secondes) < TOLERANCE_S;
	return close ? prev : next;
}

/** Toujours avec les heures : « 1:02 » se lirait aussi bien une heure deux qu'une minute deux. */
export function clock(seconds: number): string {
	const s = Math.floor(seconds);
	const two = (n: number) => String(n).padStart(2, '0');
	return `${Math.floor(s / 3600)}:${two(Math.floor(s / 60) % 60)}:${two(s % 60)}`;
}

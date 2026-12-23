import { LATE_MS } from './clock.ts';
import type { Summary } from './signal.ts';

export const MESSAGES = [
	{ id: 'pret', text: 'Prêt' },
	{ id: 'attends', text: 'Attends' },
	{ id: 'probleme', text: 'Problème' },
	{ id: 'retard', text: 'Retard 5 min' }
] as const;

export type MessageId = (typeof MESSAGES)[number]['id'];

export const wordOf = (id: string) => MESSAGES.find((m) => m.id === id)?.text ?? '';

/** Le message d'un autre poste. */
export interface Received {
	de: string;
	message: MessageId;
	geste: string;
	/** Secondes depuis l'envoi. */
	depuis: number;
	/** Quelqu'un l'a touché à ce poste-ci, sur cet écran ou sur un autre. */
	vu: boolean;
}

export interface ThreadState {
	t: number;
	/** Les autres postes joignables, écran visible. */
	presents: string[];
	/** `message` vide : retiré. */
	moi: {
		message: MessageId | '';
		geste: string;
		depuis: number;
		/** Des postes. « Plateau (1 sur 2) » : un de ses deux écrans, sa tablette et un téléphone par exemple. */
		affiche: string[];
		vus: string[];
	} | null;
	autres: Received[];
}

/** Ce qu'on tente d'envoyer, tant que le serveur ne l'a pas confirmé. */
export interface Sending {
	geste: string;
	label: string;
	failed: boolean;
}

/** `ancien` : pas encore vu, mais déjà vieux quand cet écran l'a reçu (coupure, page rechargée). */
export type Look = 'neuf' | 'ancien' | 'vu';

/** Retient quand chaque message est apparu sur cet écran, et avec quel âge. */
export class Arrivals {
	#seen = new Map<string, { at: number; late: boolean }>();

	note(messages: Received[], now: number): void {
		const next = new Map<string, { at: number; late: boolean }>();
		for (const m of messages)
			next.set(m.geste, this.#seen.get(m.geste) ?? { at: now, late: m.depuis * 1000 >= LATE_MS });
		this.#seen = next;
	}

	look(m: Received): Look {
		if (m.vu) return 'vu';
		return this.#seen.get(m.geste)?.late ? 'ancien' : 'neuf';
	}

	/** Depuis combien de millisecondes il est à l'écran. */
	shownFor(m: Received, now: number): number {
		return now - (this.#seen.get(m.geste)?.at ?? now);
	}
}

/** Laisse le temps à l'aller-retour avant de dire que rien ne s'affiche en face. */
const ARRIVAL_S = 1.5;

/** Ce que devient mon message en face. */
export function fate(state: ThreadState): Summary {
	const { presents, moi } = state;
	if (!moi?.message) return { text: '', tone: 'calme' };
	const { vus, affiche, depuis } = moi;
	const alone = new Set([...presents, ...vus]).size <= 1;
	if (vus.length > 0)
		return alone
			? { text: 'Vu', tone: 'bien' }
			: {
					text: `Vu : ${vus.join(', ')}`,
					tone: presents.every((name) => vus.includes(name)) ? 'bien' : 'calme'
				};
	if (presents.length === 0) return { text: 'Pas reçu', tone: 'alerte' };
	if (presents.every((name) => affiche.includes(name)))
		return { text: 'Pas encore vu', tone: 'calme' };
	if (depuis < ARRIVAL_S) return { text: 'Envoi…', tone: 'calme' };
	// La tablette l'affiche, un téléphone montre un signal : dire « pas affiché » serait faux.
	if (affiche.length > 0) return { text: `Affiché : ${affiche.join(', ')}`, tone: 'alerte' };
	return { text: 'Pas encore affiché', tone: 'alerte' };
}

/** Le serveur oublie tout quand il redémarre : un message en place disparaît sans avoir été retiré. */
export const forgotten = (before: ThreadState | null, next: ThreadState): boolean =>
	!!before?.moi?.message && !next.moi;

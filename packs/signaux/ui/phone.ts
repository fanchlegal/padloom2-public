import { wordOf, type Received, type ThreadState } from './messages.ts';
import { phase, type Phase, type PhoneState, type Summary } from './signal.ts';

/** Tout ce que le serveur dit à un téléphone : son signal, les messages des autres, son « Problème ». */
export interface PhoneView extends PhoneState, ThreadState {
	/** Un widget « Messages » existe dans le projet : sans lui, « Problème » ne s'afficherait nulle part. */
	ecrans: boolean;
}

export interface Front {
	phase: Phase;
	/** Le message en plein écran. Jamais avec un signal : lui passe toujours devant. */
	message: Received | null;
	/** Ceux qui attendent derrière ce qui est affiché. */
	waiting: number;
	/** Ce à quoi un doigt répondrait maintenant. Vide : à rien. */
	target: string;
}

export function front(state: PhoneView | null, lost: boolean): Front {
	const now = phase(state, lost);
	const unseen = now === 'perdu' || now === 'absent' ? [] : state!.autres.filter((m) => !m.vu);
	if (now === 'prepare' || now === 'top')
		return {
			phase: now,
			message: null,
			waiting: unseen.length,
			target: now === 'prepare' ? `signal ${state!.geste}` : ''
		};
	const message = unseen[0] ?? null;
	return {
		phase: now,
		message,
		waiting: Math.max(0, unseen.length - 1),
		target: message ? `message ${message.geste}` : ''
	};
}

/** Un doigt déjà en route quand l'écran change n'a pas pu lire ce qu'il touche. Plus long, on perdrait la réponse
 *  de quelqu'un qui attendait, le pouce prêt. */
const READ_MS = 250;
/** Après une réponse, le même doigt qui insiste ne répond pas au message suivant, venu à sa place. */
const REPEAT_MS = 500;

/** Un doigt répond **dès qu'il se pose**, à ce qui est affiché à cet instant. Attendre qu'il se lève faisait
 *  attendre la régie, et le navigateur oublie un doigt qui glisse. */
export class Finger {
	#target = '';
	#since = 0;
	#answered = -Infinity;
	#down = false;

	/** L'écran montre maintenant autre chose. */
	show(target: string, now: number): void {
		if (target === this.#target) return;
		this.#target = target;
		this.#since = now;
	}

	/** Le doigt se pose : ce à quoi il répond, ou rien. */
	down(now: number): string {
		this.#down = true;
		return this.#answer(now);
	}

	/** Le clic qui suit un doigt a déjà compté. Sans doigt (clavier, lecteur d'écran), c'est lui qui répond. */
	click(now: number): string {
		const counted = this.#down;
		this.#down = false;
		return counted ? '' : this.#answer(now);
	}

	#answer(now: number): string {
		if (!this.#target || now - this.#since < READ_MS || now - this.#answered < REPEAT_MS) return '';
		this.#answered = now;
		return this.#target;
	}
}

/** Laisse le temps à l'aller-retour avant de dire que rien ne s'affiche en régie. */
const ARRIVAL_S = 1.5;

/** Ce que devient mon « Problème ». Les noms toujours : « Vu » par la tablette du plateau n'est pas « Vu » par
 *  la régie. */
export function problemFate({ presents, moi }: ThreadState): Summary {
	if (!moi?.message) return { text: '', tone: 'calme' };
	const { vus, affiche, depuis } = moi;
	if (vus.length > 0)
		return {
			text: `Vu : ${vus.join(', ')}`,
			tone: presents.every((name) => vus.includes(name)) ? 'bien' : 'calme'
		};
	if (affiche.length > 0)
		return { text: `Pas encore vu. Affiché : ${affiche.join(', ')}`, tone: 'calme' };
	if (presents.length === 0) return { text: 'Pas reçu : aucun écran en face', tone: 'alerte' };
	if (depuis < ARRIVAL_S) return { text: 'Envoi…', tone: 'calme' };
	return { text: 'Pas encore affiché', tone: 'alerte' };
}

/** Un envoi que le serveur n'a pas encore confirmé. `vise` : le geste que l'on retire, vide pour un envoi. */
export interface Attempt {
	geste: string;
	vise: string;
	failed: boolean;
}

export const settled = (attempt: Attempt, moi: ThreadState['moi']): boolean =>
	moi?.geste === attempt.geste || (!!attempt.vise && moi?.geste !== attempt.vise);

/** Mon « Problème » n'est plus en place sans que ce téléphone l'ait retiré : il faut le dire. */
export function vanished(
	before: ThreadState | null,
	next: ThreadState,
	withdrawn: string
): '' | 'efface' | 'retire' {
	if (!before?.moi?.message || next.moi?.message) return '';
	if (!next.moi) return 'efface';
	return next.moi.geste === withdrawn ? '' : 'retire';
}

export const PROBLEM = wordOf('probleme');

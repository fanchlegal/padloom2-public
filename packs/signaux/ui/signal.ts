/** Ce que le serveur dit d'un poste. */
export interface Signal {
	/** L'heure du serveur, en secondes : sert à reconnaître un message arrivé en retard. */
	t: number;
	signal: 'repos' | 'prepare' | 'top';
	/** Un identifiant par envoi. Vide : rien n'a été envoyé depuis le démarrage de padloom2. */
	geste: string;
	/** Secondes depuis l'envoi. */
	depuis: number;
}

export interface BoothState extends Signal {
	/** Téléphones joignables, écran visible. */
	telephones: number;
	/** Parmi eux, ceux qui affichent ce signal. */
	recus: number;
	/** Parmi eux, ceux qui ont répondu « Prêt ». */
	prets: number;
}

export interface PhoneState extends Signal {
	/** Ce téléphone a répondu « Prêt » à ce signal. */
	pret: boolean;
	/** Faux : la régie a renommé ou effacé ce poste. */
	existe: boolean;
}

/** Au-delà, un « Top » n'est plus un ordre : l'écran repasse au noir et dit depuis quand. */
export const FRESH_TOP_S = 10;

/** Laisse le temps à l'aller-retour avant de dire à la régie qu'un signal n'est pas arrivé. */
const ARRIVAL_S = 1.5;

export const WORDS = { prepare: 'Prépare-toi', top: 'Top' } as const;

export type Phase = 'perdu' | 'absent' | 'repos' | 'prepare' | 'top' | 'passe';

/** Ce que montre le téléphone. Liaison perdue d'abord : une couleur restée à l'écran mentirait. */
export function phase(state: PhoneState | null, lost: boolean): Phase {
	if (lost || !state) return 'perdu';
	if (!state.existe) return 'absent';
	if (state.signal === 'top' && state.depuis >= FRESH_TOP_S) return 'passe';
	return state.signal;
}

export function ago(seconds: number): string {
	if (seconds < 60) return `${Math.floor(seconds)} s`;
	if (seconds < 3600) return `${Math.floor(seconds / 60)} min`;
	return 'plus d’une heure';
}

export interface Summary {
	text: string;
	tone: 'calme' | 'bien' | 'alerte';
}

/** La ligne que la régie lit d'un coup d'œil : la réponse, ou ce qui ne va pas. */
export function summary(state: BoothState | null, lost: boolean): Summary {
	if (lost) return { text: 'padloom2 ne répond pas', tone: 'alerte' };
	if (!state) return { text: 'Connexion…', tone: 'calme' };
	const { signal, telephones, recus, prets, depuis } = state;
	if (telephones === 0) return { text: 'Aucun téléphone', tone: 'alerte' };
	if (signal === 'repos') return { text: 'Au repos', tone: 'calme' };
	const of = (n: number) => (telephones > 1 ? ` : ${n} sur ${telephones}` : '');
	if (signal === 'prepare' && prets > 0)
		return { text: `Prêt${of(prets)}`, tone: prets === telephones ? 'bien' : 'calme' };
	if (recus < telephones)
		return depuis < ARRIVAL_S
			? { text: 'Envoi…', tone: 'calme' }
			: { text: `Pas encore affiché${of(telephones - recus)}`, tone: 'alerte' };
	return { text: signal === 'prepare' ? 'Affiché, sans réponse' : 'Affiché', tone: 'calme' };
}

// Registre des sources d'état live apportées par les packs.
//
// Le Player reçoit des messages WebSocket dont il ne connaît pas le sens : `dmx_state`,
// `audio_progress`, `sequence_tick`… Chacun appartient à un pack, avec l'état qu'il en
// déduit et que ses widgets lisent. Plutôt que de laisser le noyau les interpréter (ce
// qu'il faisait jusqu'à R4b), chaque pack pose un `live.ts` qui dit : voici ma part de
// l'état, voici comment je la charge, voici comment je la mets à jour.
//
// Même principe que le registre de widgets et de pages : un dossier qu'on glob.

/** Programme une mise à jour de la part, `delayMs` plus tard. */
export type Defer<T> = (delayMs: number, update: (current: T) => T) => void;

export interface LiveSource<T = unknown> {
	/** Clé sous laquelle cette part est exposée aux widgets (`live.pack.dmx`). */
	key: string;
	/** Valeur de départ, avant tout chargement — jamais `undefined` côté widget. */
	initial: () => T;
	/** État initial lu depuis l'API à l'ouverture d'une vue. Optionnel. */
	load?: (projectId: number | null, viewId: number) => Promise<T>;
	/** Nouvelle part après un message WebSocket, ou `null` si ce message ne la concerne pas.
	 *
	 *  `later` sert aux mises à jour différées qu'aucun message ne viendra déclencher — le
	 *  retour à zéro d'un voyant « ce bloc vient de partir », par exemple. */
	handle?: (message: Record<string, unknown>, current: T, later: Defer<T>) => T | null;
}

const modules = import.meta.glob<{ source: LiveSource }>('../../../../packs/*/live.ts', {
	eager: true
});

export const SOURCES: LiveSource[] = Object.values(modules)
	.map((m) => m.source)
	.filter(Boolean);

/** Les parts de départ, avant chargement — de quoi rendre une vue sans attendre le réseau. */
export function initialSlices(
	only: (source: LiveSource) => boolean = () => true
): Record<string, unknown> {
	return Object.fromEntries(SOURCES.filter(only).map((s) => [s.key, s.initial()]));
}

/** Charge en parallèle ce que chaque pack sait lire, et ne renvoie que les parts réellement
 *  chargées : l'appelant les pose par-dessus l'état courant. Une part sans `load` (ou en échec :
 *  une vue doit s'afficher même si un périphérique est injoignable) reste donc telle quelle —
 *  un message WebSocket arrivé pendant le chargement n'est pas effacé. */
export async function loadSlices(
	projectId: number | null,
	viewId: number
): Promise<Record<string, unknown>> {
	const slices: Record<string, unknown> = {};
	await Promise.all(
		SOURCES.filter((s) => s.load).map(async (s) => {
			try {
				slices[s.key] = await s.load!(projectId, viewId);
			} catch (e) {
				console.warn(`Pack « ${s.key} » : état live non chargé`, e);
			}
		})
	);
	return slices;
}

/** Applique un message WebSocket. Renvoie les nouvelles parts, ou `null` si aucun pack n'a
 *  reconnu le message (le noyau traite alors lui-même valeur, couleur et commande). */
export function applyMessage(
	message: Record<string, unknown>,
	slices: Record<string, unknown>,
	/** Appelé pour une mise à jour différée d'une part (cf. `Defer`). */
	onDeferred: (key: string, update: (current: unknown) => unknown) => void
): Record<string, unknown> | null {
	let changed: Record<string, unknown> | null = null;
	for (const source of SOURCES) {
		if (!source.handle) continue;
		const later = (delayMs: number, update: (current: unknown) => unknown) => {
			setTimeout(() => onDeferred(source.key, update), delayMs);
		};
		const next = source.handle(message, slices[source.key], later);
		if (next !== null && next !== undefined) {
			changed = { ...(changed ?? slices), [source.key]: next };
		}
	}
	return changed;
}

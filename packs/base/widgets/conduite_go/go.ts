import type { Passage, Progress } from '../conduite/state';

/** Deux GO plus rapprochés que ça : un doigt qui rebondit, pas deux tops.
 *  ponytail: fixe ; en faire un champ si un spectacle a des tops plus serrés. */
export const DOUBLE_GO_MS = 500;

/** Le passage que lancera GO : le prochain, après celui en cours, dont le pad existe. Sans passage en
 *  cours (il a été terminé à la main), on repart après le dernier coché. `null` : la liste est finie. */
export function nextOf(passages: Passage[], state: Progress, pads: Set<number>): Passage | null {
	let at = passages.findIndex((p) => p.id === state.current);
	if (at < 0) at = passages.findLastIndex((p) => state.done.includes(p.id));
	return passages.find((p, i) => i > at && p.pad !== null && pads.has(p.pad)) ?? null;
}

/** GO vient de lancer `next`. Les lignes sans pad enjambées (un entracte) sont cochées avec le passage
 *  d'avant ; un pad introuvable reste décoché, pour que l'oubli se voie. */
export function advance(passages: Passage[], state: Progress, next: Passage): Progress {
	const to = passages.indexOf(next);
	const from = passages.findIndex((p) => p.id === state.current);
	const passed = passages.filter((p, i) => i < to && (i === from || (i > from && p.pad === null)));
	return { current: next.id, done: [...new Set([...state.done, ...passed.map((p) => p.id)])] };
}

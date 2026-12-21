// La règle de sélection, la même sur le plan de feu et sur l'image : le plus proche du pointeur
// gagne, l'objet « devant » gagne à égalité, et re-cliquer au même endroit prend le suivant.
// Fonction pure, testée par `pick.test.mjs` (lancé par `backend/tests/test_simu_pick.py`).

/** Un objet sous le pointeur. `o` : l'objet (`f7` projecteur, `i3` élément, `g0` guirlande,
 * `b0:4` ampoule) ; `k` : la prise attrapée (`t7`, la visée du projecteur 7, a `o = 'f7'` ; `e0:2`, l'accroche côté
 * cour de la guirlande 0, a `o = 'g0'`) ;
 * `d` : distance au centre rapportée à la taille de la zone (0 au centre, dedans si < 1). */
export interface Cand {
	k: string;
	o: string;
	d: number;
	front?: boolean;
}

/** Avance donnée à l'objet « devant » : à moins d'un quart de zone d'écart, il gagne. */
export const TIE = 0.25;

/** Qui passe devant à égalité : le personnage en Tableaux, le projecteur ailleurs. */
export const inFront = (time: string, k: string): boolean =>
	time == 'tab' ? k[0] == 'i' : 'fte'.includes(k[0]);

/** Ce qu'un glissé déplace : sur le plan (`mon`), tout objet (accroche, visée, guirlande et ses bouts,
 * personnage et décor, dont la place est propre à la mémoire). En Vue 3D (`tab`), seulement la
 * visée d'un projecteur ; partir d'un personnage, du décor ou du vide tourne la caméra
 * (décisions de François, 19/12). */
export const movable = (time: string, k: string): boolean =>
	time == 'mon' ? 'ftgei'.includes(k[0]) : time == 'tab' && 'ft'.includes(k[0]);

const score = (c: Cand) => c.d - (c.front ? TIE : 0);

/** Les objets sous le pointeur, du premier choisi au dernier. */
export const order = (cs: Cand[]): Cand[] =>
	cs.filter((c) => c.d < 1).sort((a, b) => score(a) - score(b));

/** Ce qu'attrape un appui, `held` étant l'objet déjà choisi. Si `held` est sous le pointeur,
 * on l'attrape (pour le glisser) et `next` est l'objet suivant dessous : un clic sans glisser
 * le choisit. Sinon on attrape le premier, et `fresh` dit qu'il faut le choisir. */
export function choose(
	cs: Cand[],
	held: string | null
): { grab: Cand; next: Cand | null; fresh: boolean } | null {
	const o = order(cs);
	if (!o.length) return null;
	const i = held == null ? -1 : o.findIndex((c) => c.o === held);
	if (i < 0) return { grab: o[0], next: null, fresh: true };
	const next = [...o.slice(i + 1), ...o.slice(0, i)].find((c) => c.o !== held) ?? null;
	return { grab: o[i], next, fresh: false };
}

/** Distance d'un point au segment [a, b]. */
export function segDist(px: number, py: number, ax: number, ay: number, bx: number, by: number) {
	const dx = bx - ax,
		dy = by - ay,
		l = dx * dx + dy * dy,
		t = l ? Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / l)) : 0;
	return Math.hypot(px - ax - t * dx, py - ay - t * dy);
}

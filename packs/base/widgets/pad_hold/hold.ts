// Combien de temps un appui a vraiment duré. À part du composant pour se tester sans navigateur.

export const DEFAULT_S = 2;
export const MIN_S = 0.5;
export const MAX_S = 10;

/** Au-delà, entre deux images, la page était figée : le relâchement attend peut-être encore son tour. */
export const FROZEN_MS = 250;

export interface Hold {
	/** Ce qui appuie : `pointer`, ou le code de la touche. */
	by: string;
	heldMs: number;
	at: number;
}

/** La durée demandée, en ms. Un champ vidé ou illisible vaut la durée par défaut, jamais zéro. */
export function durationOf(seconds: unknown): number {
	const s = Number(seconds) || DEFAULT_S;
	return Math.min(MAX_S, Math.max(MIN_S, s)) * 1000;
}

export const begin = (by: string, now: number): Hold => ({ by, heldMs: 0, at: now });

/** Une image de plus, toujours appuyé. Le temps où la page était figée ne compte pas : personne ne
 *  regardait si le doigt était encore là. */
export function advance(hold: Hold, now: number): Hold {
	const step = now - hold.at;
	return { ...hold, at: now, heldMs: hold.heldMs + (step > 0 && step <= FROZEN_MS ? step : 0) };
}

export const inside = (
	box: { left: number; right: number; top: number; bottom: number },
	p: { x: number; y: number }
) => p.x >= box.left && p.x <= box.right && p.y >= box.top && p.y <= box.bottom;

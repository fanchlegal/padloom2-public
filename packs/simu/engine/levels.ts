// D'un tableau (niveaux en %, couleurs) aux intensités RVB que le moteur dessine.

import { T, gel } from './catalog';
import { lin, tung } from './math';
import type { Cue, Project, Vec3 } from './types';

/** Intensités d'un tableau, en racines carrées : un fondu linéaire y paraît régulier à l'œil. */
export interface Levels {
	f: Record<string, Vec3>;
	g: Record<string, Vec3[]>;
	ev: number;
}

/** Résout un tableau ; `solo` éteint tout sauf ce projecteur (et toutes les ampoules). */
export function resolve(P: Project, c: Cue, solo: number | null = null): Levels {
	const f: Levels['f'] = {},
		g: Levels['g'] = {};
	for (const x of P.fx) {
		let l = (c.lv[x.id] || 0) / 100;
		if (solo && solo !== x.id) l = 0;
		const t = T[x.t],
			h = Math.tan((x.a * Math.PI) / 360),
			k =
				(t.lm / (Math.PI * h * h)) *
				(x.t == 'par' ? 0.62 : x.t == 'led' ? 0.55 : 1) *
				(x.t == 'dec' ? 0.75 : 1) *
				l *
				l;
		f[x.id] = (
			x.t == 'led'
				? lin(c.co[x.id] || '#ffffff').map((v) => v * k)
				: lin(gel(x.g)[2]).map((v, i) => v * k * tung(l)[i])
		).map((v) => Math.sqrt(Math.max(0, v)));
	}
	for (const x of P.gu) {
		const s = c.g[x.id] || { l: [] };
		g[x.id] = Array.from({ length: x.nb }, (_, i) => {
			const l = solo ? 0 : (s.l[i] || 0) / 100,
				h = lin(s.c?.[i] || x.c[i]);
			return h.map((v) => Math.sqrt(Math.max(0, v * l * l * 34)));
		});
	}
	return { f, g, ev: c.ev || 0 };
}

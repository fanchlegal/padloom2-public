// Fabriquer une mémoire : vide (« + Nouvelle »), en copie (« Dupliquer »), et l'image d'une
// mémoire avec des lumières éteintes pour regarder (Vue 3D, sans toucher la mémoire).
// Fonctions pures, testées par `cues.test.mjs` (lancé par `backend/tests/test_simu_cues.py`).

import type { Cue, Project } from '../engine/types';

/** Une mémoire neuve, jouée (ni variante, ni brouillon, ni mémoire padloom2 encore). */
function fresh(c: Cue, id: string, n: string): Cue {
	Object.assign(c, { id, de: null, n, v: 'A', txt: '' });
	delete c.br;
	delete c.scene_id;
	delete c.sm;
	return c;
}

/** Copie complète de `from` (niveaux, couleurs, places) sous `id` et `n`. */
export const copyCue = (from: Cue, id: string, n: string): Cue =>
	fresh(JSON.parse(JSON.stringify(from)), id, n); // JSON : un `$state` Svelte est un proxy

/** Une mémoire vide, partie de `from` : tout à 0 (guirlandes comprises), aucun personnage ni
 * décor posé (`on: 0`, leur place de `from` gardée pour les reposer). */
export function blankCue(P: Project, from: Cue, id: string, n: string): Cue {
	const c = copyCue(from, id, n);
	c.lv = Object.fromEntries(P.fx.map((f) => [f.id, 0]));
	for (const g of P.gu) c.g[g.id] = { ...c.g[g.id], l: Array(g.nb).fill(0) };
	for (const p of Object.values(c.pl)) p.on = 0;
	return c;
}

/** `c` vue avec les lumières de `off` éteintes (`f7` projecteur, `gA` guirlande) : une copie,
 * `c` n'est pas touchée. */
export function dark(c: Cue, off: Iterable<string>): Cue {
	const d: Cue = { ...c, lv: { ...c.lv }, g: { ...c.g } };
	for (const k of off) {
		const id = k.slice(1);
		if (k[0] == 'f') d.lv[id] = 0;
		else if (d.g[id]) d.g[id] = { ...d.g[id], l: d.g[id].l.map(() => 0) };
	}
	return d;
}

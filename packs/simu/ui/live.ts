// Le direct : les trames Art-Net reçues (via `/ws/simu`) deviennent les niveaux d'un
// tableau. La conversion est celle des mémoires (`scenes.ts`), dans l'autre sens : mêmes rôles,
// même règle du PAR LED sans `dimmer`. Logique pure, testée par `live.test.mjs`.

import type { Cue } from '../engine/types';
import type { Light, PatchFixture } from './patch.ts';
import { apply, channels } from './scenes.ts';

/** Trames reçues : univers Art-Net -> ses 512 valeurs. */
export type Frames = Record<string, number[]>;

/**
 * Le tableau `c` (placements, exposition) avec les niveaux et couleurs que les trames donnent
 * aux projecteurs et guirlandes au patch. `universe` : univers Art-Net de chaque périphérique
 * (`device_id`). Un canal dont l'univers n'a rien reçu garde la valeur du tableau.
 */
export function liveCue(
	c: Cue,
	fx: Light[],
	patch: Map<number, PatchFixture>,
	universe: Map<number, number>,
	frames: Frames
): Cue {
	const n: Cue = {
		...c,
		lv: { ...c.lv },
		co: { ...c.co },
		g: JSON.parse(JSON.stringify(c.g ?? {}))
	};
	const ch = channels(n, fx, patch),
		got = new Set<string>();
	for (const k of ch.keys()) {
		const [d, a] = k.split(':').map(Number),
			v = frames[universe.get(d) ?? -1]?.[a - 1];
		if (v != null) {
			ch.set(k, v);
			got.add(k);
		}
	}
	apply(n, fx, patch, ch, got);
	return n;
}


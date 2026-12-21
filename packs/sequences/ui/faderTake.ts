/**
 * ● Enregistrer, pour un fader : réduit le flot de valeurs (`widget_value`, une toutes les ~30 ms
 * pendant un glisser) à quelques points, pour que la piste reste recalable à la souris.
 *
 * Un point est posé : au départ d'un geste, sauf si le fader y est déjà (même valeur que le
 * dernier point posé) ; à chaque changement de sens (le point de rebroussement) ; dès que la
 * valeur s'est éloignée de `STEP` du dernier point posé ; et à l'arrêt (aucune valeur depuis
 * `IDLE_MS`, appelé par l'éditeur via `stop()`).
 *
 * Rejoué, chaque point remet le fader à sa valeur d'un coup et la tient jusqu'au suivant. Un point
 * de pas est donc daté du moment où le fader passait à mi-chemin entre le point d'avant et lui :
 * le rejeu est en avance sur la moitié de la marche, en retard sur l'autre, et l'écart au geste
 * réel tombe de `STEP` à `STEP / 2`, sans un point de plus.
 *
 * Une même valeur répétée pendant un geste est ignorée (fader tenu en butée).
 */

// ponytail: réglages à l'œil (cf. DEC-151) ; STEP plus petit = rejeu plus fidèle, plus de blocs.
export const STEP = 0.1;
export const IDLE_MS = 250;

export type FaderPoint = { t: number; v: number };

export class FaderTake {
	/** Dernière valeur reçue. */
	#prev: FaderPoint | null = null;
	/** Dernier point posé : survit d'un geste à l'autre. */
	#placed: FaderPoint | null = null;
	/** Les valeurs reçues depuis le dernier point posé, pour dater le suivant à mi-chemin. */
	#since: FaderPoint[] = [];
	#dir = 0;
	#moving = false;

	push(t: number, v: number): FaderPoint[] {
		const point = { t, v };
		if (!this.#moving) {
			this.#moving = true;
			this.#dir = 0;
			this.#prev = point;
			this.#since = [];
			return this.#placed?.v === v ? [] : [this.#place(point)];
		}
		const prev = this.#prev!;
		if (v === prev.v) return [];
		const out: FaderPoint[] = [];
		const dir = Math.sign(v - prev.v);
		if (this.#dir !== 0 && dir !== this.#dir && this.#placed!.v !== prev.v) out.push(this.#place(prev));
		this.#dir = dir;
		this.#prev = point;
		this.#since.push(point);
		const from = this.#placed!.v;
		if (Math.abs(v - from) >= STEP - 1e-9) {
			const half = (from + v) / 2;
			const mid = this.#since.find((p) => (p.v - half) * dir >= 0)!;
			out.push(this.#place({ t: mid.t, v }));
		}
		return out;
	}

	stop(): FaderPoint[] {
		if (!this.#moving) return [];
		this.#moving = false;
		return this.#placed!.v === this.#prev!.v ? [] : [this.#place(this.#prev!)];
	}

	#place(point: FaderPoint): FaderPoint {
		this.#placed = point;
		this.#since = [];
		return point;
	}
}

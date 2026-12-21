// La timeline suit la tête de lecture pendant ● et ▶ ; un défilement horizontal à la main l'arrête
// jusqu'au prochain démarrage de la lecture. Sans import : testé par `node --test` (follow.test.mjs).

const MARGIN = 40; // px laissés devant la tête de lecture, à droite comme après un saut

/**
 * Le `scrollLeft` qui remet la tête de lecture (`x`, en px depuis le bord gauche du contenu) dans la
 * partie visible des pistes, ou `null` si elle y est déjà. `header` = largeur de la colonne des noms
 * de piste, collée à gauche par-dessus le contenu. On défile par page : la tête repart près du bord
 * gauche, plutôt qu'un défilement continu qui ferait bouger les blocs sous la souris en permanence.
 */
export function followScroll(
	x: number,
	scrollLeft: number,
	clientWidth: number,
	header: number
): number | null {
	if (x >= scrollLeft + header && x <= scrollLeft + clientWidth - MARGIN) return null;
	return Math.max(0, x - header - MARGIN);
}

export class PlayheadFollower {
	#el: HTMLElement;
	#following = false;
	#wasPlaying = false;
	#expected: number;

	constructor(el: HTMLElement) {
		this.#el = el;
		this.#expected = el.scrollLeft;
		el.addEventListener('scroll', this.#onScroll);
	}

	// Un `scrollLeft` qu'on n'a pas posé soi-même = un défilement à la main (molette, barre, trackpad).
	// Le défilement vertical (changer de piste) ne compte pas.
	#onScroll = () => {
		if (Math.abs(this.#el.scrollLeft - this.#expected) > 1) this.#following = false;
		this.#expected = this.#el.scrollLeft;
	};

	update(x: number, header: number, playing: boolean) {
		if (playing && !this.#wasPlaying) this.#following = true;
		this.#wasPlaying = playing;
		if (!playing || !this.#following) return;
		const next = followScroll(x, this.#el.scrollLeft, this.#el.clientWidth, header);
		if (next === null) return;
		this.#el.scrollLeft = next;
		this.#expected = this.#el.scrollLeft; // relu : le navigateur peut l'avoir borné
	}

	dispose() {
		this.#el.removeEventListener('scroll', this.#onScroll);
	}
}

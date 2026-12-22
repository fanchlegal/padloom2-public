// La couche du fond : l'image, la vidéo ou la caméra projetée, ou le noir. Chaque geste pose un écran
// entier (noir, avec son contenu au milieu) par-dessus les précédents et le fait apparaître. Un geste
// lancé pendant un fondu part donc de ce qui est à l'écran, quel que soit l'état du fondu ; les écrans
// du dessous sont retirés une fois couverts.

import { CameraError, type Trouble } from './camera';
import { loudness, startAt } from './mix';
import { freeze, painted, prepare, prepareCamera, release } from './video';

export interface Backdrop {
	fondu: number;
	/** Une image, ou le noir (`null`)… */
	image?: string | null;
	/** … ou la caméra de l'ordinateur qui projette… */
	camera?: true;
	/** … ou une vidéo, demandée il y a `depuis` secondes. `geste` change à chaque demande. */
	video?: string;
	fin?: 'garde' | 'boucle' | 'noir';
	geste?: string;
	depuis?: number;
}

/** Ce que la régie apprend de cet écran. */
export interface Report {
	etat: 'ok' | 'charge' | 'fini' | 'illisible';
	/** Faux : le navigateur coupe le son tant que personne n'a cliqué dans la page. */
	son: boolean;
	/** Pourquoi la caméra demandée n'est pas à l'écran, ou n'y est plus. */
	camera: Trouble | null;
}

interface Shown {
	el: HTMLElement;
	video?: HTMLVideoElement;
	since: number;
	ms: number;
}

const BLACK = 'noir';
const CAMERA = 'camera';
/** Un message toutes les deux secondes : six secondes sans rien. */
const STUCK_CHECKS = 3;

function emptyLayer(): HTMLElement {
	const el = document.createElement('div');
	el.className = 'layer';
	return el;
}

export class BackdropLayer {
	/** Ce qui est demandé, peut-être encore en chargement. */
	private wanted = BLACK;
	/** Ce qui est à l'écran, ou en train d'y arriver. */
	private shown = BLACK;
	/** Ce qui n'a pas pu être montré. */
	private failed = '';
	private trouble: Trouble | null = null;
	private stack: Shown[] = [];
	private loading?: HTMLVideoElement;
	private mixing?: ReturnType<typeof setTimeout>;
	/** La vidéo demandée est allée au bout. */
	private over = false;
	/** La vidéo à l'écran, et quand elle aurait commencé si elle n'avait jamais attendu. */
	private playing?: { fond: Backdrop; origin: number };
	/** Depuis combien de messages elle n'avance ni ne se charge plus. */
	private still = 0;
	private trace = '';
	/** Le son a été refusé, ou accepté ; `undefined` : aucune vidéo encore. */
	private sound?: boolean;

	constructor(
		private host: HTMLElement,
		private changed: () => void
	) {}

	/** À rappeler avec le même état autant qu'on veut : sans changement, rien ne bouge. `atOnce` : sans
	 *  le fondu d'arrivée. */
	async show(fond: Backdrop, atOnce = false): Promise<void> {
		const key = fond.camera ? CAMERA : (fond.geste ?? fond.image ?? BLACK);
		if (key === this.wanted) {
			// Retour à ce qui est resté à l'écran : ce qui n'a pas pu s'ouvrir n'est plus demandé.
			if (this.failed && this.failed !== key) this.fail('');
			return;
		}
		this.wanted = key;
		if (this.failed !== key) this.fail('');
		if (this.loading) release(this.loading);
		this.loading = undefined;

		const fondu = atOnce ? 0 : fond.fondu;
		const el = emptyLayer();
		let video: HTMLVideoElement | undefined;
		try {
			// Tout est chargé avant que le fondu commence, jamais à moitié peint.
			if (fond.camera) {
				video = this.loading = document.createElement('video');
				this.changed();
				await prepareCamera(video);
				el.style.opacity = '0';
				el.append(video);
				this.host.append(el);
				await painted(video);
			} else if (fond.video) {
				video = this.loading = document.createElement('video');
				this.changed(); // « chargement », le temps que ça dure
				await prepare(video, fond.video, fond.fin === 'boucle', startAt(fond.depuis ?? 0));
				if (fondu > 0) video.volume = 0;
				el.style.opacity = '0';
				el.append(video);
				this.host.append(el);
				if (!video.ended) {
					await this.start(video);
					await painted(video);
				} else if (fond.fin === 'noir') {
					// Page rechargée une fois la vidéo finie : le noir, sans repasser par sa dernière image.
					release(video);
					video = undefined;
					el.replaceChildren();
				}
			} else if (fond.image) {
				const img = new Image();
				img.decoding = 'sync';
				img.draggable = false;
				img.src = fond.image;
				await img.decode();
				el.append(img);
			}
		} catch (e) {
			// Introuvable ou illisible : l'écran ne change pas, le prochain rappel réessaiera.
			el.remove();
			if (video) release(video);
			if (this.wanted === key) {
				this.loading = undefined;
				this.wanted = this.shown;
				this.fail(key, e);
				this.changed();
			}
			return;
		}
		if (this.wanted !== key) {
			// Un geste plus récent a pris la main.
			el.remove();
			if (video) release(video);
			return;
		}
		this.loading = undefined;
		this.fail('');
		this.shown = key;
		this.over = !!fond.video && !video;
		const mine = this.reveal(el, fondu, video);
		if (video) {
			this.playing = { fond, origin: performance.now() - video.currentTime * 1000 };
			const ended = () => {
				if (this.top !== mine) return; // déjà recouverte
				this.over = true;
				if (fond.fin === 'noir') this.reveal(emptyLayer(), fond.fondu);
				this.changed();
			};
			const lost = () => {
				if (fond.camera) freeze(video);
				if (this.top !== mine) return;
				// Abîmée plus loin, ou coupée du serveur : `check` la rouvrira.
				this.still = STUCK_CHECKS;
				this.fail(key, fond.camera && new CameraError('absente'));
				this.changed();
			};
			video.onended = ended;
			video.onerror = lost;
			if (video.ended) ended();
			if (fond.camera) {
				// Débranchée, ou autorisation retirée. La vidéo, elle, n'en dit rien.
				const [track] = (video.srcObject as MediaStream).getVideoTracks();
				track.onended = lost;
				if (track.readyState === 'ended') lost();
			}
		}
		this.changed();
	}

	/** À appeler à chaque message du serveur, qui est donc joignable. Une vidéo qui n'avance plus et ne
	 *  reçoit plus rien (câble débranché, serveur relancé) ne repart pas toujours seule : on la rouvre
	 *  où elle devrait en être. */
	check(): void {
		const video = this.top?.video;
		if (!video || this.over || this.loading || this.wanted !== this.shown) return;
		if (video.paused && !video.error) video.play().catch(() => {}); // mise en pause par le système
		const { buffered } = video;
		const trace = `${video.currentTime} ${buffered.length && buffered.end(buffered.length - 1)}`;
		if (trace !== this.trace && !this.failed) this.still = 0;
		this.trace = trace;
		if (this.still++ < STUCK_CHECKS || !this.playing) return;
		const { fond, origin } = this.playing;
		this.still = 0;
		this.wanted = '';
		this.show({ ...fond, depuis: (performance.now() - origin) / 1000 }, true);
	}

	/** Une autre caméra vient d'être choisie : celle qui est à l'écran lui laisse la place. */
	changeCamera(): void {
		if (this.shown !== CAMERA || this.wanted !== CAMERA) return; // `show` prendra la bonne
		this.wanted = '';
		this.show({ camera: true, fondu: 0 }, true);
	}

	private fail(key: string, why?: unknown): void {
		this.failed = key;
		this.trouble = why instanceof CameraError ? why.why : key === CAMERA ? 'muette' : null;
		if (this.trouble) this.still = STUCK_CHECKS; // rebranchée, elle revient au prochain message
	}

	report(): Report {
		const video = this.top?.video;
		const waiting = this.wanted !== this.shown || (video && !video.ended && video.readyState < 3);
		return {
			etat: this.failed ? 'illisible' : waiting ? 'charge' : this.over ? 'fini' : 'ok',
			// Avant la première vidéo : un clic, celui du plein écran par exemple, suffira.
			son: this.sound ?? navigator.userActivation?.hasBeenActive ?? true,
			camera: this.trouble
		};
	}

	/** Quelqu'un a cliqué dans la page : le navigateur accepte maintenant le son. */
	allowSound(): void {
		if (navigator.userActivation && !navigator.userActivation.hasBeenActive) return;
		this.sound = undefined;
		for (const { video } of this.stack) if (video) video.muted = false;
		if (this.loading) this.loading.muted = false;
		this.changed();
	}

	clear(): void {
		clearTimeout(this.mixing);
		if (this.loading) release(this.loading);
		this.drop(this.stack.length);
	}

	private get top(): Shown | undefined {
		return this.stack.at(-1);
	}

	/** Un navigateur refuse la lecture sonore tant que personne n'a cliqué dans la page. La vidéo
	 *  joue alors muette plutôt que pas du tout, et la régie l'apprend. */
	private async start(video: HTMLVideoElement): Promise<void> {
		try {
			await video.play();
			this.sound = true;
		} catch (e) {
			if ((e as DOMException).name !== 'NotAllowedError') throw e;
			this.sound = false;
			video.muted = true;
			await video.play();
		}
	}

	/** Pose un écran prêt sur la pile et le fait apparaître. */
	private reveal(el: HTMLElement, fondu: number, video?: HTMLVideoElement): Shown {
		const mine: Shown = { el, video, since: performance.now(), ms: fondu * 1000 };
		this.stack.push(mine);
		if (this.host.lastElementChild !== el) this.host.append(el);
		el.style.opacity = '';
		const uncover = () => this.drop(this.stack.indexOf(mine));
		if (fondu > 0) el.animate([{ opacity: 0 }, { opacity: 1 }], mine.ms).onfinish = uncover;
		else uncover();
		this.mix();
		return mine;
	}

	private drop(count: number): void {
		for (const { el, video } of this.stack.splice(0, count)) {
			if (video) release(video);
			el.remove();
		}
	}

	/** Le son suit l'image : chaque vidéo s'entend autant qu'elle se voit. */
	private mix = (): void => {
		clearTimeout(this.mixing);
		const now = performance.now();
		const seen = this.stack.map(({ since, ms }) => (ms ? Math.min(1, (now - since) / ms) : 1));
		loudness(seen).forEach((volume, i) => {
			const { video } = this.stack[i];
			if (video) video.volume = volume;
		});
		if (seen.some((s) => s < 1)) this.mixing = setTimeout(this.mix, 40);
	};
}

// Ouvrir et fermer une vidéo, ou une caméra. Une boucle d'attente plutôt que des événements : leur
// ordre change d'un navigateur à l'autre, l'état de la vidéo, non.

import { CameraError, openCamera, stop } from './camera';

const ENOUGH_MS = 2000;
/** Le temps laissé à une caméra pour donner sa première image. */
const CAMERA_MS = 10_000;
const released = new WeakSet<HTMLVideoElement>();
const sleep = (ms: number) => new Promise<void>((done) => setTimeout(done, ms));

async function until(video: HTMLVideoElement, ok: () => boolean): Promise<void> {
	while (!ok()) {
		if (video.error) throw video.error;
		if (released.has(video)) throw new Error('abandonnée');
		await sleep(20);
	}
}

/** Charge la vidéo, placée à `at` secondes, jusqu'à ce qu'elle puisse jouer sans s'arrêter. Échoue
 *  si le navigateur ne sait pas la lire. */
export async function prepare(
	video: HTMLVideoElement,
	url: string,
	loop: boolean,
	at: number
): Promise<void> {
	video.playsInline = true;
	video.preload = 'auto';
	video.loop = loop;
	video.src = url;
	await until(video, () => video.readyState >= 1);
	// Le navigateur lit parfois le son d'un fichier dont il ne connaît pas l'image.
	if (!video.videoWidth) throw new Error('aucune image');
	if (at) {
		const end = video.duration; // infinie pour certains enregistrements : le navigateur borne
		video.currentTime = loop && isFinite(end) ? at % end : Math.min(at, end);
		await until(video, () => !video.seeking);
	}
	const since = performance.now();
	await until(video, () => {
		if (video.ended) return video.readyState >= 2;
		// Assez d'avance d'après le navigateur ; sur un réseau lent il peut ne jamais le dire.
		return (
			video.readyState >= 4 || (video.readyState >= 3 && performance.now() - since > ENOUGH_MS)
		);
	});
}

/** Branche la caméra de cet ordinateur sur la vidéo, jusqu'à sa première image. */
export async function prepareCamera(video: HTMLVideoElement): Promise<void> {
	video.playsInline = true;
	video.muted = true;
	const stream = await openCamera(false);
	// Autre chose a été demandé pendant qu'elle s'ouvrait : elle ne reste pas allumée.
	if (released.has(video)) stop(stream);
	else video.srcObject = stream;
	const since = performance.now();
	await until(video, () => {
		if (performance.now() - since > CAMERA_MS) throw new CameraError('muette');
		return video.readyState >= 2 && video.videoWidth > 0;
	});
	await video.play();
}

/** Remplace une caméra qui vient de se couper par sa dernière image. À appeler dès l'événement : le
 *  navigateur passe au noir juste après. */
export function freeze(video: HTMLVideoElement): void {
	const still = document.createElement('canvas');
	still.width = video.videoWidth;
	still.height = video.videoHeight;
	still.getContext('2d')?.drawImage(video, 0, 0);
	video.replaceWith(still);
}

/** Attend qu'une image soit vraiment affichée : sans cela, un changement d'un coup passerait par un
 *  éclair noir. Une fenêtre cachée n'affiche rien, d'où la limite. */
export function painted(video: HTMLVideoElement): Promise<void> {
	return Promise.race([
		sleep(500),
		new Promise<void>((done) => video.requestVideoFrameCallback?.(() => done()))
	]);
}

/** Coupe la vidéo et son téléchargement, ou éteint la caméra. */
export function release(video: HTMLVideoElement): void {
	released.add(video);
	video.onended = video.onerror = null;
	video.pause();
	if (video.srcObject) stop(video.srcObject as MediaStream);
	video.srcObject = null;
	video.removeAttribute('src');
	video.load();
}

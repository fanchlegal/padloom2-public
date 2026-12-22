// La caméra de l'ordinateur où la page est ouverte. Image seule : le son n'est jamais demandé.

import { keep, read } from './settings';

/** Pourquoi la caméra ne vient pas. Les mots sont dans `troubles.ts`. */
export type Trouble = 'http' | 'autoriser' | 'refusee' | 'absente' | 'muette';

export class CameraError extends Error {
	constructor(readonly why: Trouble) {
		super(why);
	}
}

export interface Camera {
	id: string;
	name: string;
}

// L'image demandée : sans cela, un navigateur se contente souvent de 640 × 480.
const PICTURE = {
	width: { ideal: 1920 },
	height: { ideal: 1080 },
	frameRate: { ideal: 30 }
};

/** Ce navigateur ne dit jamais « accordé », même caméra ouverte (Safari) : une ouverture réussie
 *  dans cette page suffit alors. */
let vague = false;

async function permission(): Promise<PermissionState> {
	try {
		return (await navigator.permissions.query({ name: 'camera' as PermissionName })).state;
	} catch {
		return 'prompt'; // navigateur qui ne sait pas répondre
	}
}

export async function cameras(): Promise<Camera[]> {
	const devices = await navigator.mediaDevices.enumerateDevices();
	return devices
		.filter((d) => d.kind === 'videoinput')
		.map((d) => ({ id: d.deviceId, name: d.label }));
}

/** La caméra retenue pour cet écran ; `null` tant qu'aucune n'a été ouverte. */
export function chosen(): Camera | null {
	const kept = read('camera') as Camera | null;
	return typeof kept?.id === 'string' && typeof kept.name === 'string' ? kept : null;
}

export const choose = (camera: Camera): boolean => keep('camera', camera);

export const stop = (stream: MediaStream): void => stream.getTracks().forEach((t) => t.stop());

async function find({ id, name }: Camera): Promise<string> {
	let all = await cameras();
	if (all.length && !all.some((c) => c.name)) {
		// Avant l'autorisation, le navigateur tait les noms.
		stop(await navigator.mediaDevices.getUserMedia({ video: true }));
		all = await cameras();
	}
	const found = all.find((c) => c.id === id) ?? all.find((c) => c.name === name);
	if (!found) throw new CameraError('absente');
	return found.id;
}

/** Ouvre la caméra retenue, et jamais une autre à sa place : le public pourrait voir la régie. Sans
 *  choix encore, celle du navigateur, qui est alors retenue.
 *
 *  `ask` : quelqu'un règle l'écran, le navigateur peut poser sa question. Sinon elle s'afficherait
 *  devant le public : on renonce. */
export async function openCamera(ask: boolean): Promise<MediaStream> {
	if (!navigator.mediaDevices?.getUserMedia) throw new CameraError('http');
	if (!ask) {
		const state = await permission();
		if (state === 'denied') throw new CameraError('refusee');
		if (state === 'prompt' && !vague) throw new CameraError('autoriser');
	}
	try {
		const wanted = chosen();
		const stream = await navigator.mediaDevices.getUserMedia({
			audio: false,
			video: wanted ? { ...PICTURE, deviceId: { exact: await find(wanted) } } : PICTURE
		});
		vague = (await permission()) === 'prompt';
		if (!wanted) {
			const [track] = stream.getVideoTracks();
			choose({ id: track.getSettings().deviceId ?? '', name: track.label });
		}
		return stream;
	} catch (e) {
		if (e instanceof CameraError) throw e;
		const { name } = e as DOMException;
		if (name === 'NotAllowedError' || name === 'SecurityError') throw new CameraError('refusee');
		if (name === 'NotFoundError' || name === 'OverconstrainedError')
			throw new CameraError('absente');
		throw new CameraError('muette'); // prise par un autre logiciel, en panne
	}
}

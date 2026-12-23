import { request } from '$lib/api';
import type { Trouble } from './ui/camera';

export interface ProjectionFile {
	/** Ce qu'un bloc enregistre : le chemin dans le magasin de fichiers. */
	id: string;
	name: string;
	url: string;
	size: number;
}

/** Ce qui projette un fichier. `scripts` : où un script écrit son nom. */
export interface FileUsage {
	blocks: number;
	places: string[];
	scripts: string[];
}

export interface Screens {
	/** Le fichier demandé, `camera`, `noir`, ou `null` si rien ne l'a été depuis le démarrage. */
	projete: string | null;
	/** Un par écran ouvert. `son` faux : le navigateur le coupe tant que personne n'a cliqué.
	 *  `camera` : pourquoi elle ne vient pas. `reglage` : le public voit la mire. */
	ecrans: {
		etat: 'ok' | 'charge' | 'fini' | 'illisible';
		son: boolean;
		camera: Trouble | null;
		reglage: boolean;
	}[];
}

/** `fetch` ne dit pas où en est un envoi, et une vidéo peut prendre plusieurs minutes. */
function send(url: string, body: Blob, progress: (share: number) => void): Promise<ProjectionFile> {
	return new Promise((resolve, reject) => {
		const xhr = new XMLHttpRequest();
		xhr.open('POST', url);
		xhr.setRequestHeader('Content-Type', 'application/octet-stream');
		xhr.upload.onprogress = (e) => progress(e.loaded / e.total);
		xhr.onerror = () => reject(new Error('envoi interrompu'));
		xhr.onload = () => {
			let answer: ProjectionFile & { detail?: string };
			try {
				answer = JSON.parse(xhr.responseText);
			} catch {
				return reject(new Error(`Erreur ${xhr.status}`));
			}
			if (xhr.status === 201) resolve(answer);
			else reject(new Error(answer.detail ?? `Erreur ${xhr.status}`));
		};
		xhr.send(body);
	});
}

export const projectionApi = {
	listImages: () => request<ProjectionFile[]>('/api/projection/images'),
	listVideos: () => request<ProjectionFile[]>('/api/projection/videos'),
	usage: (name: string) =>
		request<FileUsage>(`/api/projection/usage?name=${encodeURIComponent(name)}`),
	screens: () => request<Screens>('/api/projection/ecrans'),
	/** Les surtitres que donnerait ce texte, sans rien enregistrer. */
	splitSurtitles: (texte: string) =>
		request<string[]>('/api/projection/surtitres/decoupe', {
			method: 'POST',
			body: JSON.stringify({ texte })
		}),

	uploadImage: async (file: File) => {
		const body = new FormData();
		body.append('file', file);
		// Pas `request` : il annonce du JSON, or c'est un formulaire.
		const res = await fetch('/api/projection/images', { method: 'POST', body });
		if (!res.ok) {
			const error = await res.json().catch(() => ({}));
			throw new Error(error.detail ?? `Erreur ${res.status}`);
		}
		return res.json() as Promise<ProjectionFile>;
	},

	uploadVideo: (file: File, progress: (share: number) => void) =>
		send(`/api/projection/videos?name=${encodeURIComponent(file.name)}`, file, progress),

	deleteImage: (name: string) =>
		request<void>(`/api/projection/images/${encodeURIComponent(name)}`, { method: 'DELETE' }),
	deleteVideo: (name: string) =>
		request<void>(`/api/projection/videos/${encodeURIComponent(name)}`, { method: 'DELETE' })
};

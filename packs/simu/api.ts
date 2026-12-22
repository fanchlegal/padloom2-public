// Les routes que ce pack apporte, côté client.

import { request } from '$lib/api';
import type { Project } from './engine/types';

export interface Version {
	id: string;
	nom: string;
	date: string;
	rendus: string[];
}

/** Le spectacle d'un projet padloom2 : un par projet. */
export const showUrl = (pid: number) => `/api/simu/projets/${pid}`;
const json = (method: string, body: unknown): RequestInit => ({
	method,
	body: JSON.stringify(body)
});

export const simuApi = {
	example: () => request<Project>('/api/simu/exemple'),
	/** Valide un projet et le migre au schéma courant (les fichiers du prototype sont en v: 1). */
	importProject: (doc: unknown) => request<Project>('/api/simu/import', json('POST', doc)),

	readShow: (pid: number) => request<Project>(showUrl(pid)),
	saveShow: (pid: number, doc: Project) =>
		request<{ enregistre: string }>(showUrl(pid), json('PUT', doc)),

	versions: (pid: number) => request<Version[]>(`${showUrl(pid)}/versions`),
	createVersion: (pid: number, nom: string) =>
		request<{ id: string }>(`${showUrl(pid)}/versions`, json('POST', { nom })),
	renameVersion: (pid: number, id: string, nom: string) =>
		request<{ id: string; nom: string }>(
			`${showUrl(pid)}/versions/${encodeURIComponent(id)}`,
			json('PATCH', { nom })
		),
	restoreVersion: (pid: number, id: string) =>
		request<Project>(`${showUrl(pid)}/versions/${encodeURIComponent(id)}/restaurer`, {
			method: 'POST'
		}),

	/** Garde une image ou un PDF dans le projet, rattaché à la version de l'état enregistré. */
	saveRender: async (pid: number, nom: string, blob: Blob, tableau?: string) => {
		const q = tableau ? `&tableau=${encodeURIComponent(tableau)}` : '';
		const res = await fetch(`${showUrl(pid)}/rendus?nom=${encodeURIComponent(nom)}${q}`, {
			method: 'POST',
			headers: { 'Content-Type': blob.type || 'application/octet-stream' },
			body: blob
		});
		if (!res.ok)
			throw new Error((await res.json().catch(() => ({}))).detail ?? `Erreur ${res.status}`);
		return (await res.json()) as { version: string; fichier: string };
	},
	/** Garde un `.glb` dans le projet ; rend l'empreinte qui le désigne (`Item.m`). */
	saveModel: async (pid: number, nom: string, bytes: ArrayBuffer) => {
		const res = await fetch(`${showUrl(pid)}/modeles?nom=${encodeURIComponent(nom)}`, {
			method: 'POST',
			headers: { 'Content-Type': 'model/gltf-binary' },
			body: bytes
		});
		if (!res.ok)
			throw new Error((await res.json().catch(() => ({}))).detail ?? `Erreur ${res.status}`);
		return ((await res.json()) as { hash: string }).hash;
	},
	readModel: async (pid: number, hash: string) => {
		const res = await fetch(`${showUrl(pid)}/modeles/${hash}`);
		if (!res.ok) throw new Error('Un objet importé est introuvable dans ce projet.');
		return res.arrayBuffer();
	},
	/** `{id du tableau: fichier}` : l'image de référence de chaque tableau qui en a une. */
	references: (pid: number) => request<Record<string, string>>(`${showUrl(pid)}/references`),
	renderUrl: (pid: number, fichier: string) =>
		`${showUrl(pid)}/rendus/${encodeURIComponent(fichier)}`
};

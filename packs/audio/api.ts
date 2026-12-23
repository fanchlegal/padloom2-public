// Les routes que ce pack apporte, côté client. Déplacées du noyau en R4b.

import { request } from '$lib/api';

/** Un son du projet : son niveau perçu, la correction proposée (0 = rien) et celle acceptée. */
export interface SoundLevel {
	file: string;
	state: 'measured' | 'pending' | 'silent' | 'missing' | 'unreadable' | 'unused';
	/** L'empreinte du contenu : c'est elle que désigne une correction, pas le nom du fichier. */
	sound: string | null;
	lufs: number | null;
	proposal: number;
	gain: number | null;
	/** La correction fait partie de ce projet-ci. */
	here: boolean;
}

export interface SoundLevels {
	target: number;
	sounds: SoundLevel[];
}

/** Ce qui joue un fichier. `scripts` : où un script écrit son nom, à changer à la main. */
export interface FileUsage {
	blocks: number;
	places: string[];
	scripts: string[];
}

/** `device` nul : la sortie par défaut. `missing` : la sortie choisie, si elle n'est pas là. */
export interface OutputState {
	device: number | null;
	missing: string | null;
}

export const audioApi = {
	getSoundLevels: (projectId: number) =>
		request<SoundLevels>(`/api/audio/levels?project_id=${projectId}`),
	acceptSoundLevels: (project_id: number, files: string[]) =>
		request<SoundLevels>('/api/audio/levels/accept', {
			method: 'POST',
			body: JSON.stringify({ project_id, files })
		}),
	removeSoundLevels: (project_id: number, sounds: string[]) =>
		request<SoundLevels>('/api/audio/levels/remove', {
			method: 'POST',
			body: JSON.stringify({ project_id, sounds })
		}),
	listAudioOutputDevices: () =>
		request<{ index: number; name: string; is_default: boolean }[]>('/api/audio/output-devices'),
	getAudioWaveform: (file: string, bars = 80) =>
		request<{ bars: number[] }>(
			`/api/audio/waveform?file=${encodeURIComponent(file)}&bars=${bars}`
		),

	getAudioMetadata: (file: string) =>
		request<{
			filename: string;
			duration?: number;
			title?: string | null;
			artist?: string | null;
			album?: string | null;
		}>(`/api/audio/metadata?file=${encodeURIComponent(file)}`),

	seekAudio: (channel: string, seconds: number) =>
		request<{ status: string }>('/api/audio/seek', {
			method: 'POST',
			body: JSON.stringify({ channel, seconds })
		}),

	// Projecteurs, mémoires, modèles… passent tous par le CRUD générique d'entités (R3) :
	// `listEntities` pour lire (le listeur du pack renvoie les champs de `data` à plat),
	// `createEntity` / `updateEntity` pour écrire (`data` en bloc).
	getAudioOutputDevice: () => request<OutputState>('/api/audio/output-device'),

	setAudioOutputDevice: (device: number | null) =>
		request<OutputState>('/api/audio/output-device', {
			method: 'PUT',
			body: JSON.stringify({ device })
		}),

	listAudioChannels: () => request<string[]>('/api/audio/channels'),

	listAudioFiles: (dir = '') =>
		request<{
			base: string;
			current: string;
			parent: string | null;
			entries: { name: string; path: string; is_dir: boolean }[];
		}>(`/api/audio/files?dir=${encodeURIComponent(dir)}`),

	uploadAudioFile: async (file: File, dir = '') => {
		const formData = new FormData();
		formData.append('file', file);
		formData.append('dir', dir);
		const res = await fetch('/api/audio/files/upload', {
			method: 'POST',
			body: formData
		});
		if (!res.ok) {
			const body = await res.json().catch(() => ({}));
			throw new Error(body.detail ?? `Erreur ${res.status}`);
		}
		return res.json() as Promise<{
			name: string;
			path: string;
			is_dir: boolean;
		}>;
	},

	createAudioFolder: async (dir: string, name: string) => {
		const formData = new FormData();
		formData.append('dir', dir);
		formData.append('name', name);
		const res = await fetch('/api/audio/files/folder', { method: 'POST', body: formData });
		if (!res.ok) {
			const body = await res.json().catch(() => ({}));
			throw new Error(body.detail ?? `Erreur ${res.status}`);
		}
		return res.json() as Promise<{ name: string; path: string; is_dir: boolean }>;
	},

	moveAudioEntry: async (path: string, dir: string, name?: string) => {
		const formData = new FormData();
		formData.append('path', path);
		formData.append('dir', dir);
		if (name !== undefined) formData.append('name', name);
		const res = await fetch('/api/audio/files/move', { method: 'POST', body: formData });
		if (!res.ok) {
			const body = await res.json().catch(() => ({}));
			throw new Error(body.detail ?? `Erreur ${res.status}`);
		}
		return res.json() as Promise<{
			name: string;
			path: string;
			is_dir: boolean;
			usage: FileUsage;
		}>;
	},

	getAudioFileUsage: (path: string) =>
		request<FileUsage>(`/api/audio/files/usage?path=${encodeURIComponent(path)}`),

	deleteAudioEntry: async (path: string) => {
		const res = await fetch(`/api/audio/files?path=${encodeURIComponent(path)}`, {
			method: 'DELETE'
		});
		if (!res.ok) {
			const body = await res.json().catch(() => ({}));
			throw new Error(body.detail ?? `Erreur ${res.status}`);
		}
	}
};

// Les routes que ce pack apporte, côté client. Déplacées du noyau en R4b.

import { request } from '$lib/api';

export const audioApi = {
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
	getAudioOutputDevice: () =>
		request<{ device: number | string | null }>('/api/audio/output-device'),

	setAudioOutputDevice: (device: number | string | null) =>
		request<{ device: number | string | null }>('/api/audio/output-device', {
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
		return res.json() as Promise<{ name: string; path: string; is_dir: boolean }>;
	},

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

// Les routes que ce pack apporte, côté client. Déplacées du noyau en R4b. Une séquence est
// une `Entity` de kind « sequence » (R3), mais garde son propre routeur : une timeline a des
// commandes de transport (lire, pause, se déplacer) qu'un CRUD générique ne couvre pas.

import { request } from '$lib/api';

import type { Sequence, SequenceBlock, SequenceStatus, SequenceTrack } from './types';

export const sequencesApi = {
	listSequences: (projectId: number) =>
		request<Sequence[]>(`/api/sequences?project_id=${projectId}`),

	createSequence: (data: {
		name: string;
		project_id: number;
		tracks?: SequenceTrack[];
		blocks?: SequenceBlock[];
	}) =>
		request<Sequence>('/api/sequences', {
			method: 'POST',
			body: JSON.stringify(data)
		}),

	getSequence: (id: number) => request<Sequence>(`/api/sequences/${id}`),

	updateSequence: (
		id: number,
		data: Partial<{
			name: string;
			tracks: SequenceTrack[];
			blocks: SequenceBlock[];
		}>
	) =>
		request<Sequence>(`/api/sequences/${id}`, {
			method: 'PATCH',
			body: JSON.stringify(data)
		}),

	duplicateSequence: (id: number) =>
		request<Sequence>(`/api/sequences/${id}/duplicate`, { method: 'POST' }),

	deleteSequence: (id: number) => request<void>(`/api/sequences/${id}`, { method: 'DELETE' }),

	playSequence: (id: number, data: { loop?: boolean; from_pos?: number } = {}) =>
		request<SequenceStatus>(`/api/sequences/${id}/play`, {
			method: 'POST',
			body: JSON.stringify(data)
		}),

	stopSequence: (id: number) => request<void>(`/api/sequences/${id}/stop`, { method: 'POST' }),

	pauseSequence: (id: number) =>
		request<SequenceStatus>(`/api/sequences/${id}/pause`, { method: 'POST' }),

	resumeSequence: (id: number) =>
		request<SequenceStatus>(`/api/sequences/${id}/resume`, { method: 'POST' }),

	seekSequence: (id: number, position: number) =>
		request<SequenceStatus>(`/api/sequences/${id}/seek`, {
			method: 'POST',
			body: JSON.stringify({ position })
		}),

	getSequenceStatus: (id: number) => request<SequenceStatus>(`/api/sequences/${id}/status`)
};

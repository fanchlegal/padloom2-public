// Les routes que ce pack apporte, côté client. Déplacées du noyau en R4b.

import { request } from '$lib/api';
import type { PatchAlert, SceneEntry } from './types';

export const dmxApi = {
	listSerialPorts: () => request<string[]>('/api/dmx/ports'),

	getDmxState: (deviceId: number) => request<number[]>(`/api/dmx/devices/${deviceId}/state`),

	patchAlerts: (projectId: number) =>
		request<PatchAlert[]>(`/api/dmx/patch-alerts?project_id=${projectId}`),

	/** La lumière en place sur les projecteurs du projet, telle qu'une mémoire la garderait. */
	lightInPlace: (projectId: number) =>
		request<SceneEntry[]>(`/api/dmx/in-place?project_id=${projectId}`)
};

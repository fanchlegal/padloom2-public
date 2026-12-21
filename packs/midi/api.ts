// Les routes que ce pack apporte, côté client. Déplacées du noyau en R4b : un pack est UN
// dossier contenant tout ce qu'il apporte.

import { request } from '$lib/api';

import type { MidiBinding } from './types';

export const midiApi = {
	listMidiPorts: () => request<string[]>('/api/midi/ports'),

	midiLearn: (deviceId: number, timeout = 10) =>
		request<
			Omit<MidiBinding, 'controller' | 'note'> & {
				note: number | null;
				controller: number | null;
			}
		>(`/api/midi/devices/${deviceId}/learn?timeout=${timeout}`, {
			method: 'POST'
		})
};

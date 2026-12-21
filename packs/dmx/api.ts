// Les routes que ce pack apporte, côté client. Déplacées du noyau en R4b.

import { request } from '$lib/api';

export const dmxApi = {
	listSerialPorts: () => request<string[]>('/api/dmx/ports'),

	getDmxState: (deviceId: number) => request<number[]>(`/api/dmx/devices/${deviceId}/state`)
};

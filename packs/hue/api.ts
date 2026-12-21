// Les routes que ce pack apporte, côté client.

import { request } from '$lib/api';

export interface BridgeLight {
	id: string;
	name: string;
}

export const hueApi = {
	pair: (host: string) =>
		request<{ username: string }>(`/api/hue/pair?host=${encodeURIComponent(host)}`, {
			method: 'POST'
		}),

	listBridgeLights: (deviceId: number) =>
		request<BridgeLight[]>(`/api/hue/devices/${deviceId}/lights`)
};

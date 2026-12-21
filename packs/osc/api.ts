// Les routes que ce pack apporte, côté client. Déplacées du noyau en R4b.

import { request } from '$lib/api';

export const oscApi = {
	oscStatus: () => request<{ port: number | null }>('/api/osc/status'),

	oscLearn: (timeout = 10) =>
		request<{ address: string; args: unknown[] }>(`/api/osc/learn?timeout=${timeout}`, {
			method: 'POST'
		})
};

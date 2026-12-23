import { request } from '$lib/api';

interface LockState {
	verrouille: boolean;
}

export const lockApi = {
	read: () => request<LockState>('/api/verrou'),
	write: (verrouille: boolean) =>
		request<LockState>('/api/verrou', { method: 'PUT', body: JSON.stringify({ verrouille }) })
};

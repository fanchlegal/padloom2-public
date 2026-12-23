import { request } from '$lib/api';

export interface Post {
	projet_id: number;
	projet: string;
	nom: string;
}

/** `ip` vide : aucun réseau. `port` vide : rien ne répond à cette adresse depuis le réseau. */
export interface Network {
	ip: string | null;
	port: number | null;
}

export const signalsApi = {
	listPosts: () => request<Post[]>('/api/signaux/postes'),
	network: (port: number) => request<Network>(`/api/signaux/reseau?port=${port}`)
};

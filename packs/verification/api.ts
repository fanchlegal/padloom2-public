import { request } from '$lib/api';

export interface Finding {
	texte: string;
	lieu: string;
	/** Adresse de la page qui corrige. */
	lien: string;
}

export interface Check {
	problemes: Finding[];
	non_verifiables: Finding[];
	verifies: string[];
}

export const checkApi = {
	run: (projectId: number) => request<Check>(`/api/verification/${projectId}`)
};

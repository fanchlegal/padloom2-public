// Les formes que ce pack manipule côté frontend. Déplacées du noyau en R4b : un pack est UN
// dossier contenant tout ce qu'il apporte, ses types compris.
//
// `Fixture`, `FixtureProfile` et `Scene` sont des vues à plat d'une `Entity` du kind
// correspondant, telles que les renvoie `GET /api/entities/<kind>` (le listeur du pack aplatit
// `data` à côté de `id` et `name`, cf. R3).

// Vue à plat d'une entité de kind "fixture", telle que renvoyée par son listeur.
export interface Fixture {
	id: number;
	name: string;
	device_id: number;
	base_channel: number;
	roles: Record<string, number>;
	category: string | null;
	project_id: number;
}

// Des projecteurs qui se marchent dessus (`patch.py`), avec la phrase à afficher telle quelle.
export interface PatchAlert {
	projecteurs: number[];
	texte: string;
	/** Faux : même adresse et mêmes rôles, un groupe souvent voulu. */
	a_corriger: boolean;
}

// Modèle de projecteur réutilisable (bibliothèque globale, DEC-66) : les rôles sont COPIÉS dans la
// fixture à sa création.
export interface FixtureProfile {
	id: number;
	name: string;
	category: string | null;
	channel_count: number;
	roles: Record<string, number>;
}

export interface SceneEntry {
	device_id: number;
	channel: number;
	value: number;
}

export interface Scene {
	id: number;
	name: string;
	entries: SceneEntry[];
	project_id: number;
}

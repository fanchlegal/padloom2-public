// Cache des entités référençables par un champ `ref` (cf. backend/entities.py, tâche R1).
//
// Remplace le passage en cascade des listes de domaine (devices, fixtures, scenes,
// sequences, views, audioChannels) de page en page jusqu'au panneau de config : un
// champ `ref` déclare le `kind` qu'il vise, et c'est tout. Ajouter un type d'entité
// ne coûte donc aucune ligne de frontend — c'est l'objet de l'invariant 2.

import { api } from './api';
import { projectStore } from './project-store.svelte';

export type EntityRow = { id: number | string; name: string; [key: string]: unknown };

const cache = $state<Record<string, EntityRow[]>>({});
const inFlight = new Set<string>();

const cacheKey = (kind: string, projectId: number | null) => `${kind}:${projectId ?? 'all'}`;

/** Charge les entités d'un `kind` si ce n'est pas déjà fait. Idempotent : sûr à
 *  appeler depuis un `$effect` à chaque rendu. Une erreur laisse une liste vide
 *  plutôt que de casser le panneau — un menu déroulant vide se diagnostique tout
 *  seul, une exception dans un inspecteur non. */
export function loadEntities(kind: string, projectId = projectStore.currentProjectId): void {
	const key = cacheKey(kind, projectId);
	if (key in cache || inFlight.has(key)) return;
	inFlight.add(key);
	api
		.listEntities(kind, projectId)
		.then((rows) => (cache[key] = rows))
		.catch(() => (cache[key] = []))
		.finally(() => inFlight.delete(key));
}

export function entitiesOf(kind: string, projectId = projectStore.currentProjectId): EntityRow[] {
	return cache[cacheKey(kind, projectId)] ?? [];
}

/** À appeler après avoir créé/supprimé une entité (une Fixture, une Scene...) pour
 *  que les menus déroulants la voient sans recharger la page. Sans argument, vide tout. */
export function invalidateEntities(kind?: string): void {
	for (const key of Object.keys(cache)) {
		if (!kind || key.startsWith(`${kind}:`)) delete cache[key];
	}
}

/** Ne garde que les entités dont chaque attribut listé dans `filter` a l'une des
 *  valeurs attendues (ex. `{kind: ['dmx_artnet', 'dmx_usb']}`). */
export function filterEntities(rows: EntityRow[], filter?: Record<string, unknown[]>): EntityRow[] {
	if (!filter) return rows;
	return rows.filter((row) =>
		Object.entries(filter).every(([key, allowed]) => allowed.includes(row[key]))
	);
}

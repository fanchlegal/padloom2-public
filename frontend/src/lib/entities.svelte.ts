// Cache des entités référençables par un champ `ref` (cf. backend/entities.py, tâche R1).
//
// Remplace le passage en cascade des listes de domaine (devices, fixtures, scenes,
// sequences, views, audioChannels) de page en page jusqu'au panneau de config : un
// champ `ref` déclare le `kind` qu'il vise, et c'est tout. Ajouter un type d'entité
// ne coûte donc aucune ligne de frontend — c'est l'objet de l'invariant 2.

import { untrack } from 'svelte';
import { api } from './api';
import { projectStore } from './project-store.svelte';

export type EntityRow = { id: number | string; name: string; [key: string]: unknown };

const cache = $state<Record<string, EntityRow[]>>({});
const inFlight = new Set<string>();

// Une liste se relit quand un réglage s'ouvre, et quand on revient sur la page : la mémoire a pu être
// créée entre-temps depuis le Player ou un autre écran (BUG-133). L'ancienne reste affichée en attendant.
const FRESH_MS = 2000; // les champs d'un même panneau partagent une lecture
const readAt = new Map<string, number>();
let comeback = $state(0);
if (typeof window !== 'undefined')
	window.addEventListener('focus', () => {
		readAt.clear();
		comeback++;
	});

const cacheKey = (kind: string, projectId: number | null) => `${kind}:${projectId ?? 'all'}`;

/** Charge les entités d'un `kind`, sauf si elles viennent d'être lues. Idempotent : sûr à
 *  appeler depuis un `$effect` à chaque rendu. Une erreur laisse la liste d'avant, ou vide,
 *  plutôt que de casser le panneau — un menu déroulant vide se diagnostique tout
 *  seul, une exception dans un inspecteur non. */
export function loadEntities(kind: string, projectId = projectStore.currentProjectId): void {
	const key = cacheKey(kind, projectId);
	void comeback; // lu ici pour que l'`$effect` appelant reparte au retour sur la page
	const fresh = Date.now() - (readAt.get(key) ?? 0) < FRESH_MS;
	if ((key in cache && fresh) || inFlight.has(key)) return;
	inFlight.add(key);
	api
		.listEntities(kind, projectId)
		.catch(() => untrack(() => cache[key] ?? []))
		.then((rows) => {
			readAt.set(key, Date.now());
			cache[key] = rows;
		})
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

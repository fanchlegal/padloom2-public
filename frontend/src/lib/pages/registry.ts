import type { Component } from 'svelte';

// Registre des pages apportées par les packs — même principe que le registre de widgets
// (R2) et que le chargeur de blocs côté backend (DEC-15).
//
// SvelteKit ne sait lire ses routes que dans un seul dossier ; on ne peut donc pas y déposer
// une page depuis un pack. D'où une route attrape-tout (`/p/[...path]`) et ce registre : un
// pack pose `packs/<pack>/pages/<nom>/{meta.ts,Page.svelte}` et déclare le chemin qu'il sert.
// Un pack reste UN dossier contenant tout ce qu'il apporte (cf. CAHIER_DES_CHARGES.md §3.2).

export interface PageMeta {
	/** Chemin servi, sans le préfixe `/p/`. Un segment `:nom` est un paramètre — ex.
	 *  `sequences/:id` répond à `/p/sequences/42` avec `{ id: '42' }`. */
	path: string;
	/** Titre de l'onglet. */
	label: string;
	/** Libellé dans la navigation globale. Absent : la page existe mais ne s'y affiche pas —
	 *  soit qu'on y arrive depuis une autre page (l'éditeur d'une séquence), soit qu'elle y
	 *  figure déjà par son type d'entité (le patch de projecteurs, cf. `page` côté backend). */
	nav?: string;
	/** Le menu où ranger `nav` : `build` (Construire) ou `declare` (Déclarer, par défaut). */
	menu?: 'build' | 'declare';
}

export interface PageProps {
	params: Record<string, string>;
}

export interface RegisteredPage {
	meta: PageMeta;
	/** Le pack d'où vient cette page — sert à la retirer du menu quand il est masqué. */
	pack: string;
	component: Component<PageProps>;
}

const metaModules = import.meta.glob<{ meta: PageMeta }>('../../../../packs/*/pages/*/meta.ts', {
	eager: true
});
const componentModules = import.meta.glob<{ default: Component<PageProps> }>(
	'../../../../packs/*/pages/*/Page.svelte',
	{ eager: true }
);

const pages: RegisteredPage[] = [];

for (const [path, module] of Object.entries(metaModules)) {
	const component = componentModules[path.replace(/meta\.ts$/, 'Page.svelte')]?.default;
	if (!component) {
		// Un dossier sans composant est une erreur d'auteur, pas une situation à gérer en
		// silence : mieux vaut le voir en console qu'une page fantôme.
		console.error(`Page « ${path} » : meta.ts sans Page.svelte, ignorée`);
		continue;
	}
	// `.../packs/<pack>/pages/<nom>/meta.ts` : le pack est à -4, pas à -3 (qui vaut « pages »).
	// Pris à -3, tous les packs avaient le même faux nom et aucune page ne se masquait jamais.
	pages.push({ meta: module.meta, pack: path.split('/').at(-4)!, component });
}

// Les chemins les plus longs d'abord : `sequences/:id` doit être essayé avant `sequences`.
pages.sort((a, b) => b.meta.path.split('/').length - a.meta.path.split('/').length);

export const PAGES = pages;

/** La page qui sert ce chemin, avec ses paramètres extraits — ou null. */
export function resolvePage(
	segments: string[]
): { page: RegisteredPage; params: Record<string, string> } | null {
	for (const page of pages) {
		const pattern = page.meta.path.split('/').filter(Boolean);
		if (pattern.length !== segments.length) continue;
		const params: Record<string, string> = {};
		const matches = pattern.every((part, i) => {
			if (part.startsWith(':')) {
				params[part.slice(1)] = segments[i];
				return true;
			}
			return part === segments[i];
		});
		if (matches) return { page, params };
	}
	return null;
}

/** Les pages de pack qui demandent une entrée de navigation, dans l'ordre de leur chemin. */
export function navPages(): {
	href: string;
	label: string;
	pack: string;
	menu: 'build' | 'declare';
}[] {
	return pages
		.filter((p) => p.meta.nav)
		.map((p) => ({
			href: `/p/${p.meta.path}`,
			label: p.meta.nav as string,
			pack: p.pack,
			menu: p.meta.menu ?? 'declare'
		}))
		.sort((a, b) => a.label.localeCompare(b.label));
}

/** Vérification minimale du découpage de chemin : il s'est déjà trompé de niveau une fois, et
 *  il se trompait en silence — toutes les pages prenaient le même faux nom de pack, donc aucune
 *  ne se masquait. Lancée au chargement du module en dev, invisible en production. */
if (import.meta.env?.DEV) {
	const wrong = PAGES.filter((p) => p.pack === 'pages' || p.pack === 'packs');
	if (wrong.length > 0) {
		console.error(
			'Registre de pages : pack mal extrait du chemin pour',
			wrong.map((p) => p.meta.path)
		);
	}
}

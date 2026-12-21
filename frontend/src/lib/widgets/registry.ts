import type { Component } from 'svelte';
import type { Widget } from '$lib/types';
import type { WidgetMeta, WidgetProps } from './contract';

// Registre des widgets, peuplé par `import.meta.glob` — exactement le même principe que
// le chargeur de blocs côté backend (DEC-15). Déposer un dossier
// `packs/<pack>/widgets/<kind>/` avec `meta.ts` et `Widget.svelte` suffit à ajouter un
// widget : aucun import à écrire, aucun fichier du noyau à modifier.
//
// Les widgets vivent dans les packs depuis R4b, pas dans le noyau : un pack est UN dossier
// qui contient tout ce qu'il apporte, back et front. Le glob sort donc de `frontend/`
// (cf. `vite.config.ts`, `server.fs.allow`).

const metaModules = import.meta.glob<{ meta: WidgetMeta }>(
	'../../../../packs/*/widgets/*/meta.ts',
	{
		eager: true
	}
);
const componentModules = import.meta.glob<{ default: Component<WidgetProps> }>(
	'../../../../packs/*/widgets/*/Widget.svelte',
	{ eager: true }
);
// Éditeur d'inspecteur optionnel, pour ce qui ne rentre dans aucun des huit types de
// champs : l'éditeur d'items de la Checklist, par exemple. Le noyau ne le connaît pas,
// il le rend s'il existe — plus de `{#if widget.kind === 'checklist'}` dans l'inspecteur.
const editorModules = import.meta.glob<{ default: Component<EditorProps> }>(
	'../../../../packs/*/widgets/*/Editor.svelte',
	{ eager: true }
);

export interface EditorProps {
	widget: Widget;
	onStyle: (style: Record<string, unknown>) => void;
}

export interface RegisteredWidget {
	meta: WidgetMeta;
	/** Le pack d'où vient ce widget — c'est ce qui range la palette. */
	pack: string;
	component: Component<WidgetProps>;
	editor?: Component<EditorProps>;
}

/** `../../../../packs/dmx/widgets/light/meta.ts` -> `light`. */
function folderOf(path: string): string {
	const parts = path.split('/');
	return parts[parts.length - 2];
}

/** `../../../../packs/dmx/widgets/light/meta.ts` -> `dmx`. Le pack range la palette. */
function packOf(path: string): string {
	const parts = path.split('/');
	return parts[parts.length - 4];
}

/** Le chemin frère d'un `meta.ts` : même dossier, autre fichier. */
function siblingOf(metaPath: string, file: string): string {
	return metaPath.replace(/meta\.ts$/, file);
}

const registry: Record<string, RegisteredWidget> = {};

for (const [path, module] of Object.entries(metaModules)) {
	const folder = folderOf(path);
	const component = componentModules[siblingOf(path, 'Widget.svelte')]?.default;
	if (!component) {
		// Un dossier sans composant est une erreur d'auteur, pas une situation à gérer
		// en silence : mieux vaut le voir en console que d'avoir un widget fantôme.
		console.error(`Widget « ${folder} » : meta.ts sans Widget.svelte, ignoré`);
		continue;
	}
	if (module.meta.kind !== folder) {
		console.error(`Widget « ${folder} » : meta.kind vaut « ${module.meta.kind} », ignoré`);
		continue;
	}
	const editor = editorModules[siblingOf(path, 'Editor.svelte')]?.default;
	registry[module.meta.kind] = { meta: module.meta, pack: packOf(path), component, editor };
}

export const WIDGETS = registry;

/** Toutes les sortes connues, dans l'ordre de la palette. */
export const WIDGET_LIST: RegisteredWidget[] = Object.values(registry);

export function widgetOf(kind: string): RegisteredWidget | undefined {
	return registry[kind];
}

/** Champs d'inspecteur d'une sorte — liste vide si la sorte est inconnue (widget
 *  posé par une version plus récente, ou pack retiré). */
export function fieldsOf(kind: string) {
	return registry[kind]?.meta.fields ?? [];
}

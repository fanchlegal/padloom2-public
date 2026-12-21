import type { Component } from 'svelte';

// Le mécanisme unique du frontend pour les packs : un pack dépose un fichier dans un dossier
// convenu, et le noyau le rend là où ce genre de chose se rend. C'est le même principe que le
// glob des blocs côté backend (DEC-15), décliné pour chaque endroit où le noyau ne peut pas
// savoir quoi afficher.
//
// | Dossier du pack | Rendu par | Clé |
// |---|---|---|
// | `widgets/<kind>/` | le canvas et l'inspecteur | sorte de widget |
// | `pages/<nom>/` | la route attrape-tout `/p/…` | chemin déclaré |
// | `fields/<type>.svelte` | le moteur de champs | type de champ |
// | `devices/<kind>.svelte` | le formulaire de périphérique | `kind` de Device |
// | `devices/icons/<kind>.svelte` | la pastille d'un périphérique | `kind` de Device |
// | `bindings/<kind>.svelte` | le panneau du déclencheur | `kind` de Binding |
// | `trigger/<nom>.svelte` | le panneau du déclencheur | réglage porté par le nœud lui-même |
// | `meta.ts` (racine) | les titres de section des palettes | le pack lui-même |
//
// Retirer le dossier du pack retire ce qu'il apportait ; le noyau affiche alors un repli
// honnête (« non supporté », un champ texte…) plutôt que de planter.
//
// Un pack peut aussi être simplement **masqué** dans l'interface d'un projet, sans être retiré :
// cf. `lib/pack-visibility.svelte.ts` et DEC-87. Masquer ne décharge rien.

/** Comment un pack se nomme dans l'interface, et où il se range dans une liste de sections.
 *  Sans `meta.ts`, le noyau affiche le nom du dossier — il n'écrit aucun libellé de domaine. */
export interface PackMeta {
	label: string;
	/** Croissant ; les packs sans `meta.ts` passent en dernier, triés par nom de dossier. */
	order?: number;
}

const packMetaModules = import.meta.glob<{ meta: PackMeta }>('../../../../packs/*/meta.ts', {
	eager: true
});

const packMetas: Record<string, PackMeta> = Object.fromEntries(
	Object.entries(packMetaModules).map(([path, module]) => [path.split('/').at(-2)!, module.meta])
);

/** Le libellé d'un pack, ou son nom de dossier s'il n'en déclare pas. */
export function packLabel(pack: string): string {
	return packMetas[pack]?.label ?? pack;
}

/** Les packs installés, dans l'ordre qu'ils demandent. */
export function packOrder(): string[] {
	const known = Object.keys(packMetas);
	return known.sort((a, b) => {
		const oa = packMetas[a]?.order ?? Number.MAX_SAFE_INTEGER;
		const ob = packMetas[b]?.order ?? Number.MAX_SAFE_INTEGER;
		return oa - ob || a.localeCompare(b);
	});
}

/** Indexe un glob `packs/<pack>/<dossier>/<clé>.svelte` par nom de fichier. */
export function byFileName<T>(modules: Record<string, { default: T }>): Record<string, T> {
	const out: Record<string, T> = {};
	for (const [path, module] of Object.entries(modules)) {
		const key = path
			.split('/')
			.pop()!
			.replace(/\.svelte$/, '');
		out[key] = module.default;
	}
	return out;
}

/** Props d'un formulaire de configuration d'un Device, apporté par le pack qui gère ce `kind`. */
export interface DeviceConfigProps {
	config: Record<string, unknown>;
	onChange: (config: Record<string, unknown>) => void;
}

/** Props d'un éditeur de déclencheur, apporté par le pack qui gère ce `kind` de Binding. */
export interface BindingEditorProps {
	widgetId: number;
	config: Record<string, unknown> | null;
	onSave: (config: Record<string, unknown>) => void | Promise<void>;
	onClear: () => void | Promise<void>;
}

const deviceModules = import.meta.glob<{ default: Component<DeviceConfigProps> }>(
	'../../../../packs/*/devices/*.svelte',
	{ eager: true }
);
const deviceIconModules = import.meta.glob<{ default: Component }>(
	'../../../../packs/*/devices/icons/*.svelte',
	{ eager: true }
);
const bindingModules = import.meta.glob<{ default: Component<BindingEditorProps> }>(
	'../../../../packs/*/bindings/*.svelte',
	{ eager: true }
);

// Réglages de déclenchement portés par le nœud `trigger` lui-même plutôt que par un Binding
// (l'adresse OSC écoutée, par exemple). ponytail: deux emplacements pour « ce qui déclenche un
// widget » là où un seul suffirait — à unifier le jour où l'écoute OSC deviendra un Binding.
const triggerModules = import.meta.glob<{ default: Component<TriggerExtraProps> }>(
	'../../../../packs/*/trigger/*.svelte',
	{ eager: true }
);

const deviceForms = byFileName(deviceModules);
const deviceIcons = byFileName(deviceIconModules);
const bindingEditors = byFileName(bindingModules);

/** Props d'un réglage de déclenchement porté par le nœud, apporté par un pack. */
export interface TriggerExtraProps {
	data: Record<string, unknown>;
	onChange: (data: Record<string, unknown>) => void;
}

export function triggerExtras(): Component<TriggerExtraProps>[] {
	return Object.values(byFileName(triggerModules));
}

export function deviceForm(kind: string): Component<DeviceConfigProps> | undefined {
	return deviceForms[kind];
}

/** Pastille d'un `kind` de Device ; le noyau en affiche une générique si le pack n'en donne pas. */
export function deviceIcon(kind: string): Component | undefined {
	return deviceIcons[kind];
}

export function bindingEditor(kind: string): Component<BindingEditorProps> | undefined {
	return bindingEditors[kind];
}

export function bindingKinds(): string[] {
	return Object.keys(bindingEditors).sort();
}

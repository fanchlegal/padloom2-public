import type { JsonColumn } from '$lib/types';

// 'trigger' et 'call_entry' sont les seuls kinds qui restent réellement natifs :
// ce ne sont pas des blocs avec un run(), ce sont des points d'entrée du flow
// (blocks/engine.py::run_flow les traite à part, avant même de consulter
// BLOCK_HANDLERS/blocks/library). Tous les autres blocs sont des blocs
// bibliothèque (backend/blocks/library/, cf. .dev/DECISIONS.md DEC-15 à DEC-21)
// — leur catalogue vient de /api/block-library (library-kinds.ts).
export type BlockKind = 'trigger' | 'call_entry';

export interface OutputDef {
	id: string;
	label: string;
}

// Vocabulaire figé à huit types (cf. CAHIER_DES_CHARGES.md §2, invariant 4). En ajouter
// un se discute explicitement — c'est le verrou qui garantit qu'un bloc ou un widget
// n'oblige jamais à modifier le frontend.
//
// `audio_file_select` est la seule exception, documentée : c'est un navigateur de fichiers
// avec envoi, pas une liste, donc il ne rentre pas dans `ref` (cf. `.dev/TASKS.md` R1).
export type FieldType =
	'text' | 'number' | 'bool' | 'select' | 'color' | 'json' | 'python' | 'ref' | 'audio_file_select';

export interface ConfigField {
	key: string;
	label: string;
	type: FieldType;
	options?: string[];
	// Texte affiché par option (la valeur stockée reste celle de `options`).
	optionLabels?: Record<string, string>;
	placeholder?: string;
	// Valeur par défaut, utilisée par l'inspecteur de widget (un bloc, lui, a `defaultData`).
	default?: unknown;
	// 'text' : saisie sur plusieurs lignes (remplace l'ancien type 'textarea').
	multiline?: boolean;
	// 'number' : bornes du champ.
	min?: number;
	max?: number;
	// 'ref' : le `kind` d'entité visé (cf. backend/entities.py) — 'device', 'fixture'...
	entity?: string;
	// 'ref' : stocke une liste d'ids plutôt qu'un seul.
	multi?: boolean;
	// 'ref' : autorise une valeur absente de la liste (ex. un groupe audio pas encore utilisé).
	creatable?: boolean;
	// 'ref' : ne garde que les entités dont ces attributs ont l'une des valeurs données
	// (ex. { kind: ['dmx_artnet', 'dmx_usb'] } pour ne pas proposer un port MIDI à un bloc DMX).
	filter?: Record<string, unknown[]>;
	// Texte d'aide affiché sous le champ (ex. pour clarifier un concept non évident).
	hint?: string;
	// 'json' : liste de dictionnaires saisie en grille (une colonne par clé).
	columns?: JsonColumn[];
	// N'affiche ce champ que si un autre champ du même bloc vaut cette valeur
	// (ex. la valeur fixe d'un submaster, masquée quand il suit le fader). Un `showIf` qui
	// masque la moitié du formulaire est le signe d'un bloc à scinder (invariant 3) — c'est
	// ce qui a fait naître dmx_channels/dmx_roles et effect_fixtures/effect_channels.
	showIf?: { field: string; equals: string | number | boolean };
}

export interface NodeKindDef {
	// string (pas BlockKind) : les blocs bibliothèque (cf. library-kinds.ts,
	// .dev/DECISIONS.md DEC-15) ont un kind dynamique, pas dans l'union figée.
	kind: string;
	label: string;
	category: 'Déclencheur' | 'Logique' | 'Sortie' | 'Perso';
	/** Le pack d'où vient ce bloc — c'est ce qui range la palette (ERGO-01). Les deux points
	 *  d'entrée natifs n'appartiennent à aucun pack : `null`. */
	pack: string | null;
	color: string;
	inputs: 0 | 1;
	outputs: OutputDef[];
	defaultData: Record<string, unknown>;
	fields: ConfigField[];
	preview: (data: Record<string, unknown>) => string;
}

// Catalogue déclaratif : un seul composant de rendu (FlowNode.svelte) pilote tous
// les types de blocs à partir de cette table — jamais un composant par type ni un
// panneau à branches conditionnelles (cf. dette de padloom v1, CAHIER_DES_CHARGES.md §6.2).
export const NODE_KINDS: Record<BlockKind, NodeKindDef> = {
	trigger: {
		kind: 'trigger',
		label: 'Déclencheur',
		category: 'Déclencheur',
		pack: null,
		color: 'var(--accent)',
		inputs: 0,
		outputs: [{ id: 'default', label: '' }],
		defaultData: {},
		fields: [],
		preview: () => 'Widget déclenché'
	},
	// Point d'entrée nommé, séparé de 'trigger' : un flow peut en avoir plusieurs
	// (chacun avec un nom distinct), pour exposer des "méthodes" qu'un AUTRE pad
	// peut appeler via pl.call(widget_id, "nom") — cf. entry_name de
	// blocks/engine.py::run_flow. Volontairement PAS fusionné avec 'trigger' :
	// 'trigger' reste protégé par la logique anti-doublon de BUG-030 (un seul
	// point d'entrée "normal", jamais supprimable en dessous de 1) — mélanger
	// les deux aurait réouvert le risque d'un second déclencheur muet posé par
	// erreur depuis la palette.
	call_entry: {
		kind: 'call_entry',
		label: "Point d'entrée nommé",
		category: 'Déclencheur',
		pack: null,
		color: 'var(--accent)',
		inputs: 0,
		outputs: [{ id: 'default', label: '' }],
		defaultData: { name: '' },
		fields: [
			{
				key: 'name',
				label: 'Nom',
				type: 'text',
				placeholder: 'allumer',
				hint: 'Un autre pad peut déclencher ce point d\'entrée (et lui seul, pas le reste du flow) via pl.call(widget_id, "nom") depuis un bloc Script.'
			}
		],
		preview: (data) => (data.name ? `Appelable : ${data.name}` : "Point d'entrée nommé (sans nom)")
	}
};

export const NODE_KIND_LIST = Object.values(NODE_KINDS);

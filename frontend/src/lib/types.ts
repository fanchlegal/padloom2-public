// Résultat de l'import d'un projet (DEC-69) : `warnings` = ce qui reste à régler sur cette machine.
// Périphérique importé dont le port n'existe pas sur cette machine, avec de quoi le remplacer.
export interface PortIssue {
	device_id: number;
	device_name: string;
	kind: string;
	config_key: string;
	config: Record<string, unknown>;
	missing: string;
	candidates: string[];
	suggestion: string | null;
}

// Bloc perso apporté par un projet importé : `missing` = à installer sur confirmation (code fourni).
export interface BlockOffer {
	kind: string;
	status: 'missing' | 'identical' | 'different';
	source: string | null;
}

export interface ProjectImportResult {
	project_id: number;
	name: string;
	counts: Record<string, number>;
	warnings: string[];
	ports: PortIssue[];
	blocks: BlockOffer[];
}

export interface Project {
	id: number;
	name: string;
}

export type CanvasMode = 'grid' | 'free';

export interface GridCanvasConfig {
	cols: number;
	rows: number;
	cell_size: number;
	gap: number;
}

/** Vue en mode libre : une surface en pixels, les widgets posés où on veut. */
export interface FreeCanvasConfig {
	width: number;
	height: number;
}

/** Position d'un widget en mode libre, en pixels depuis le coin haut-gauche de la surface. */
export interface FreeLayout {
	x: number;
	y: number;
	w: number;
	h: number;
}

export interface GridLayout {
	col: number;
	row: number;
	colspan?: number;
	rowspan?: number;
}

// Convention MVP : pas de champ "nom" dédié sur Widget (cf. CAHIER_DES_CHARGES.md §4) —
// le libellé affiché vit dans style.label, au même titre que la couleur.
export interface WidgetStyle {
	label?: string;
	color?: string;
	[key: string]: unknown;
}

export interface Widget {
	id: number;
	view_id: number;
	// Numéro court propre à la vue (1, 2, 3...) — à utiliser pour référencer ce widget
	// depuis un script (`pl.call_local`) plutôt que l'id global.
	local_no: number;
	// Chaîne libre : les sortes connues viennent du registre `lib/widgets/` (R2),
	// plus d'une union figée qu'il fallait compléter à chaque nouveau widget.
	kind: string;
	layout: GridLayout | Record<string, unknown>;
	style: WidgetStyle;
	bindings: Binding[];
}

export interface ViewSummary {
	id: number;
	name: string;
	description: string | null;
	canvas_mode: CanvasMode;
	widget_count: number;
	// null uniquement pour un modèle (is_template=true) — bibliothèque globale, cf.
	// CAHIER_DES_CHARGES.md §4.
	project_id: number | null;
	is_template: boolean;
}

export interface View extends ViewSummary {
	canvas_config: GridCanvasConfig | FreeCanvasConfig | Record<string, unknown>;
	// Exécuté une fois côté serveur quand la vue passe de 0 à 1 Player affiché
	// (premier "hello" WS) — même bac à sable que le bloc "script" (pl.*).
	init_script: string | null;
	widgets: Widget[];
}

export interface ViewVersion {
	id: number;
	view_id: number;
	name: string;
	created_at: string;
	widget_count: number;
}

export interface GraphData {
	nodes: {
		id: string;
		type: string;
		position: { x: number; y: number };
		data: Record<string, unknown>;
	}[];
	edges: { id: string; source: string; target: string; sourceHandle?: string | null }[];
}

export interface BlockFlow {
	id: number;
	widget_id: number;
	graph_data: GraphData;
}

export interface ExecutionStep {
	node_id: string;
	type: string;
	handle: string | null;
	error: string | null;
}

export interface ExecutionLog {
	steps: ExecutionStep[];
	context: Record<string, unknown>;
}

// Chaîne libre : les `kind` disponibles sont ceux que les packs installés déclarent
// (`GET /api/devices/kinds`), pas une union figée dans le noyau (R3/R4).
export type DeviceKind = string;

export interface Device {
	id: number;
	name: string;
	kind: DeviceKind;
	config: Record<string, unknown>;
	project_id: number;
}

// Ce que rend l'exécution d'une macro (POST /api/macros/{id}/run) : `ok: false` est un
// résultat à afficher, pas une erreur réseau — le script est écrit dans l'interface.
export interface MacroRun {
	ok: boolean;
	// Ce que la macro a imprimé (`print`) : son compte rendu.
	output: string;
	error: string | null;
}

// Un enregistrement nommé dont un pack définit la forme (R3) — projecteur, mémoire,
// séquence… Le noyau ne voit que ces quatre champs.
export interface Entity {
	id: number;
	kind: string;
	name: string;
	project_id: number | null;
	data: Record<string, unknown>;
}

// Ce que renvoie `GET /api/entities/{kind}` : le listeur du pack aplatit `data` à côté de
// `id`/`name`, pour qu'un menu déroulant n'ait rien à savoir de la forme derrière.
export type EntityRow = { id: number | string; name: string; [key: string]: unknown };

// Description d'un type d'entité, telle que déclarée par son pack. `fields` est dans le
// vocabulaire figé des champs de bloc : c'est ce qui donne une page d'édition gratuite.
export interface EntityKind {
	kind: string;
	label: string;
	fields: import('./blocks/node-kinds').ConfigField[];
	editable: boolean;
	// Page dédiée déclarée par le pack, sinon la page générique `/entities/<kind>`, sinon
	// null quand le kind se liste sans s'éditer (les groupes audio).
	page: string | null;
	// false pour une bibliothèque globale, partagée par tous les projets.
	scoped: boolean;
	// Le pack qui déclare ce type, ou null pour ceux du noyau (device, view, widget) — sert à
	// masquer un pack dans l'interface d'un projet.
	pack: string | null;
}

// Un déclencheur externe attaché à un widget (R3) : plusieurs par widget, de kinds
// différents — le même pad déclenchable depuis un Launchpad et depuis une adresse OSC.
export interface Binding {
	id: number;
	widget_id: number;
	kind: string;
	config: Record<string, unknown>;
}

// Bloc bibliothèque : un fichier .py sous backend/blocks/library/, pas un
// modèle en base — cf. .dev/DECISIONS.md DEC-15.
export interface JsonColumn {
	key: string;
	label: string;
	type?: 'text' | 'number' | 'select';
	options?: string[];
}

export interface BlockLibraryFieldMeta {
	key: string;
	label: string;
	type: string;
	options?: string[];
	option_labels?: Record<string, string>;
	placeholder?: string;
	default?: unknown;
	multiline?: boolean;
	// `ref` : le kind d'entité visé et ses options — cf. backend/entities.py et
	// ConfigField dans blocks/node-kinds.ts.
	entity?: string;
	multi?: boolean;
	creatable?: boolean;
	filter?: Record<string, unknown[]>;
	hint?: string;
	columns?: JsonColumn[];
	show_if?: { field: string; equals: string | number | boolean };
}

export interface BlockLibraryMeta {
	kind: string;
	label: string;
	category: string;
	// Pack d'origine — utile pour ranger la palette (cf. `.dev/TASKS.md` ERGO-01).
	pack?: string;
	// Bloc d'un pack dans padloom2 installé : on le personnalise (copie), on ne le modifie pas.
	readonly?: boolean;
	fields: BlockLibraryFieldMeta[];
	outputs: string[];
	source_file: string;
}

export interface BlockLibraryCatalog {
	blocks: BlockLibraryMeta[];
	errors: Record<string, string>;
}

export interface BlockLibraryRead {
	meta: BlockLibraryMeta | null;
	source: string;
	error: string | null;
}

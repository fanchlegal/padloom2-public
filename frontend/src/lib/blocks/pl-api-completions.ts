import type { Completion, CompletionContext, CompletionResult } from '@codemirror/autocomplete';

// Miroir de backend/blocks/pl.py — à tenir synchronisé si la façade évolue. Le noyau
// ne décrit que ce que pl.py apporte lui-même (`pl.http`) : chaque pack décrit ses
// propres namespaces dans `packs/<pack>/completions.ts`, comme le backend les greffe
// via `extensions.pl_apis()` (R4b).
const CORE_API: Record<string, Completion[]> = {
	http: [{ label: 'call', type: 'method', detail: '(method, url, json=None)' }],
	state: [
		{ label: 'get', type: 'method', detail: '(clé, défaut=None, scope="global"|"view"|"widget")' },
		{ label: 'set', type: 'method', detail: '(clé, valeur, scope="global"|"view"|"widget")' },
		{ label: 'toggle', type: 'method', detail: '(clé, scope=…) -> bool' },
		{ label: 'clear', type: 'method', detail: '(scope=…) -> nombre de clés vidées' },
		{ label: 'toggle_widget_state', type: 'method', detail: '(widget_id, key="on") -> bool' },
		{ label: 'get_widget_state', type: 'method', detail: '(widget_id, key="on") -> bool' },
		{ label: 'next_step', type: 'method', detail: '(nom, count, loop) -> int' },
		{ label: 'reset_steps', type: 'method', detail: '(nom)' }
	]
};

// Ce que `pl` expose directement (pas dans un namespace) — cf. docs/pl.md.
const PL_ROOT: Completion[] = [
	{ label: 'view', type: 'method', detail: '(id|nom|None) -> vue (None = la vue courante)' },
	{ label: 'views', type: 'method', detail: '(project_id=None, templates=False) -> list' },
	{ label: 'widget', type: 'method', detail: '(id|local_no|libellé, view=None) -> widget' },
	{ label: 'widgets_bound_to', type: 'method', detail: '(kind de déclencheur) -> list' },
	{ label: 'flow', type: 'method', detail: '(widget) -> {nodes, edges}' },
	{
		label: 'create_view',
		type: 'method',
		detail: "(nom, canvas_mode='grid', replace=False, **canvas_config) -> vue"
	},
	{
		label: 'create_widget',
		type: 'method',
		detail: '(vue, kind, style=None, **layout) -> widget'
	},
	{
		label: 'set_flow',
		type: 'method',
		detail: '(widget, [(kind, config[, sortie]), …]) -> widget'
	},
	{ label: 'set_flow_graph', type: 'method', detail: '(widget, {nodes, edges}) -> widget' },
	{ label: 'bind', type: 'method', detail: '(widget, kind, **config) -> {id, kind, config}' },
	{ label: 'delete_view', type: 'method', detail: '(id|nom) — widgets et flows compris' },
	{ label: 'delete_widget', type: 'method', detail: '(id|local_no|libellé, view=None)' },
	{
		label: 'create_entity',
		type: 'method',
		detail: '(kind, nom, project_id=None, **data) -> dict à plat'
	},
	{
		label: 'update_entity',
		type: 'method',
		detail: '(kind, id|nom, name=None, **data) — data REMPLACÉ, pas fusionné'
	},
	{ label: 'delete_entity', type: 'method', detail: '(kind, id|nom)' },
	{ label: 'entity', type: 'method', detail: '(kind, id|nom) -> dict à plat' },
	{ label: 'entities', type: 'method', detail: '(kind, project_id=None) -> list' },
	{ label: 'device', type: 'method', detail: '(id|nom) -> dict à plat' },
	{ label: 'devices', type: 'method', detail: '(kind=None) -> list' },
	{ label: 'blocks', type: 'method', detail: '() -> catalogue des blocs' },
	{ label: 'block', type: 'method', detail: '(kind) -> {meta, source}' },
	{ label: 'emit', type: 'method', detail: 'await (widget_id=None, command, **payload)' },
	{ label: 'emit_raw', type: 'method', detail: 'await (message: dict) — diffusion brute' },
	{ label: 'wait', type: 'method', detail: 'await (secondes) — coupé par panic' },
	{ label: 'fire', type: 'method', detail: 'await (handle) -> tâche' },
	{ label: 'call', type: 'method', detail: 'await (widget_id, method, **ctx)' },
	{ label: 'call_local', type: 'method', detail: 'await (local_no, method, **ctx)' },
	{ label: 'widget_id', type: 'method', detail: '(local_no) -> id global' },
	{ label: 'panic', type: 'method', detail: 'await () — coupe tout' },
	{ label: 'session', type: 'property', detail: 'session SQLModel (échappatoire)' }
];

const packModules = import.meta.glob<{ completions: Record<string, Completion[]> }>(
	'../../../../packs/*/completions.ts',
	{ eager: true }
);

const PL_API: Record<string, Completion[]> = Object.assign(
	{},
	CORE_API,
	...Object.values(packModules).map((m) => m.completions)
);

const PL_NAMESPACES: Completion[] = [
	...Object.keys(PL_API).map((ns) => ({ label: ns, type: 'namespace' })),
	...PL_ROOT
];

// Complète `pl.` (namespaces) et `pl.<namespace>.` (méthodes) — combinée avec
// les complétions Python natives via autocompletion({ override: [...] }) dans
// CodeEditor.svelte, pour ne pas perdre les mots-clés/variables locales.
export function plCompletionSource(context: CompletionContext): CompletionResult | null {
	const match = context.matchBefore(/[\w.]*/);
	if (!match) return null;
	const text = match.text;

	const memberMatch = /^pl\.(\w+)\.(\w*)$/.exec(text);
	if (memberMatch) {
		const options = PL_API[memberMatch[1]];
		if (!options) return null;
		return { from: match.to - memberMatch[2].length, options, validFor: /^\w*$/ };
	}

	const nsMatch = /^pl\.(\w*)$/.exec(text);
	if (nsMatch) {
		return { from: match.to - nsMatch[1].length, options: PL_NAMESPACES, validFor: /^\w*$/ };
	}

	return null;
}

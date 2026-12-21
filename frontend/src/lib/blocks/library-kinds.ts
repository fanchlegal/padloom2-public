import { api } from '$lib/api';
import type { BlockLibraryMeta } from '$lib/types';
import type { ConfigField, NodeKindDef, OutputDef } from './node-kinds';

// Un bloc bibliothèque migré depuis un bloc natif (cf. .dev/DECISIONS.md
// DEC-15, ex. http_call) garde sa catégorie d'origine ("Sortie"...) — seule une
// catégorie inconnue retombe sur "Perso". Couleur fixe par catégorie (pas de
// couleur par bloc dans les métadonnées, contrairement au catalogue natif).
const CATEGORY_COLORS: Record<NodeKindDef['category'], string> = {
	Déclencheur: 'var(--accent)',
	Logique: 'var(--text-secondary)',
	Sortie: 'var(--blue)',
	Perso: 'var(--accent)'
};

function normalizeCategory(category: string): NodeKindDef['category'] {
	return category === 'Déclencheur' || category === 'Logique' || category === 'Sortie'
		? category
		: 'Perso';
}

// Convertit les métadonnées d'un bloc bibliothèque (fichier .py, cf.
// .dev/DECISIONS.md DEC-15) au même format que les blocs codés en dur, pour
// que FlowNode/ConfigPanel/BlockPalette n'aient qu'un seul catalogue à lire.
export function libraryMetaToNodeKind(meta: BlockLibraryMeta): NodeKindDef {
	const category = normalizeCategory(meta.category);
	const outputs: OutputDef[] = meta.outputs.map((id) => ({
		id,
		label: id === 'default' ? '' : id
	}));
	const fields: ConfigField[] = meta.fields.map((f) => ({
		key: f.key,
		label: f.label,
		type: (f.type as ConfigField['type']) ?? 'text',
		options: f.options,
		optionLabels: f.option_labels,
		placeholder: f.placeholder,
		default: f.default,
		multiline: f.multiline,
		entity: f.entity,
		multi: f.multi,
		creatable: f.creatable,
		filter: f.filter,
		hint: f.hint,
		columns: f.columns,
		showIf: f.show_if
	}));

	return {
		kind: meta.kind,
		label: meta.label,
		category,
		pack: meta.pack ?? 'base',
		color: CATEGORY_COLORS[category],
		inputs: 1,
		outputs: outputs.length > 0 ? outputs : [{ id: 'default', label: '' }],
		defaultData: Object.fromEntries(meta.fields.map((f) => [f.key, f.default ?? null])),
		fields,
		preview: () => meta.label
	};
}

export async function loadLibraryKinds(): Promise<Record<string, NodeKindDef>> {
	const { blocks } = await api.listBlockLibrary();
	return Object.fromEntries(blocks.map((meta) => [meta.kind, libraryMetaToNodeKind(meta)]));
}

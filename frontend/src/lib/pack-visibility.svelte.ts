import { api } from './api';
import { packOrder } from './packs/components';

// Quels packs l'interface montre, pour le projet actif.
//
// **Masquer n'éteint rien.** Le pack reste chargé, ses blocs tournent, ses widgets s'affichent
// dans les vues existantes. Seules la navigation et les deux palettes filtrent. C'est ce qui
// rend le réglage sans danger : aucun flow ne peut casser parce qu'on a décoché une case, et un
// projet reste ouvrable sur une installation réglée autrement.
//
// Éteindre pour de vrai demanderait de donner une portée « projet » à tous les registres du
// noyau — routeurs FastAPI compris, qui se montent au démarrage. Cf. DEC-87.

/** Le pack sans domaine : il porte la logique de base, on ne le masque jamais. */
export const ALWAYS_VISIBLE = 'base';

const KIND = 'pack_visibility';

let hidden = $state<string[]>([]);
let loadedFor = $state<number | null>(null);
let rowId: number | null = null;

async function load(projectId: number | null): Promise<void> {
	if (projectId === null) {
		hidden = [];
		loadedFor = null;
		rowId = null;
		return;
	}
	try {
		const rows = await api.listEntities<{ id: number; name: string; hidden?: string[] }>(
			KIND,
			projectId
		);
		rowId = rows[0]?.id ?? null;
		hidden = rows[0]?.hidden ?? [];
	} catch {
		// Un réglage illisible ne doit jamais priver de l'interface : on montre tout.
		rowId = null;
		hidden = [];
	}
	loadedFor = projectId;
}

async function setHidden(projectId: number, packs: string[]): Promise<void> {
	const next = packs.filter((p) => p !== ALWAYS_VISIBLE);
	if (rowId === null) {
		const created = await api.createEntity(KIND, {
			name: 'packs',
			project_id: projectId,
			data: { hidden: next }
		});
		rowId = created.id;
	} else {
		await api.updateEntity(KIND, rowId, { data: { hidden: next } });
	}
	hidden = next;
	loadedFor = projectId;
}

export const packVisibility = {
	get hidden() {
		return hidden;
	},
	/** Le projet pour lequel `hidden` a été chargé — `null` tant que rien ne l'est. */
	get loadedFor() {
		return loadedFor;
	},
	/** Les packs installés que ce projet montre, dans l'ordre qu'ils demandent. */
	get visible() {
		return packOrder().filter((p) => !hidden.includes(p));
	},
	/** `true` si ce pack doit apparaître dans les menus et les palettes. */
	shows(pack: string | null | undefined): boolean {
		if (!pack) return true; // ce qui n'appartient à aucun pack est du noyau : toujours là
		return !hidden.includes(pack);
	},
	load,
	setHidden
};

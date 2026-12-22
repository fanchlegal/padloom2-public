/** Un passage du spectacle. `pad` = numéro du pad dans la vue (`local_no`), pas son id : il reste
 *  juste quand la vue est dupliquée, restaurée ou importée. `null` = ligne sans pad (« Entracte »). */
export interface Passage {
	id: string;
	pad: number | null;
	/** Vide : le libellé du pad. */
	text: string;
	/** Quand lancer la suite — affichée en grand tant que ce passage est en cours. */
	note: string;
}

export interface Progress {
	current: string | null;
	done: string[];
}

export const START: Progress = { current: null, done: [] };

/** Le titre d'un passage : ce qui est écrit, sinon le libellé de son pad, sinon son numéro. */
export function titleOf(
	p: Passage,
	pads: { local_no: number; style: { label?: string } }[]
): string {
	if (p.text) return p.text;
	const pad = pads.find((w) => w.local_no === p.pad);
	return pad?.style.label || (p.pad === null ? 'Sans titre' : `Pad ${p.pad}`);
}

const withDone = (done: string[], id: string | null) =>
	id === null || done.includes(id) ? done : [...done, id];

/** Un pad vient d'être touché : son passage devient celui en cours, le précédent est coché.
 *  Ce qui était déjà joué le reste, même en revenant en arrière. */
export function press(passages: Passage[], state: Progress, pad: number): Progress {
	const at = passages.findIndex((p) => p.id === state.current);
	// Retoucher le pad en cours, c'est le mettre en pause ou le reprendre : rien n'avance.
	if (at >= 0 && passages[at].pad === pad) return state;
	// Le même pad peut servir deux fois (une reprise) : la prochaine occurrence d'abord.
	const next =
		passages.find((p, i) => i > at && p.pad === pad) ?? passages.find((p) => p.pad === pad);
	if (!next) return state;
	return { current: next.id, done: withDone(state.done, state.current) };
}

/** Coche ou décoche à la main. Cocher le passage en cours le termine. */
export function toggle(state: Progress, id: string): Progress {
	if (state.current === id) return { current: null, done: withDone(state.done, id) };
	return {
		...state,
		done: state.done.includes(id) ? state.done.filter((d) => d !== id) : [...state.done, id]
	};
}

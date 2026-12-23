// Annuler / rétablir de l'éditeur de blocs (DEC-184). Un état = le flow tel qu'il part au serveur, en
// JSON : ni sélection ni mesures d'écran, donc un geste qui ne change rien d'enregistré n'est pas une étape.

export interface History {
	past: Step[];
	present: string;
	future: Step[];
	/** Le geste en cours : même clé à moins de MERGE_MS, même étape (frappe, glissière d'une couleur). */
	key: string;
	at: number;
}
/** Un état, et le nom du geste qui le sépare du présent. */
type Step = { state: string; label: string };

const MERGE_MS = 1000;
const MAX_STEPS = 100;

export const start = (present: string): History => ({
	past: [],
	present,
	future: [],
	key: '',
	at: 0
});

/** À appeler APRÈS le geste. Rend le même objet si rien d'enregistré n'a changé. */
export function commit(
	h: History,
	present: string,
	label: string,
	key = '',
	now = Date.now()
): History {
	if (present === h.present) return h;
	const next = { past: h.past, present, future: [], key, at: now };
	if (!key || key !== h.key || now - h.at >= MERGE_MS)
		next.past = [...h.past, { state: h.present, label }].slice(-MAX_STEPS);
	else if (h.past.at(-1)?.state === present)
		// Revenu au point de départ (lettre tapée puis effacée) : plus rien à annuler.
		return { ...next, past: h.past.slice(0, -1), key: '' };
	return next;
}

/** Rend le même objet s'il n'y a rien à annuler. */
export function undo(h: History): History {
	const step = h.past.at(-1);
	if (!step) return h;
	const future = [...h.future, { state: h.present, label: step.label }];
	return { ...start(step.state), past: h.past.slice(0, -1), future };
}

/** Rend le même objet s'il n'y a rien à rétablir. */
export function redo(h: History): History {
	const step = h.future.at(-1);
	if (!step) return h;
	const past = [...h.past, { state: h.present, label: step.label }];
	return { ...start(step.state), past, future: h.future.slice(0, -1) };
}

/** Avance ou recule jusqu'à cet état, sans rien perdre. Introuvable : ne bouge pas. */
export function goTo(h: History, state: string): History {
	for (const move of [undo, redo]) {
		let at = h;
		while (at.present !== state && move(at) !== at) at = move(at);
		if (at.present === state) return at;
	}
	return h;
}

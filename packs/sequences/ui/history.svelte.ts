/**
 * Historique annuler/rétablir par instantanés : un instantané avant chaque modification. Les
 * modifications de même `key` en moins de 700 ms (glisser un bloc, taper un nombre) n'en font
 * qu'une seule étape.
 */
export class EditHistory<T> {
	undoStack = $state<T[]>([]);
	redoStack = $state<T[]>([]);
	#last = { key: '', at: 0 };
	#snapshot: () => T;
	#restore: (state: T) => void;

	constructor(snapshot: () => T, restore: (state: T) => void) {
		this.#snapshot = snapshot;
		this.#restore = restore;
	}

	get canUndo() {
		return this.undoStack.length > 0;
	}

	get canRedo() {
		return this.redoStack.length > 0;
	}

	/** À appeler AVANT de modifier : garde l'état courant pour « Annuler ». */
	record(key = '') {
		const now = performance.now();
		if (key && key === this.#last.key && now - this.#last.at < 700) {
			this.#last.at = now;
			return;
		}
		this.#last = { key, at: now };
		this.undoStack = [...this.undoStack.slice(-99), this.#snapshot()];
		this.redoStack = [];
	}

	undo() {
		const previous = this.undoStack.at(-1);
		if (previous === undefined) return;
		this.redoStack = [...this.redoStack, this.#snapshot()];
		this.undoStack = this.undoStack.slice(0, -1);
		this.#apply(previous);
	}

	redo() {
		const next = this.redoStack.at(-1);
		if (next === undefined) return;
		this.undoStack = [...this.undoStack, this.#snapshot()];
		this.redoStack = this.redoStack.slice(0, -1);
		this.#apply(next);
	}

	#apply(state: T) {
		this.#last = { key: '', at: 0 };
		this.#restore(state);
	}
}

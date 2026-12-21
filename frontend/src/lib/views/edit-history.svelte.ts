// Pile annuler / rétablir de l'éditeur de vue (DEC-72). Une commande sait défaire et refaire un
// changement déjà enregistré côté serveur ; la pile ne vit que le temps de la page.

export interface EditCommand {
	label: string;
	undo: () => Promise<void>;
	redo: () => Promise<void>;
	// Deux commandes de même clé poussées à moins de MERGE_MS d'intervalle n'en font qu'une
	// (frappe dans un champ, glissière d'une couleur) : un seul Ctrl+Z pour tout le geste.
	mergeKey?: string;
}

const MERGE_MS = 1000;
const MAX_ENTRIES = 100;

export class EditHistory {
	undoStack = $state<EditCommand[]>([]);
	redoStack = $state<EditCommand[]>([]);
	busy = $state(false);
	private lastPushAt = 0;

	get nextUndo(): string | null {
		return this.undoStack.at(-1)?.label ?? null;
	}
	get nextRedo(): string | null {
		return this.redoStack.at(-1)?.label ?? null;
	}

	push(command: EditCommand, now = Date.now()) {
		const last = this.undoStack.at(-1);
		if (
			last &&
			command.mergeKey &&
			last.mergeKey === command.mergeKey &&
			now - this.lastPushAt < MERGE_MS
		) {
			this.undoStack = [...this.undoStack.slice(0, -1), { ...last, redo: command.redo }];
		} else {
			this.undoStack = [...this.undoStack, command].slice(-MAX_ENTRIES);
		}
		this.redoStack = [];
		this.lastPushAt = now;
	}

	clear() {
		this.undoStack = [];
		this.redoStack = [];
	}

	async undo() {
		await this.run(this.undoStack, (command) => {
			this.undoStack = this.undoStack.slice(0, -1);
			this.redoStack = [...this.redoStack, command];
			return command.undo();
		});
	}

	async redo() {
		await this.run(this.redoStack, (command) => {
			this.redoStack = this.redoStack.slice(0, -1);
			this.undoStack = [...this.undoStack, command];
			return command.redo();
		});
	}

	// Une seule opération à la fois : deux Ctrl+Z rapprochés ne doivent pas se croiser en plein appel réseau.
	private async run(stack: EditCommand[], step: (command: EditCommand) => Promise<void>) {
		const command = stack.at(-1);
		if (!command || this.busy) return;
		this.busy = true;
		try {
			await step(command);
		} finally {
			this.busy = false;
			this.lastPushAt = 0;
		}
	}
}

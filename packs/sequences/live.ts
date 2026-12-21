import { sequencesApi } from './api';
import { api } from '$lib/api';
import type { LiveSource } from '$lib/live/registry';
import type { Sequence, SequenceRun } from './types';

// La part d'état live de ce pack : où en est chaque séquence en cours. Déplacé du Player
// en R4b — c'est ce pack qui sait ce que `sequence_tick` veut dire.

export interface SequencesLive {
	list: Sequence[];
	runs: Record<number, SequenceRun>;
	/** Dernière séquence à avoir bougé — ce qu'affiche un moniteur sans cible explicite. */
	lastId: number | null;
}

/** Durée d'affichage d'un bloc qui vient de se déclencher, avant de rendre la main. */
const FIRED_FLASH_MS = 400;

export const source: LiveSource<SequencesLive> = {
	key: 'sequences',

	initial: () => ({ list: [], runs: {}, lastId: null }),

	async load(projectId) {
		if (projectId === null) return { list: [], runs: {}, lastId: null };
		return {
			list: await sequencesApi.listSequences(projectId),
			runs: {},
			lastId: null
		};
	},

	handle(message, current, later) {
		const id = message.sequence_id as number;
		if (message.type === 'sequence_tick') {
			return {
				...current,
				lastId: id,
				runs: {
					...current.runs,
					[id]: {
						position: message.position as number,
						total: message.total_duration as number,
						paused: Boolean(message.paused),
						fired: current.runs[id]?.fired ?? null
					}
				}
			};
		}
		if (message.type === 'sequence_block_fired' && current.runs[id]) {
			// Le voyant s'éteint tout seul : le backend n'envoie pas de message de fin, c'est
			// purement visuel. D'où la mise à jour différée.
			const blockId = message.block_id as string;
			later(FIRED_FLASH_MS, (state) =>
				state.runs[id]?.fired === blockId
					? {
							...state,
							runs: { ...state.runs, [id]: { ...state.runs[id], fired: null } }
						}
					: state
			);
			return {
				...current,
				runs: {
					...current.runs,
					[id]: { ...current.runs[id], fired: blockId }
				}
			};
		}
		if (message.type === 'sequence_finished') {
			const { [id]: _done, ...rest } = current.runs;
			return { ...current, runs: rest };
		}
		return null;
	}
};

import { dmxApi } from './api';
import { api } from '$lib/api';
import type { LiveSource } from '$lib/live/registry';
import type { Fixture } from './types';

// La part d'état live de ce pack : les projecteurs patchés du projet et l'état courant des
// univers DMX. Déplacé du Player en R4b — c'est ce pack qui sait ce que `dmx_state` veut dire.

export interface DmxLive {
	fixtures: Fixture[];
	/** device_id -> 512 canaux. */
	state: Record<number, number[]>;
}

export const source: LiveSource<DmxLive> = {
	key: 'dmx',

	initial: () => ({ fixtures: [], state: {} }),

	async load(projectId) {
		if (projectId === null) return { fixtures: [], state: {} };
		const fixtures = await api.listEntities<Fixture>('fixture', projectId);
		// L'état d'ouverture est lu device par device : sans ça, un widget qui reflète un
		// projecteur resterait éteint jusqu'au prochain envoi DMX (cf. BUG-019).
		const deviceIds = new Set(fixtures.map((f) => f.device_id));
		const states = await Promise.all(
			[...deviceIds].map(async (id) => [id, await dmxApi.getDmxState(id)] as const)
		);
		return { fixtures, state: Object.fromEntries(states) };
	},

	handle(message, current) {
		if (message.type !== 'dmx_state') return null;
		const deviceId = message.device_id as number;
		const updated = [...(current.state[deviceId] ?? [])];
		for (const [channel, value] of Object.entries(message.channels as Record<string, number>)) {
			updated[Number(channel) - 1] = value;
		}
		return { ...current, state: { ...current.state, [deviceId]: updated } };
	}
};

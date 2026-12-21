// Le direct : la connexion à `/ws/simu`, les trames reçues et le signal. Toujours reliée tant
// que la page est ouverte, elle se reconnecte seule et sans rien dire si le serveur redémarre.
// Le calcul des niveaux est dans `live.ts`.

import type { Device } from '$lib/types';
import type { Cue, Project } from '../engine/types';
import { liveCue, type Frames } from './live.ts';
import { lights, type PatchFixture } from './patch';

const RETRY_MS = 1000;

export class Feed {
	/** Des trames arrivent (le serveur dit « perdu » après ~1,5 s de silence). */
	signal = $state(false);
	/** Le dernier état reçu : gardé quand le signal se perd ou que le serveur s'arrête. */
	frames = $state.raw<Frames>({});

	private ws: WebSocket | null = null;
	private retry: ReturnType<typeof setTimeout> | undefined;

	/** `command` reçoit les commandes OSC `/simu/…`. */
	constructor(private command?: (address: string, args: unknown[]) => void) {}

	/** Se relie ; rend l'arrêt. */
	start(): () => void {
		this.connect();
		return () => {
			clearTimeout(this.retry);
			const ws = this.ws;
			this.ws = null;
			ws?.close();
		};
	}

	private connect(): void {
		const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
		const ws = (this.ws = new WebSocket(`${protocol}//${location.host}/ws/simu`));
		ws.onmessage = (e) => {
			const m = JSON.parse(e.data) as {
				signal: boolean;
				univers?: Frames;
				osc?: [string, unknown[]][];
			};
			this.signal = m.signal;
			// Un serveur relancé n'a rien reçu : on garde l'image d'avant plutôt que le noir.
			if (m.univers && Object.keys(m.univers).length) this.frames = m.univers;
			for (const [address, args] of m.osc ?? []) this.command?.(address, args);
		};
		// Serveur arrêté ou pas encore là : on réessaie, sans rien afficher.
		ws.onclose = () => {
			if (this.ws !== ws) return;
			this.signal = false;
			this.retry = setTimeout(() => this.ws === ws && this.connect(), RETRY_MS);
		};
	}
}

/** La mémoire `c` avec les niveaux reçus, pour les projecteurs au patch (univers Art-Net de
 * chaque périphérique lu dans `devices`). */
export function playing(
	P: Project,
	c: Cue,
	fixtures: PatchFixture[],
	devices: Device[],
	frames: Frames
): Cue {
	return liveCue(c, lights(P), patchOf(fixtures), universes(devices), frames);
}


const patchOf = (fixtures: PatchFixture[]) => new Map(fixtures.map((p) => [p.id, p]));
const universes = (devices: Device[]) =>
	new Map(
		devices.filter((d) => d.kind == 'dmx_artnet').map((d) => [d.id, Number(d.config.universe ?? 0)])
	);

/** `/simu/tableau 2` (numéro, à partir de 1) ou `/simu/tableau Nuit` (nom) : l'index de la
 * mémoire visée, ou -1. */
export function cueIndex(cues: Cue[], a: unknown): number {
	const i =
		typeof a === 'number'
			? Math.round(a) - 1
			: cues.findIndex((c) => !c.br && c.n.toLowerCase() === String(a).toLowerCase());
	return i >= 0 && i < cues.length ? i : -1;
}

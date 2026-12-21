import { untrack } from 'svelte';
import { api } from '$lib/api';
import { projectStore } from '$lib/project-store.svelte';
import { widgetOf } from '$lib/widgets/registry';
import type { SequenceBlock, SequenceTrack } from '../types';
import { FaderTake, IDLE_MS } from './faderTake';
import type { SequenceTransport } from './transport.svelte';
import { TRACK_COLORS, newId } from './timeline';

/** Le type de bloc posé par ● : nommé par une chaîne, aucun import du pack `base` (DEC-148). */
export const RECORD_KIND = 'trigger_widget';

/** Ce que l'enregistreur lit et modifie dans l'éditeur : la séquence ouverte et son historique. */
export type RecorderEditor = {
	tracks: () => SequenceTrack[];
	blocks: () => SequenceBlock[];
	setTracks: (tracks: SequenceTrack[]) => void;
	setBlocks: (blocks: SequenceBlock[]) => void;
	/** Instantané d'annulation, à prendre avant de modifier. */
	record: () => void;
	/** La séquence a changé : à enregistrer. */
	changed: () => void;
	onError: (message: string) => void;
};

type Fader = { take: FaderTake; timer: ReturnType<typeof setTimeout> | undefined };
type Take = {
	widgets: Map<number, string>;
	/** Les widgets qui se déclarent continus (fader, potentiomètre) : les seuls enregistrés en valeurs. */
	continuous: Set<number>;
	trackId: string | null;
	faders: Map<number, Fader>;
};

/**
 * ● Enregistrer : chaque appui de pad pendant la lecture devient un bloc « Déclencher un widget »
 * à l'instant de la tête de lecture. `widgets` = les pads du projet (id → nom), relus à chaque
 * prise ; la piste n'est créée qu'au premier appui (une prise vide n'en laisse pas). Le moteur joue
 * la version chargée au lancement : les blocs posés pendant la prise ne se déclenchent pas en double.
 *
 * Un widget continu (son `meta.interaction`, cf. le registre des widgets) qui envoie une valeur
 * (`widget_value` : fader à l'écran, au MIDI, en OSC) devient un fader de la prise : ses valeurs
 * sont réduites à quelques points (`faderTake.ts`), chacun un bloc « Déclencher un widget » avec sa
 * valeur `v`. Un pad reste un appui, même déclenché par un message OSC qui porte une valeur.
 *
 * À construire pendant l'initialisation du composant (il pose un `$effect`).
 */
export class SequenceRecorder {
	#take = $state<Take | null>(null);
	#transport: SequenceTransport;
	#editor: RecorderEditor;

	constructor(transport: SequenceTransport, editor: RecorderEditor) {
		this.#transport = transport;
		this.#editor = editor;
		$effect(() => {
			if (transport.running) return;
			// ■, fin de séquence, Panic : la prise est gardée, le dernier geste de chaque fader posé.
			untrack(() => {
				const take = this.#take;
				if (!take) return;
				for (const [widgetId, fader] of take.faders) {
					clearTimeout(fader.timer);
					for (const p of fader.take.stop()) this.#addFaderPoint(widgetId, p.t, p.v);
				}
				this.#take = null;
			});
		});
	}

	get recording(): boolean {
		return this.#take !== null;
	}

	start = async () => {
		const transport = this.#transport;
		if (transport.running) return;
		try {
			const projectId = projectStore.currentProjectId;
			const rows = await api.listEntities('widget', projectId);
			const views =
				projectId === null
					? []
					: await Promise.all((await api.listViews(projectId)).map((v) => api.getView(v.id)));
			const continuous = new Set(
				views
					.flatMap((v) => v.widgets)
					.filter((w) => widgetOf(w.kind)?.meta.interaction === 'continuous')
					.map((w) => w.id)
			);
			await transport.play();
			if (transport.running)
				this.#take = {
					widgets: new Map(rows.map((r) => [Number(r.id), r.name])),
					continuous,
					trackId: null,
					faders: new Map()
				};
		} catch (e) {
			this.#editor.onError((e as Error).message);
		}
	};

	/** Un appui de pad (`widget_triggered`). */
	captureTrigger = (widgetId: number) => {
		const take = this.#take;
		if (!take || this.#transport.paused || take.faders.has(widgetId)) return;
		const widgetName = take.widgets.get(widgetId);
		if (widgetName === undefined) return; // pad d'un autre projet
		this.#addBlock(widgetName, this.#transport.position, { widget_id: widgetId });
	};

	/** Une valeur de fader (`widget_value`, hors rejeu d'un bloc : filtré par le transport). */
	captureValue = (widgetId: number, v: unknown) => {
		const take = this.#take;
		if (!take || this.#transport.paused || typeof v !== 'number') return;
		if (!take.widgets.has(widgetId) || !take.continuous.has(widgetId)) return;
		let fader = take.faders.get(widgetId);
		if (!fader) {
			// Son `widget_triggered` est arrivé juste avant et a posé un appui : la valeur le remplace.
			const trackId = take.trackId;
			this.#editor.setBlocks(
				this.#editor
					.blocks()
					.filter(
						(b) =>
							!(
								b.track_id === trackId &&
								b.config.widget_id === widgetId &&
								b.config.v === undefined
							)
					)
			);
			fader = { take: new FaderTake(), timer: undefined };
			take.faders.set(widgetId, fader);
		}
		const current = fader;
		for (const p of current.take.push(this.#transport.position, v))
			this.#addFaderPoint(widgetId, p.t, p.v);
		clearTimeout(current.timer);
		current.timer = setTimeout(() => {
			for (const p of current.take.stop()) this.#addFaderPoint(widgetId, p.t, p.v);
		}, IDLE_MS);
	};

	#addFaderPoint(widgetId: number, t: number, v: number) {
		const name = `${this.#take?.widgets.get(widgetId)} — ${Math.round(v * 100)} %`;
		this.#addBlock(name, t, { widget_id: widgetId, v: Math.round(v * 1000) / 1000 });
	}

	#addBlock(name: string, start: number, config: Record<string, unknown>) {
		const take = this.#take;
		if (!take) return;
		const editor = this.#editor;
		// Une seule étape d'annulation pour toute la prise : l'instantané est pris au premier geste.
		if (take.trackId === null) {
			editor.record();
			const tracks = editor.tracks();
			const trackId = newId(
				'piste',
				tracks.map((t) => t.id)
			);
			const n = tracks.filter((t) => t.name.startsWith('Enregistrement')).length + 1;
			editor.setTracks([
				...tracks,
				{
					id: trackId,
					name: `Enregistrement ${n}`,
					muted: false,
					color: TRACK_COLORS[tracks.length % TRACK_COLORS.length]
				}
			]);
			take.trackId = trackId;
		}
		const blocks = editor.blocks();
		editor.setBlocks([
			...blocks,
			{
				id: newId(
					'bloc',
					blocks.map((b) => b.id)
				),
				track_id: take.trackId,
				name,
				timing_mode: 'absolute',
				start: Math.round(start * 100) / 100,
				duration: 0,
				relative_to: null,
				relative_offset: 0,
				type: RECORD_KIND,
				config
			}
		]);
		editor.changed();
	}
}

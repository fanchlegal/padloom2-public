import { sequencesApi } from '../api';
import { api } from '$lib/api';
import type { SequenceStatus } from '../types';

/**
 * Lecture d'une séquence côté éditeur : état du transport (mis à jour par les messages `/ws`
 * `sequence_tick`/`sequence_block_fired`/`sequence_finished` du backend) et commandes lire/pause/
 * reprendre/arrêter/sauter.
 *
 * `cursor` = où « Lire » démarre quand la séquence est arrêtée ; `position` = tête de lecture
 * réelle tant qu'elle tourne.
 */
export class SequenceTransport {
	cursor = $state(0);
	position = $state(0);
	running = $state(false);
	paused = $state(false);
	loop = $state(false);
	firedIds = $state<Set<string>>(new Set());

	#ws: WebSocket | null = null;
	#closed = false;
	#getId: () => number;
	// `beforePlay` : enregistrer les modifications en attente (le moteur relit la base à chaque lancement).
	#beforePlay: () => Promise<void>;
	#onError: (message: string) => void;
	#onWidgetTriggered: (widgetId: number) => void;
	#onWidgetValue: (widgetId: number, v: unknown) => void;

	constructor(
		getId: () => number,
		hooks: {
			beforePlay: () => Promise<void>;
			onError: (message: string) => void;
			// Un appui de pad, d'où qu'il vienne (clic, MIDI, OSC, horloge) : ce qu'enregistre ●.
			onWidgetTriggered: (widgetId: number) => void;
			// Un fader bougé, d'où qu'il vienne (écran, MIDI, OSC) : ce qu'enregistre aussi ●.
			onWidgetValue: (widgetId: number, v: unknown) => void;
		}
	) {
		this.#getId = getId;
		this.#beforePlay = hooks.beforePlay;
		this.#onError = hooks.onError;
		this.#onWidgetTriggered = hooks.onWidgetTriggered;
		this.#onWidgetValue = hooks.onWidgetValue;
	}

	get playhead() {
		return this.running ? this.position : this.cursor;
	}

	applyStatus(status: SequenceStatus) {
		this.running = status.running;
		this.paused = status.paused;
		this.position = status.position;
		this.loop = status.loop;
	}

	connect = () => {
		const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
		this.#ws = new WebSocket(`${protocol}//${location.host}/ws`);
		this.#ws.onmessage = (event) => {
			const message = JSON.parse(event.data);
			if (message.type === 'widget_triggered') return this.#onWidgetTriggered(message.widget_id);
			if (message.type === 'widget_value') {
				// Un bloc qui rejoue un fader le fait bouger à l'écran, mais ce n'est pas un geste :
				// une prise en cours ne doit pas réenregistrer ce que la séquence rejoue.
				if (!message.from_block) this.#onWidgetValue(message.widget_id, message.v);
				return;
			}
			if (message.sequence_id !== this.#getId()) return;
			if (message.type === 'sequence_tick') {
				this.running = true;
				this.paused = Boolean(message.paused);
				this.position = message.position;
			} else if (message.type === 'sequence_block_fired') {
				this.firedIds = new Set([...this.firedIds, message.block_id]);
				setTimeout(() => {
					const next = new Set(this.firedIds);
					next.delete(message.block_id);
					this.firedIds = next;
				}, 400);
			} else if (message.type === 'sequence_finished') {
				this.running = false;
				this.paused = false;
				this.position = 0;
			}
		};
		this.#ws.onclose = () => {
			if (!this.#closed) setTimeout(this.connect, 1500);
		};
	};

	dispose() {
		this.#closed = true;
		this.#ws?.close();
	}

	async #run(action: () => Promise<void>) {
		try {
			await action();
		} catch (e) {
			this.#onError((e as Error).message);
		}
	}

	play = (from: number = this.cursor) =>
		this.#run(async () => {
			await this.#beforePlay();
			const status = await sequencesApi.playSequence(this.#getId(), {
				loop: this.loop,
				from_pos: from
			});
			this.running = status.running;
			this.position = status.position;
		});

	pause = () =>
		this.#run(async () => {
			const status = await sequencesApi.pauseSequence(this.#getId());
			this.paused = status.paused;
			this.position = status.position;
		});

	resume = () =>
		this.#run(async () => {
			await this.#beforePlay();
			const status = await sequencesApi.resumeSequence(this.#getId());
			this.paused = status.paused;
		});

	stop = () =>
		this.#run(async () => {
			await sequencesApi.stopSequence(this.#getId());
			this.running = false;
			this.paused = false;
			this.position = 0;
			this.cursor = 0;
		});

	seek = async (seconds: number) => {
		if (!this.running) {
			this.cursor = seconds;
			return;
		}
		await this.#run(async () => {
			await sequencesApi.seekSequence(this.#getId(), seconds);
			this.position = seconds;
		});
	};

	toggleLoop = async () => {
		this.loop = !this.loop;
		// La boucle se décide au lancement : en lecture on relance d'ici ; en pause elle vaudra au prochain « Lire ».
		if (this.running && !this.paused) await this.play(this.position);
	};
}

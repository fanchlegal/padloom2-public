import type { LiveSource } from '$lib/live/registry';

// La part d'état live de ce pack : où en est chaque lecture. Déplacé du Player en R4b.

export interface AudioProgress {
	channel: string;
	file: string;
	elapsed: number;
	duration: number;
	/** Le passage joué, en secondes dans le fichier : tout le fichier, sauf pour un extrait. */
	start: number;
	end: number;
	/** Vitesse de lecture : 1 = normale. */
	speed: number;
	level: number;
	/** Niveau 0-1 de chacune des dix bandes de fréquences ; vide quand la lecture est finie. */
	bands: number[];
	paused: boolean;
	finished?: boolean;
}

export interface AudioLive {
	/** widget_id -> progression de la lecture qu'il a déclenchée. */
	progress: Record<number, AudioProgress>;
	/** Widgets ayant lancé une lecture, du plus ancien au plus récent — permet à un lecteur
	 *  sans source explicite d'afficher « la dernière lecture en cours » (DEC-39). */
	stack: number[];
}

export const source: LiveSource<AudioLive> = {
	key: 'audio',

	initial: () => ({ progress: {}, stack: [] }),

	handle(message, current) {
		if (message.type !== 'audio_progress') return null;
		const widgetId = message.widget_id as number;
		const progress = {
			...current.progress,
			[widgetId]: {
				channel: message.channel as string,
				file: message.file as string,
				elapsed: message.elapsed as number,
				duration: message.duration as number,
				start: (message.start as number) ?? 0,
				end: (message.end as number) ?? (message.duration as number),
				speed: (message.speed as number) ?? 1,
				level: message.level as number,
				bands: (message.bands as number[]) ?? [],
				paused: Boolean(message.paused),
				finished: message.finished as boolean | undefined
			}
		};
		const stack = message.finished
			? current.stack.filter((id) => id !== widgetId)
			: current.stack.includes(widgetId)
				? current.stack
				: [...current.stack, widgetId];
		return { progress, stack };
	}
};

// ── Regroupement des bandes en colonnes d'affichage ─────────────────────────
//
// Le serveur mesure toujours `BAND_COUNT` tiers d'octave (cf. `packs/audio/spectrum.py`) ; un
// widget choisit sur combien de colonnes les montrer. Doublé de `spectrum.group` côté Python,
// qui fait la même chose pour les pads — un widget ne peut pas appeler du Python, et six lignes
// en double coûtent moins cher qu'un aller-retour au serveur par image.

export const BAND_COUNT = 30;

/** Première bande mesurée que couvre cette colonne. */
export function firstBand(column: number, columns: number): number {
	return Math.floor((column * BAND_COUNT) / columns);
}

/** Le niveau d'une colonne est le PLUS FORT de ses bandes, pas leur moyenne : une pointe étroite
 *  doit rester visible quand on regroupe, sinon regrouper revient à tout aplatir. */
export function groupBands(bands: number[], columns: number): number[] {
	const total = Math.max(1, Math.min(BAND_COUNT, Math.round(columns)));
	return Array.from({ length: total }, (_, column) => {
		const start = firstBand(column, total);
		const end = column === total - 1 ? BAND_COUNT : firstBand(column + 1, total);
		let peak = 0;
		for (let k = start; k < end; k++) peak = Math.max(peak, bands[k] ?? 0);
		return peak;
	});
}

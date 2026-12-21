// Les formes que ce pack manipule côté frontend. Déplacées du noyau en R4b.

export interface SequenceTrack {
	id: string;
	name: string;
	muted: boolean;
	color: string | null;
}

// `type`/`config` : un bloc de la bibliothèque, exécuté tel quel à l'instant `start`
// (cf. .dev/DECISIONS.md DEC-58). `start` d'un bloc `relative` est recalculé par le
// backend à l'enregistrement — `lib/sequences/timeline.ts::resolveTiming` en fait
// autant côté client pour l'affichage en direct.
export interface SequenceBlock {
	id: string;
	track_id: string;
	name: string;
	timing_mode: 'absolute' | 'relative';
	start: number;
	duration: number;
	relative_to: string | null;
	relative_offset: number;
	type: string;
	config: Record<string, unknown>;
}

export interface Sequence {
	id: number;
	name: string;
	project_id: number;
	tracks: SequenceTrack[];
	blocks: SequenceBlock[];
}

// État d'une séquence en cours de lecture, tel que diffusé sur `/ws` (Player, widget moniteur).
export interface SequenceRun {
	position: number;
	total: number;
	paused: boolean;
	fired: string | null;
}

export interface SequenceStatus {
	running: boolean;
	paused: boolean;
	position: number;
	total_duration: number;
	loop: boolean;
}

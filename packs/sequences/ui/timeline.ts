import type { NodeKindDef } from '$lib/blocks/node-kinds';
import type { SequenceBlock, SequenceTrack } from '../types';

// Blocs dont le `fade` vaut par défaut la durée du bloc dans la timeline (miroir de
// packs/sequences/engine.py::_FADE_FROM_DURATION) : un `fade` absent de la config = durée du bloc,
// `fade: 0` explicite = instantané. Le champ générique « Fondu » de ConfigPanel ne sait pas
// exprimer « absent » (un nombre vide devient 0) — l'inspecteur le remplace par son propre contrôle.
export const FADE_FROM_DURATION = new Set([
	'dmx_channels',
	'dmx_roles',
	'recall_scene',
	'audio_set_volume'
]);

/** Le plus long des deux temps d'un rappel à montée et descente séparées : la durée de son bloc. */
export function longestFade(config: Record<string, unknown>): number {
	return Math.max(0, Number(config.fade_up) || 0, Number(config.fade_down) || 0);
}

export const TRACK_COLORS = ['#7c6ff7', '#4ea8f7', '#4ade80', '#f0a500', '#f472b6', '#e05a5a'];

const SNAP_STEP = 0.05;

export function snap(seconds: number): number {
	// Au centième : 0.05 * n donne des restes flottants (3.1500000000000004) sinon.
	return Math.round(Math.round(seconds / SNAP_STEP) * SNAP_STEP * 100) / 100;
}

/** m:ss.cc — la précision au centième compte pour placer une cue. */
export function formatTime(seconds: number): string {
	const total = Math.max(0, seconds);
	const minutes = Math.floor(total / 60);
	const rest = total - minutes * 60;
	return `${minutes}:${rest.toFixed(2).padStart(5, '0')}`;
}

/** Pas des graduations de la règle : le plus petit qui garde ≥ 70 px entre deux repères. */
export function tickStep(pxPerSec: number): number {
	return [0.5, 1, 2, 5, 10, 15, 30, 60, 120].find((step) => step * pxPerSec >= 70) ?? 120;
}

/**
 * Copie des blocs avec `start` recalculé pour les blocs `relative` (fin du bloc `relative_to` +
 * offset, jamais avant 0) — même règle que backend/services/sequences.py::resolve_timing, pour que
 * l'écran suive un déplacement avant même l'enregistrement. Un cycle/une référence inconnue
 * (que l'UI empêche de créer, cf. `wouldCycle`) laisse simplement le `start` tel quel.
 */
export function resolveTiming(blocks: SequenceBlock[]): SequenceBlock[] {
	const byId = new Map(blocks.map((b) => [b.id, b]));
	const resolved = new Map<string, number>();

	function startOf(id: string, path: string[]): number {
		const known = resolved.get(id);
		if (known !== undefined) return known;
		const block = byId.get(id);
		if (!block || path.includes(id)) return block?.start ?? 0;
		let start = block.start;
		if (block.timing_mode === 'relative' && block.relative_to) {
			const parent = byId.get(block.relative_to);
			if (parent) {
				start = Math.max(
					0,
					startOf(parent.id, [...path, id]) + parent.duration + block.relative_offset
				);
			}
		}
		resolved.set(id, start);
		return start;
	}

	return blocks.map((b) => ({ ...b, start: startOf(b.id, []) }));
}

export function totalDuration(blocks: SequenceBlock[]): number {
	return blocks.reduce((max, b) => Math.max(max, b.start + b.duration), 0);
}

/** Vrai si faire pointer `blockId` vers `parentId` créerait une dépendance circulaire. */
export function wouldCycle(blocks: SequenceBlock[], blockId: string, parentId: string): boolean {
	const byId = new Map(blocks.map((b) => [b.id, b]));
	let current: string | null = parentId;
	const seen = new Set<string>();
	while (current && !seen.has(current)) {
		if (current === blockId) return true;
		seen.add(current);
		const block = byId.get(current);
		current = block?.timing_mode === 'relative' ? block.relative_to : null;
	}
	return false;
}

export function newId(prefix: string, existing: string[]): string {
	let n = existing.length + 1;
	while (existing.includes(`${prefix}${n}`)) n += 1;
	return `${prefix}${n}`;
}

/** Nom affiché d'un bloc : son nom, sinon le fichier audio, sinon le libellé de son type. */
export function blockLabel(block: SequenceBlock, kinds: Record<string, NodeKindDef>): string {
	if (block.name) return block.name;
	const file = block.config.file;
	if (typeof file === 'string' && file) return file.split('/').pop() ?? file;
	return kinds[block.type]?.label ?? block.type;
}

export function blockColor(
	block: SequenceBlock,
	track: SequenceTrack,
	kinds: Record<string, NodeKindDef>
): string {
	return track.color ?? kinds[block.type]?.color ?? 'var(--accent)';
}

/** Vrai si un ancêtre (« après tel bloc ») de `block` fait partie de `group` : il suit alors cet ancêtre. */
function followsGroup(blocks: SequenceBlock[], block: SequenceBlock, group: Set<string>): boolean {
	const seen = new Set<string>();
	let parent = block.timing_mode === 'relative' ? block.relative_to : null;
	while (parent && !seen.has(parent)) {
		if (group.has(parent)) return true;
		seen.add(parent);
		const next = blocks.find((b) => b.id === parent);
		parent = next?.timing_mode === 'relative' ? next.relative_to : null;
	}
	return false;
}

/**
 * Déplace `group` du même écart que `draggedId` pour qu'il arrive à `start`, sans jamais faire passer
 * un bloc avant 0. Les blocs relatifs dont un ancêtre est dans le groupe suivent cet ancêtre ; les
 * autres changent de `start` (absolu) ou d'`relative_offset`. `null` si rien ne bouge.
 */
export function moveGroup(
	blocks: SequenceBlock[],
	resolved: SequenceBlock[],
	group: Set<string>,
	draggedId: string,
	start: number
): SequenceBlock[] | null {
	const dragged = resolved.find((b) => b.id === draggedId);
	if (!dragged) return null;
	const movers = blocks.filter((b) => group.has(b.id) && !followsGroup(blocks, b, group));
	const earliest = Math.min(
		...resolved.filter((b) => movers.some((m) => m.id === b.id)).map((b) => b.start)
	);
	const delta = Math.max(start - dragged.start, -earliest);
	if (Math.abs(delta) < 0.001) return null;
	const shift = (value: number) => Math.round((value + delta) * 100) / 100;
	return blocks.map((b) => {
		if (!movers.includes(b)) return b;
		return b.timing_mode === 'relative'
			? { ...b, relative_offset: shift(b.relative_offset) }
			: { ...b, start: shift(b.start) };
	});
}

/**
 * Copies des blocs du presse-papiers posées de sorte que le plus tôt tombe à `at` : mêmes pistes
 * (`trackFor` donne la piste de repli si l'originale n'existe plus), timing absolu (un bloc relatif
 * copié garderait sinon un lien vers son parent d'origine), nouveaux identifiants.
 */
export function pastedCopies(
	clipboard: SequenceBlock[],
	at: number,
	existingIds: string[],
	trackFor: (block: SequenceBlock) => string
): SequenceBlock[] {
	const origin = Math.min(...clipboard.map((b) => b.start));
	const ids = [...existingIds];
	return clipboard.map((source) => {
		const id = newId('bloc', ids);
		ids.push(id);
		return {
			...structuredClone(source),
			id,
			track_id: trackFor(source),
			timing_mode: 'absolute' as const,
			start: snap(at + source.start - origin),
			relative_to: null,
			relative_offset: 0
		};
	});
}

/** Blocs touchés par un rectangle (pixels, repère de la couche des blocs). */
export function blocksInRect(
	blocks: SequenceBlock[],
	tracks: SequenceTrack[],
	rect: { left: number; right: number; top: number; bottom: number },
	geometry: {
		pxPerSec: number;
		laneHeight: number;
		minBlockPx: number;
		blockTop: number;
	}
): string[] {
	return blocks
		.filter((b) => {
			const row = tracks.findIndex((t) => t.id === b.track_id);
			const x = b.start * geometry.pxPerSec;
			const width = Math.max(b.duration * geometry.pxPerSec, geometry.minBlockPx);
			return (
				row >= 0 &&
				x <= rect.right &&
				x + width >= rect.left &&
				row * geometry.laneHeight + geometry.blockTop <= rect.bottom &&
				(row + 1) * geometry.laneHeight >= rect.top
			);
		})
		.map((b) => b.id);
}

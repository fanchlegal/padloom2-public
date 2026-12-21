import type { SequenceRun } from '../../types';

/** Ce que montre le pad : sa séquence joue, est en pause, ou rien. */
export function padState(
	runs: Record<number, SequenceRun>,
	sequenceId: number | null | undefined
): { state: 'playing' | 'paused' | 'idle'; progress: number } {
	const run = sequenceId != null ? runs[sequenceId] : undefined;
	if (!run) return { state: 'idle', progress: 0 };
	const progress = run.total > 0 ? Math.min(1, run.position / run.total) : 0;
	return { state: run.paused ? 'paused' : 'playing', progress };
}

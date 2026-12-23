<script lang="ts">
	import { audioApi } from '../../api';
	import type { AudioLive } from '../../live';
	import { EMPTY_LIVE, type WidgetProps } from '$lib/widgets/contract';

	// Repris de padloom v1 (AudioPlayerWidget.svelte) : afficheur passif de "ce
	// qui joue en ce moment" — pas de fichier ni de déclenchement propres à ce
	// widget. `progress` (résolu par WidgetRenderer via `style.source_widget_id`
	// ou, à défaut, la dernière lecture active toutes sources confondues) porte
	// le nom du fichier réellement en train de jouer ; waveform/titre/artiste
	// sont chargés dynamiquement pour CE fichier, pas pour un `style.file` fixe.
	let { widget, live = EMPTY_LIVE }: WidgetProps = $props();

	// Modèle de padloom v1 (PlayerCanvas.svelte::audioPlayerLanes) : affiche la lecture d'un pad
	// précis si `style.source_widget_id` est réglé, sinon la dernière lecture active toutes sources
	// confondues (le sommet de `live.audio.stack`). Résolu ici et plus dans le composant de rendu
	// générique (R2) : c'est la règle de CE widget.
	const audio = $derived((live.pack.audio ?? { progress: {}, stack: [] }) as AudioLive);

	const progress = $derived.by(() => {
		const explicit = widget.style.source_widget_id as number | undefined;
		if (explicit) return audio.progress[explicit];
		const activeId = [...audio.stack].reverse().find((id) => !audio.progress[id]?.finished);
		return activeId !== undefined ? audio.progress[activeId] : undefined;
	});

	const file = $derived(progress?.file ?? '');
	const filename = $derived(file.split('/').pop() ?? file);
	const playing = $derived(!!progress && !progress.finished);

	let waveform = $state<number[]>([]);
	let meta = $state<{ title?: string | null; artist?: string | null } | null>(null);
	let loadedFile = '';

	$effect(() => {
		const f = file;
		if (!f) {
			loadedFile = '';
			waveform = [];
			meta = null;
			return;
		}
		if (f === loadedFile) return;
		loadedFile = f;
		waveform = [];
		meta = null;
		audioApi
			.getAudioWaveform(f)
			.then((r) => (waveform = r.bars))
			.catch(() => (waveform = []));
		audioApi
			.getAudioMetadata(f)
			.then((m) => (meta = m))
			.catch(() => (meta = null));
	});

	const elapsed = $derived(progress?.elapsed ?? 0);
	const duration = $derived(progress?.duration ?? 0);
	const ratio = $derived(duration > 0 ? elapsed / duration : 0);

	// Un extrait (« Lecture d'un extrait ») : la forme d'onde reste celle du fichier, ce qui ne sera pas
	// joué est estompé, et le temps restant va jusqu'à la fin du passage, pas du fichier. Il se compte en
	// secondes d'attente, donc à la vitesse de lecture.
	const start = $derived(progress?.start ?? 0);
	const end = $derived(progress?.end ?? duration);
	const outside = (i: number) => {
		const at = ((i + 0.5) / waveform.length) * duration;
		return at < start || at > end;
	};

	function fmt(s: number): string {
		if (!isFinite(s) || s < 0) return '0:00';
		const m = Math.floor(s / 60);
		const sec = Math.floor(s % 60);
		return `${m}:${sec.toString().padStart(2, '0')}`;
	}

	// Scrub : clic ou glisser sur la forme d'onde/barre pour repositionner la
	// lecture en cours — important en répétition (pouvoir revenir/avancer sans
	// relancer le pad depuis le début). Cible toujours `progress.channel` (le
	// groupe de lecture réel), pas ce widget lui-même (toujours passif, cf. DEC-39).
	let scrubbing = $state(false);

	function seekFromPointer(e: PointerEvent) {
		if (!progress || duration <= 0) return;
		const rect = (e.currentTarget as HTMLElement).getBoundingClientRect();
		const r = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
		audioApi.seekAudio(progress.channel, r * duration).catch(() => {});
	}

	function handleScrubDown(e: PointerEvent) {
		scrubbing = true;
		(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
		seekFromPointer(e);
	}

	function handleScrubMove(e: PointerEvent) {
		if (!scrubbing || e.buttons === 0) return;
		seekFromPointer(e);
	}

	function handleScrubUp() {
		scrubbing = false;
	}
</script>

<div class="audioplayer" class:playing>
	{#if !playing}
		<div class="empty">Aucune lecture en cours</div>
	{:else}
		<div class="filename" title={meta?.title ?? filename}>
			{meta?.title ?? filename}
			{#if meta?.artist}<span class="artist"> — {meta.artist}</span>{/if}
		</div>

		{#if waveform.length > 0}
			<svg
				class="waveform scrubbable"
				viewBox="0 0 {waveform.length} 100"
				preserveAspectRatio="none"
				role="slider"
				aria-valuenow={ratio}
				aria-valuemin={0}
				aria-valuemax={1}
				tabindex="-1"
				onpointerdown={handleScrubDown}
				onpointermove={handleScrubMove}
				onpointerup={handleScrubUp}
			>
				{#each waveform as bar, i (i)}
					<rect
						x={i}
						y={50 - bar * 45}
						width="0.8"
						height={bar * 90}
						class:past={i / waveform.length <= ratio}
						class:outside={outside(i)}
					/>
				{/each}
				<line
					x1={ratio * waveform.length}
					y1="0"
					x2={ratio * waveform.length}
					y2="100"
					class="cursor"
				/>
			</svg>
		{:else}
			<div
				class="progress-bar-wrap scrubbable"
				role="slider"
				aria-valuenow={ratio}
				aria-valuemin={0}
				aria-valuemax={1}
				tabindex="-1"
				onpointerdown={handleScrubDown}
				onpointermove={handleScrubMove}
				onpointerup={handleScrubUp}
			>
				<div class="progress-bar-fill" style:width="{ratio * 100}%"></div>
			</div>
		{/if}

		<div class="timecodes">
			<span>{fmt(elapsed)}</span>
			<span>▶</span>
			<span>-{fmt((end - elapsed) / (progress?.speed ?? 1))}</span>
		</div>
	{/if}
</div>

<style>
	.audioplayer {
		width: 100%;
		height: 100%;
		background: var(--surface-3);
		border: 1px solid var(--border-subtle);
		border-radius: 8px;
		display: flex;
		flex-direction: column;
		padding: 8px 10px;
		box-sizing: border-box;
		overflow: hidden;
		gap: 4px;
	}
	.audioplayer.playing {
		border-color: var(--accent);
	}
	.empty {
		flex: 1;
		display: flex;
		align-items: center;
		justify-content: center;
		font-size: 11px;
		color: var(--text-hint);
		text-align: center;
	}
	.filename {
		font-size: 11px;
		color: var(--text-secondary);
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
		flex-shrink: 0;
	}
	.artist {
		color: var(--text-hint);
	}
	.waveform {
		flex: 1;
		min-height: 0;
		width: 100%;
		display: block;
	}
	.scrubbable {
		cursor: pointer;
		touch-action: none;
	}
	.waveform rect {
		fill: var(--border-visible);
	}
	.waveform rect.past {
		fill: var(--accent);
		opacity: 0.85;
	}
	.waveform rect.outside {
		fill: var(--border-visible);
		opacity: 0.35;
	}
	.waveform .cursor {
		stroke: var(--text-primary);
		stroke-width: 0.5;
		opacity: 0.7;
	}
	.progress-bar-wrap {
		flex: 1;
		min-height: 4px;
		background: var(--border-visible);
		border-radius: 3px;
		overflow: hidden;
	}
	.progress-bar-fill {
		height: 100%;
		background: var(--accent);
		transition: width 0.25s linear;
	}
	.timecodes {
		display: flex;
		justify-content: space-between;
		font-size: 10px;
		font-family: ui-monospace, monospace;
		color: var(--text-secondary);
		flex-shrink: 0;
	}
</style>

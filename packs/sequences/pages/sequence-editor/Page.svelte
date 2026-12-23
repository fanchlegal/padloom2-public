<script lang="ts">
	import { sequencesApi } from '../../api';
	import type { PageProps } from '$lib/pages/registry';
	import { onDestroy, onMount } from 'svelte';
	import { page } from '$app/state';
	import { request } from '$lib/api';
	import { projectStore } from '$lib/project-store.svelte';
	import type { Sequence, SequenceBlock, SequenceTrack } from '../../types';
	import type { NodeKindDef } from '$lib/blocks/node-kinds';
	import { loadLibraryKinds } from '$lib/blocks/library-kinds';
	import EditorHeader from '$packs/sequences/ui/EditorHeader.svelte';
	import EditorToolbar from '$packs/sequences/ui/EditorToolbar.svelte';
	import SequenceInspector from '$packs/sequences/ui/SequenceInspector.svelte';
	import TimelineView from '$packs/sequences/ui/TimelineView.svelte';
	import { EditHistory } from '$packs/sequences/ui/history.svelte';
	import { SequenceTransport } from '$packs/sequences/ui/transport.svelte';
	import { RECORD_KIND, SequenceRecorder } from '$packs/sequences/ui/recorder.svelte';
	import { WaveformCache } from '$packs/sequences/ui/waveforms.svelte';
	import {
		FADE_FROM_DURATION,
		longestFade,
		TRACK_COLORS,
		blockColor,
		blockLabel,
		moveGroup,
		newId,
		pastedCopies,
		resolveTiming,
		snap,
		totalDuration
	} from '$packs/sequences/ui/timeline';

	// Les paramètres viennent du registre de pages (`/p/sequences/:id`), pas du routeur
	// SvelteKit : une page de pack n'a pas de route à elle.
	let { params }: PageProps = $props();
	const sequenceId = $derived(Number(params.id));

	let name = $state('');
	let tracks = $state<SequenceTrack[]>([]);
	let blocks = $state<SequenceBlock[]>([]);
	let libraryKinds = $state<Record<string, NodeKindDef>>({});
	// Les listes de domaine ne sont plus chargées ici depuis R1 : un champ `ref` charge
	// lui-même ce qu'il vise (cf. lib/entities.svelte.ts). `sequences` reste, la page en a
	// besoin pour elle-même.
	let sequences = $state<Sequence[]>([]);

	let ready = $state(false);
	let error = $state<string | null>(null);
	let selectedIds = $state<Set<string>>(new Set());
	let pxPerSec = $state(80);
	let addKind = $state('');
	let clipboard: SequenceBlock[] = [];
	const waveforms = new WaveformCache();

	let saveState = $state<'saved' | 'dirty' | 'saving' | 'error'>('saved');
	let saveTimer: ReturnType<typeof setTimeout> | undefined;

	// Historique : un instantané (nom, pistes, blocs) avant chaque modification.
	type Snapshot = { name: string; tracks: SequenceTrack[]; blocks: SequenceBlock[] };
	const history = new EditHistory<Snapshot>(
		() => $state.snapshot({ name, tracks, blocks }) as Snapshot,
		(s) => {
			name = s.name;
			tracks = s.tracks;
			blocks = s.blocks;
			selectedIds = new Set([...selectedIds].filter((id) => blocks.some((b) => b.id === id)));
			scheduleSave();
		}
	);
	const record = (key?: string) => history.record(key);

	// Lecture : état + WebSocket + commandes (cf. transport.svelte.ts).
	const transport = new SequenceTransport(() => sequenceId, {
		beforePlay: flushSave,
		onError: (message) => (error = message),
		onWidgetTriggered: (id) => recorder.captureTrigger(id),
		onWidgetValue: (id, v) => recorder.captureValue(id, v)
	});

	// ● Enregistrer (cf. recorder.svelte.ts) : les gestes de la prise deviennent des blocs.
	const recorder = new SequenceRecorder(transport, {
		tracks: () => tracks,
		blocks: () => blocks,
		setTracks: (v) => (tracks = v),
		setBlocks: (v) => (blocks = v),
		record: () => record(),
		changed: scheduleSave,
		onError: (message) => (error = message)
	});

	const resolved = $derived(resolveTiming(blocks));
	const total = $derived(totalDuration(resolved));
	const shownDuration = $derived(Math.max(total + 10, 30));
	const playhead = $derived(transport.playhead);
	// L'inspecteur ne règle qu'un bloc à la fois : avec plusieurs blocs sélectionnés, il reste vide.
	const selectedId = $derived(selectedIds.size === 1 ? [...selectedIds][0] : null);
	const selectedBlock = $derived(blocks.find((b) => b.id === selectedId) ?? null);
	const selectedResolved = $derived(resolved.find((b) => b.id === selectedId) ?? null);
	const selection = $derived(resolved.filter((b) => selectedIds.has(b.id)));
	const kindsByCategory = $derived.by(() => {
		const groups: Record<string, NodeKindDef[]> = {};
		for (const kind of Object.values(libraryKinds)) (groups[kind.category] ??= []).push(kind);
		return groups;
	});

	$effect(() => {
		const id = sequenceId;
		const projectId = projectStore.currentProjectId;
		if (!projectId) return;
		ready = false;
		Promise.all([
			sequencesApi.getSequence(id),
			sequencesApi.getSequenceStatus(id),
			sequencesApi.listSequences(projectId),
			loadLibraryKinds()
		])
			.then(([seq, status, sq, lk]) => {
				name = seq.name;
				tracks = seq.tracks;
				blocks = seq.blocks;
				transport.applyStatus(status);
				sequences = sq;
				libraryKinds = lk;
				addKind = 'dmx_channels' in lk ? 'dmx_channels' : (Object.keys(lk)[0] ?? '');
				ready = true;
			})
			.catch((e) => (error = (e as Error).message));
	});

	$effect(() => {
		for (const block of blocks) {
			const file = block.type === 'audio_output' ? block.config.file : null;
			if (typeof file === 'string' && file) waveforms.request(file);
		}
	});

	onMount(transport.connect);
	onDestroy(() => {
		transport.dispose();
		if (saveTimer) {
			clearTimeout(saveTimer);
			void save();
		}
	});

	// --- Enregistrement (debounce) : le moteur relit la séquence en base à chaque « Lire » ---------
	function scheduleSave() {
		saveState = 'dirty';
		clearTimeout(saveTimer);
		saveTimer = setTimeout(save, 600);
	}

	async function save() {
		saveTimer = undefined;
		saveState = 'saving';
		try {
			await sequencesApi.updateSequence(sequenceId, { name, tracks, blocks: resolved });
			if (saveState === 'saving') saveState = 'saved';
		} catch (e) {
			error = (e as Error).message;
			saveState = 'error';
		}
	}

	async function flushSave() {
		if (saveTimer) {
			clearTimeout(saveTimer);
			await save();
		}
	}

	// --- Édition -----------------------------------------------------------------------------
	// `recordKey` : les modifications de même clé en moins de 700 ms ne comptent que pour une étape
	// d'annulation (un glisser = déplacer + changer de piste + redimensionner, une seule étape).
	function patchBlock(id: string, patch: Partial<SequenceBlock>, recordKey?: string) {
		record(recordKey ?? `b:${id}:${Object.keys(patch).join(',')}`);
		blocks = blocks.map((b) => (b.id === id ? { ...b, ...patch } : b));
		scheduleSave();
	}

	function moveGroupTo(id: string, start: number) {
		const moved = moveGroup(blocks, resolved, selectedIds, id, start);
		if (!moved) return;
		record(`drag:${id}`);
		blocks = moved;
		scheduleSave();
	}

	function moveBlock(id: string, start: number) {
		if (selectedIds.size > 1 && selectedIds.has(id)) return moveGroupTo(id, start);
		const block = blocks.find((b) => b.id === id);
		if (!block) return;
		if (block.timing_mode === 'relative') {
			const parent = resolved.find((b) => b.id === block.relative_to);
			const parentEnd = parent ? parent.start + parent.duration : 0;
			patchBlock(
				id,
				{ relative_offset: Math.round((start - parentEnd) * 100) / 100 },
				`drag:${id}`
			);
		} else {
			patchBlock(id, { start }, `drag:${id}`);
		}
	}

	function firstTrackId(): string {
		if (tracks.length === 0) addTrack();
		return tracks[0].id;
	}

	function addTrack() {
		record();
		const id = newId(
			'piste',
			tracks.map((t) => t.id)
		);
		tracks = [
			...tracks,
			{
				id,
				name: `Piste ${tracks.length + 1}`,
				muted: false,
				color: TRACK_COLORS[tracks.length % TRACK_COLORS.length]
			}
		];
		scheduleSave();
	}

	function patchTrack(id: string, patch: Partial<SequenceTrack>) {
		record(`t:${id}:${Object.keys(patch).join(',')}`);
		tracks = tracks.map((t) => (t.id === id ? { ...t, ...patch } : t));
		scheduleSave();
	}

	function deleteTrack(id: string) {
		record();
		tracks = tracks.filter((t) => t.id !== id);
		scheduleSave();
	}

	function addBlock(trackId: string, at: number) {
		const kind = libraryKinds[addKind];
		if (!kind) return;
		record();
		const config = { ...kind.defaultData };
		if (FADE_FROM_DURATION.has(kind.kind)) delete config.fade; // absent = durée du bloc
		const id = newId(
			'bloc',
			blocks.map((b) => b.id)
		);
		blocks = [
			...blocks,
			{
				id,
				track_id: trackId,
				name: '',
				timing_mode: 'absolute',
				start: snap(at),
				duration: FADE_FROM_DURATION.has(kind.kind) ? 2 : 0,
				relative_to: null,
				relative_offset: 0,
				type: kind.kind,
				config
			}
		];
		selectedIds = new Set([id]);
		scheduleSave();
	}

	function deleteBlocks(ids: Set<string>) {
		if (ids.size === 0) return;
		record();
		// Les blocs qui en dépendaient gardent leur place : on les passe en absolu à leur start actuel.
		blocks = blocks
			.filter((b) => !ids.has(b.id))
			.map((b) => {
				if (b.timing_mode === 'relative' && b.relative_to && ids.has(b.relative_to)) {
					const at = resolved.find((r) => r.id === b.id)?.start ?? b.start;
					return {
						...b,
						timing_mode: 'absolute',
						start: at,
						relative_to: null,
						relative_offset: 0
					};
				}
				return b;
			});
		selectedIds = new Set([...selectedIds].filter((id) => !ids.has(id)));
		scheduleSave();
	}

	function changeTrack(id: string, trackId: string) {
		patchBlock(id, { track_id: trackId }, `drag:${id}`);
	}

	function copyBlocks() {
		if (selection.length > 0) clipboard = $state.snapshot(selection) as SequenceBlock[];
	}

	/** Colle le presse-papiers de sorte que son bloc le plus tôt tombe à `at` (par défaut la tête de
	 * lecture), sur les mêmes pistes, en absolu : un bloc relatif copié garderait sinon un lien vers
	 * son parent d'origine. */
	function pasteBlocks(at: number = playhead) {
		if (clipboard.length === 0) return;
		record();
		const added = pastedCopies(
			clipboard,
			at,
			blocks.map((b) => b.id),
			(source) => (tracks.some((t) => t.id === source.track_id) ? source.track_id : firstTrackId())
		);
		blocks = [...blocks, ...added];
		selectedIds = new Set(added.map((b) => b.id));
		scheduleSave();
	}

	/** Copie la sélection juste après sa fin. */
	function duplicateBlocks() {
		if (selection.length === 0) return;
		copyBlocks();
		pasteBlocks(Math.max(...selection.map((b) => b.start + b.duration)));
	}

	async function onConfigChange(blockId: string, data: Record<string, unknown>) {
		const block = blocks.find((b) => b.id === blockId);
		if (!block) return;
		const fileChanged =
			block.type === 'audio_output' && data.file && data.file !== block.config.file;
		const patch: Partial<SequenceBlock> = { config: data };
		if (block.type === 'recall_scene_up_down') {
			// Sans durée, une pause en plein fondu ne le reprendrait pas.
			const duration = longestFade(data);
			if (duration !== longestFade(block.config)) patch.duration = duration;
		}
		patchBlock(blockId, patch);
		if (fileChanged) {
			// La durée du bloc suit celle du fichier, comme dans padloom v1.
			try {
				const meta = await request<{ duration: number }>(
					`/api/audio/metadata?file=${encodeURIComponent(String(data.file))}`
				);
				if (meta.duration) patchBlock(blockId, { duration: Math.round(meta.duration * 100) / 100 });
			} catch {
				// Métadonnées illisibles : la durée reste celle que l'utilisateur règle à la main.
			}
		}
	}

	const label = (block: SequenceBlock) => blockLabel(block, libraryKinds);
	const color = (block: SequenceBlock, track: SequenceTrack) =>
		blockColor(block, track, libraryKinds);

	function onKeydown(e: KeyboardEvent) {
		const target = e.target as HTMLElement;
		if (['INPUT', 'SELECT', 'TEXTAREA'].includes(target.tagName) || target.isContentEditable)
			return;
		const mod = e.metaKey || e.ctrlKey;
		const key = e.key.toLowerCase();
		if (e.code === 'Space') {
			e.preventDefault();
			if (!transport.running) void transport.play();
			else if (transport.paused) void transport.resume();
			else void transport.pause();
		} else if (e.key === 'Escape' && transport.running) {
			void transport.stop();
		} else if ((e.key === 'Delete' || e.key === 'Backspace') && selectedIds.size > 0) {
			e.preventDefault();
			deleteBlocks(selectedIds);
		} else if (mod && key === 'a') {
			e.preventDefault();
			selectedIds = new Set(blocks.map((b) => b.id));
		} else if (mod && key === 'z') {
			e.preventDefault();
			if (e.shiftKey) history.redo();
			else history.undo();
		} else if (mod && key === 'y') {
			e.preventDefault();
			history.redo();
		} else if (mod && key === 'c') {
			copyBlocks();
		} else if (mod && key === 'v') {
			e.preventDefault();
			pasteBlocks();
		} else if (mod && key === 'd') {
			e.preventDefault();
			duplicateBlocks();
		}
	}
</script>

<svelte:window onkeydown={onKeydown} />

<div class="editor">
	<EditorHeader
		bind:name
		bind:pxPerSec
		{saveState}
		{ready}
		{total}
		{transport}
		recording={recorder.recording}
		canRecord={RECORD_KIND in libraryKinds}
		onRecord={recorder.start}
		onRename={() => {
			record('name');
			scheduleSave();
		}}
	/>

	{#if error}
		<div class="banner error">
			{error}
			<button type="button" onclick={() => (error = null)}>✕</button>
		</div>
	{/if}

	<EditorToolbar
		{kindsByCategory}
		bind:addKind
		canUndo={history.canUndo}
		canRedo={history.canRedo}
		{playhead}
		modificationsPending={transport.running && saveState !== 'saved'}
		onAddTrack={addTrack}
		onAddBlock={() => addBlock(selectedResolved?.track_id ?? firstTrackId(), playhead)}
		onUndo={() => history.undo()}
		onRedo={() => history.redo()}
	/>

	<div class="main">
		<div class="scroller">
			{#if ready}
				<TimelineView
					{tracks}
					blocks={resolved}
					{selectedIds}
					{playhead}
					playing={transport.running && !transport.paused}
					{pxPerSec}
					duration={shownDuration}
					firedIds={transport.firedIds}
					waveforms={waveforms.data}
					blockLabel={label}
					blockColor={color}
					onSelect={(id, additive) => {
						if (id === null) selectedIds = new Set();
						else if (!additive) selectedIds = new Set([id]);
						else {
							const next = new Set(selectedIds);
							if (!next.delete(id)) next.add(id);
							selectedIds = next;
						}
					}}
					onSelectMany={(ids) => (selectedIds = new Set(ids))}
					onMove={moveBlock}
					onChangeTrack={changeTrack}
					onResize={(id, d) => patchBlock(id, { duration: d }, `drag:${id}`)}
					onSeek={transport.seek}
					onAddAt={(trackId, at) => addBlock(trackId, at)}
					onTrackRename={(id, n) => patchTrack(id, { name: n })}
					onTrackToggleMute={(id) =>
						patchTrack(id, { muted: !tracks.find((t) => t.id === id)?.muted })}
					onTrackDelete={deleteTrack}
				/>
				{#if tracks.length === 0}
					<p class="empty">Ajoute une piste pour commencer.</p>
				{/if}
			{/if}
		</div>

		<SequenceInspector
			block={selectedBlock}
			{resolved}
			{blocks}
			{tracks}
			{libraryKinds}
			blockLabel={label}
			onPatch={(id, patch) => patchBlock(id, patch)}
			{onConfigChange}
			selectedCount={selectedIds.size}
			onDelete={(id) => deleteBlocks(new Set([id]))}
		/>
	</div>
</div>

<style>
	.editor {
		display: flex;
		flex-direction: column;
		height: calc(100vh - 52px);
		min-height: 480px;
	}
	.banner.error {
		display: flex;
		justify-content: space-between;
		padding: 8px 16px;
		background: var(--red-soft);
		color: var(--red);
	}
	.banner button {
		background: none;
		border: none;
		color: inherit;
	}
	.main {
		flex: 1;
		display: flex;
		min-height: 0;
	}
	.scroller {
		flex: 1;
		overflow: auto;
		min-width: 0;
	}
	.empty {
		padding: 16px;
		color: var(--text-hint);
		font-size: 13px;
	}
</style>

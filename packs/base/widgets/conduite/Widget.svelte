<script lang="ts">
	import { untrack } from 'svelte';
	import { api } from '$lib/api';
	import { openLive } from '$lib/live/socket';
	import type { Widget } from '$lib/types';
	import type { WidgetProps } from '$lib/widgets/contract';
	import { press, START, titleOf, toggle, type Passage, type Progress } from './state';

	// La liste des passages d'un spectacle, qui suit les pads : toucher un pad de la vue (écran,
	// MIDI, OSC, horloge) met son passage en cours. Elle ne lance rien elle-même. Sur un second écran,
	// `source_widget_id` lui fait suivre la conduite d'une autre vue, ses passages comme ses pads.
	let { widget, interactive = false }: WidgetProps = $props();

	const sourceId = $derived(widget.style.source_widget_id as number | null | undefined);
	let source = $state.raw<Widget | null>(null);
	const passages = $derived(
		((sourceId ? source : widget)?.style.passages as Passage[] | undefined) ?? []
	);
	const label = $derived(widget.style.label ?? '');
	const storageKey = $derived(`padloom2.conduite.${widget.id}`);

	let progress = $state<Progress>(START);
	let pads = $state<Widget[]>([]);
	let error = $state(false);
	let listEl = $state<HTMLDivElement>();

	const current = $derived(passages.find((p) => p.id === progress.current));

	function save(next: Progress) {
		progress = next;
		try {
			localStorage.setItem(storageKey, JSON.stringify(next));
		} catch {
			// Stockage refusé (navigation privée) : la liste marche, elle ne survit pas au rechargement.
		}
	}

	$effect(() => {
		if (!interactive) return;
		try {
			const saved = JSON.parse(localStorage.getItem(storageKey) ?? 'null');
			if (Array.isArray(saved?.done))
				progress = { current: saved.current ?? null, done: saved.done };
		} catch {
			// Valeur illisible : on repart du début.
		}
	});

	$effect(() => {
		const followed = sourceId;
		let viewId = widget.view_id;

		const loadPads = async () => {
			try {
				if (followed) {
					source = await api.getWidget(followed);
					viewId = source.view_id;
				}
				pads = (await api.getView(viewId)).widgets;
				error = false;
			} catch {
				error = true;
			}
		};

		// Connexion à soi, sans « hello » : le Player garde `widget_triggered` pour le flash des
		// pads, et une part live de pack qui le prendrait l'en priverait (cf. lib/live/registry).
		// Rouverte après une coupure, elle relit les pads : la vue a pu changer entre-temps.
		const connect = () =>
			openLive(
				(message) => {
					if (message.type === 'view_reload' && message.view_ids?.includes(viewId)) loadPads();
					if (message.type !== 'widget_triggered') return;
					const pad = pads.find((w) => w.id === message.widget_id);
					if (!pad) return;
					const next = press(passages, progress, pad.local_no);
					if (next !== progress) save(next);
				},
				(_send, again) => again && loadPads()
			);

		return untrack(() => {
			loadPads();
			if (interactive) return connect();
		});
	});

	// Le passage en cours reste visible dans une longue liste.
	$effect(() => {
		if (!progress.current) return;
		listEl?.querySelector('.current')?.scrollIntoView({ block: 'nearest' });
	});
</script>

<div class="conduite">
	{#if label}<span class="label">{label}</span>{/if}
	{#if error}
		<span class="error">
			{sourceId ? 'Conduite suivie illisible' : 'Pads de la vue illisibles'} : la liste ne suit plus.
		</span>
	{/if}

	<div class="list" bind:this={listEl}>
		{#each passages as p, i (p.id)}
			{@const isCurrent = p.id === progress.current}
			{@const isDone = !isCurrent && progress.done.includes(p.id)}
			<label class="line" class:current={isCurrent} class:done={isDone} class:interactive>
				<input
					type="checkbox"
					checked={isDone}
					disabled={!interactive}
					onchange={(e) => {
						save(toggle(progress, p.id));
						// Terminer le passage en cours le coche ; sinon la case suit l'état calculé.
						e.currentTarget.checked = progress.done.includes(p.id) && progress.current !== p.id;
					}}
				/>
				<span class="no">{i + 1}</span>
				<span class="title">{titleOf(p, pads)}</span>
				{#if isCurrent}<span class="badge">en cours</span>{/if}
			</label>
		{/each}
		{#if passages.length === 0}
			<span class="empty">Aucun passage</span>
		{/if}
	</div>

	{#if current?.note}
		<div class="note"><span class="note-title">Pour lancer la suite</span>{current.note}</div>
	{/if}
	{#if interactive && (progress.current || progress.done.length > 0)}
		<button type="button" class="reset" onclick={() => save(START)}>Repartir du début</button>
	{/if}
</div>

<style>
	.conduite {
		width: 100%;
		height: 100%;
		display: flex;
		flex-direction: column;
		gap: 6px;
		padding: 8px;
		border-radius: 8px;
		background: var(--surface-3);
		overflow: hidden;
		box-sizing: border-box;
	}
	.label {
		font-size: 11px;
		color: var(--text-secondary);
		padding: 0 2px;
	}
	.error {
		font-size: 11px;
		color: var(--red);
	}
	.list {
		flex: 1;
		min-height: 0;
		overflow-y: auto;
		display: flex;
		flex-direction: column;
		gap: 1px;
	}
	.line {
		display: flex;
		align-items: center;
		gap: 8px;
		padding: 6px;
		border-radius: 5px;
		font-size: 13px;
		user-select: none;
		flex-shrink: 0;
	}
	.line.interactive {
		cursor: pointer;
	}
	.line input {
		flex-shrink: 0;
	}
	.no {
		flex-shrink: 0;
		min-width: 1.5em;
		text-align: right;
		color: var(--text-hint);
		font-variant-numeric: tabular-nums;
	}
	.title {
		flex: 1;
		min-width: 0;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}
	.line.done {
		opacity: 0.45;
	}
	.line.current {
		background: var(--accent);
		color: #111;
		font-weight: 600;
	}
	.line.current .no {
		color: inherit;
	}
	.badge {
		flex-shrink: 0;
		font-size: 11px;
	}
	.note {
		flex-shrink: 0;
		max-height: 45%;
		overflow-y: auto;
		padding: 8px 10px;
		border-radius: 6px;
		background: var(--surface-1);
		font-size: 16px;
		line-height: 1.35;
		white-space: pre-wrap;
		overflow-wrap: anywhere;
	}
	.note-title {
		display: block;
		font-size: 11px;
		color: var(--text-hint);
	}
	.empty {
		font-size: 11px;
		color: var(--text-hint);
		font-style: italic;
		padding: 4px 6px;
	}
	.reset {
		align-self: flex-end;
		flex-shrink: 0;
		font-size: 11px;
		padding: 3px 8px;
		border-radius: 5px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-2);
		color: var(--text-secondary);
		cursor: pointer;
	}
	.reset:hover {
		color: var(--text-primary);
	}
</style>

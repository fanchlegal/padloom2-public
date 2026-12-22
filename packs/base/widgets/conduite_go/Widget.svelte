<script lang="ts">
	import { untrack } from 'svelte';
	import { api } from '$lib/api';
	import type { Widget } from '$lib/types';
	import type { WidgetProps } from '$lib/widgets/contract';
	import { press, START, titleOf, toggle, type Passage, type Progress } from '../conduite/state';
	import { advance, DOUBLE_GO_MS, nextOf } from './go';

	// La liste des passages d'un spectacle, avec un bouton GO qui lance le pad du passage suivant.
	// Un pad touché directement (écran, MIDI, OSC, horloge) recale la liste, et GO repart de là.
	// Le corps est celui de la Conduite, recopié : elle ne lance rien, c'est ce qui les sépare.
	let { widget, interactive = false }: WidgetProps = $props();

	const passages = $derived((widget.style.passages as Passage[] | undefined) ?? []);
	const label = $derived(widget.style.label ?? '');
	const storageKey = $derived(`padloom2.conduite_go.${widget.id}`);

	let progress = $state<Progress>(START);
	let pads = $state<Widget[]>([]);
	let loaded = $state(false);
	let error = $state(false);
	let goError = $state<string | null>(null);
	let locked = $state(false);
	// Le GO parti dont le serveur n'a pas encore confirmé le pad, et où on en était avant lui.
	let sent: { id: string; pad: number; before: Progress } | null = null;
	let listEl = $state<HTMLDivElement>();

	const current = $derived(passages.find((p) => p.id === progress.current));
	const known = $derived(new Set(pads.map((w) => w.local_no)));
	const next = $derived(nextOf(passages, progress, known));

	function save(next: Progress) {
		progress = next;
		try {
			localStorage.setItem(storageKey, JSON.stringify(next));
		} catch {
			// Stockage refusé (navigation privée) : la liste marche, elle ne survit pas au rechargement.
		}
	}

	/** Même appel que le clic sur le pad. La liste avance tout de suite, sans attendre la réponse : elle
	 *  n'arrive qu'à la fin du flow, parfois celle du morceau. */
	function go() {
		const pad = pads.find((w) => w.local_no === next?.pad);
		if (!next || !pad || locked) return;
		locked = true;
		setTimeout(() => (locked = false), DOUBLE_GO_MS);
		goError = null;
		const mine = { id: next.id, pad: pad.local_no, before: progress };
		sent = mine;
		save(advance(passages, progress, next));
		api.triggerWidget(pad.id, {}).catch((e) => {
			// Rien n'est parti : la liste revient où elle était, GO relancera le même passage.
			if (sent !== mine) return;
			sent = null;
			goError = `GO n'est pas parti : ${(e as Error).message}`;
			if (progress.current === mine.id) save(mine.before);
		});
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
		const viewId = widget.view_id;
		let closed = false;
		let ws: WebSocket | null = null;
		let retry: ReturnType<typeof setTimeout>;

		const loadPads = () =>
			api
				.getView(viewId)
				.then((v) => {
					pads = v.widgets;
					loaded = true;
					error = false;
				})
				.catch(() => (error = true));

		// Connexion à soi, sans « hello » : le Player garde `widget_triggered` pour le flash des
		// pads, et une part live de pack qui le prendrait l'en priverait (cf. lib/live/registry).
		function connect() {
			const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
			ws = new WebSocket(`${protocol}//${location.host}/ws`);
			ws.onmessage = (event) => {
				const message = JSON.parse(event.data);
				if (message.type === 'view_reload' && message.view_ids?.includes(viewId)) loadPads();
				if (message.type !== 'widget_triggered') return;
				const pad = pads.find((w) => w.id === message.widget_id);
				if (!pad) return;
				if (sent?.pad === pad.local_no) sent = null;
				const moved = press(passages, progress, pad.local_no);
				if (moved !== progress) save(moved);
			};
			ws.onclose = () => {
				if (!closed) retry = setTimeout(connect, 1500);
			};
		}

		untrack(() => {
			loadPads();
			if (interactive) connect();
		});
		return () => {
			closed = true;
			clearTimeout(retry);
			ws?.close();
		};
	});

	// Le suivant puis le passage en cours restent visibles dans une longue liste. Seule la liste défile :
	// `scrollIntoView` ferait aussi bouger la vue, et GO avec elle, sur un petit écran.
	$effect(() => {
		if (!listEl || (!progress.current && !next)) return;
		for (const name of ['.next', '.current']) {
			const line = listEl.querySelector(name)?.getBoundingClientRect();
			if (!line) continue;
			const list = listEl.getBoundingClientRect();
			if (line.top < list.top) listEl.scrollTop -= list.top - line.top;
			else if (line.bottom > list.bottom) listEl.scrollTop += line.bottom - list.bottom;
		}
	});
</script>

<div class="conduite">
	<!-- Loin de GO : un doigt à côté ne doit pas renvoyer la liste au début. -->
	<div class="head">
		{#if label}<span class="label">{label}</span>{/if}
		{#if interactive && (progress.current || progress.done.length > 0)}
			<button type="button" class="reset" onclick={() => save(START)}>Repartir du début</button>
		{/if}
	</div>
	{#if error}<span class="error">Pads de la vue illisibles : la liste ne suit plus.</span>{/if}
	{#if goError}<span class="error">{goError}</span>{/if}

	<div class="list" bind:this={listEl}>
		{#each passages as p, i (p.id)}
			{@const isCurrent = p.id === progress.current}
			{@const isDone = !isCurrent && progress.done.includes(p.id)}
			{@const isNext = p.id === next?.id}
			<label
				class="line"
				class:current={isCurrent}
				class:next={isNext}
				class:done={isDone}
				class:interactive
			>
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
				{#if isCurrent}<span class="badge">en cours</span>
				{:else if isNext}<span class="badge">suivant</span>
				{:else if loaded && p.pad !== null && !known.has(p.pad)}
					<span class="error">pad introuvable</span>
				{/if}
			</label>
		{/each}
		{#if passages.length === 0}
			<span class="empty">Aucun passage</span>
		{/if}
	</div>

	{#if current?.note}
		<div class="note"><span class="note-title">Pour lancer la suite</span>{current.note}</div>
	{/if}
	<!-- Entrée gardée enfoncée reclique le bouton sans fin : seul le premier appui compte. -->
	<button
		type="button"
		class="go"
		class:locked
		disabled={!interactive || !next}
		onkeydown={(e) => e.repeat && e.preventDefault()}
		onclick={go}
	>
		<strong>GO</strong>
		<span
			>{next ? titleOf(next, pads) : passages.length > 0 && loaded ? 'Fin de la liste' : ''}</span
		>
	</button>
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
	.head {
		flex-shrink: 0;
		display: flex;
		align-items: center;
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
	.line.next {
		box-shadow: inset 0 0 0 1px var(--accent);
		opacity: 1;
	}
	.go {
		flex-shrink: 0;
		display: flex;
		align-items: center;
		justify-content: center;
		gap: 12px;
		min-height: 64px;
		padding: 8px 12px;
		border: 0;
		border-radius: 8px;
		background: var(--accent);
		color: #111;
		font-size: 15px;
		cursor: pointer;
		touch-action: manipulation;
	}
	.go strong {
		font-size: 26px;
	}
	.go span {
		min-width: 0;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}
	.go.locked,
	.go:disabled {
		opacity: 0.5;
	}
	.go:disabled {
		cursor: default;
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
		margin-left: auto;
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

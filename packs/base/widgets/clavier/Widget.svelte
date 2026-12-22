<script lang="ts">
	import { api } from '$lib/api';
	import type { Widget } from '$lib/types';
	import type { WidgetProps } from '$lib/widgets/contract';
	import { isTyping, lineFor, type KeyLine } from './keys';

	// Le clavier de l'ordinateur, ou une télécommande de présentation qui se comporte comme lui,
	// lance les pads de la vue. Même appel que le clic du Player : un appui, sans relâchement.
	let { widget, interactive = false }: WidgetProps = $props();

	const lines = $derived((widget.style.touches as KeyLine[] | undefined) ?? []);
	const label = $derived(widget.style.label ?? '');

	let pads = $state<Widget[]>([]);
	let error = $state<string | null>(null);
	// Le navigateur n'envoie les touches qu'à la fenêtre active, et pas quand une page web intégrée
	// à la vue a pris le focus : autant que ça se voie.
	let active = $state(document.hasFocus());

	const padOf = (line: KeyLine) => pads.find((w) => w.local_no === line.pad);
	const nameOf = (line: KeyLine) =>
		padOf(line)?.style.label || (line.pad === null ? 'Aucun pad' : `Pad ${line.pad}`);

	// `widget` est un nouvel objet à chaque relecture de la vue par le Player (une macro vient de la
	// changer) : les pads se relisent alors en même temps.
	$effect(() => {
		let stale = false;
		api
			.getView(widget.view_id)
			.then((v) => {
				if (stale) return;
				pads = v.widgets;
				error = null;
			})
			.catch((e) => {
				if (!stale) error = `Pads de la vue illisibles : ${(e as Error).message}`;
			});
		return () => (stale = true);
	});

	function onKey(e: KeyboardEvent) {
		const line = lineFor(lines, e, isTyping(e.target as HTMLElement | null));
		if (!line) return;
		// Pour une touche tenue et au relâchement aussi : sinon la page défile, ou Espace reclique le
		// bouton qui a le focus.
		e.preventDefault();
		e.stopPropagation();
		if (e.type === 'keyup' || e.repeat || line.pad === null) return;
		const pad = padOf(line);
		if (!pad) {
			error = `${line.name} : pad ${line.pad} introuvable dans cette vue.`;
			return;
		}
		error = null;
		api.triggerWidget(pad.id, {}).catch((err) => (error = (err as Error).message));
	}

	$effect(() => {
		if (!interactive) return;
		// En capture : avant les autres widgets, dont certains réagissent aussi à Entrée.
		window.addEventListener('keydown', onKey, true);
		window.addEventListener('keyup', onKey, true);
		return () => {
			window.removeEventListener('keydown', onKey, true);
			window.removeEventListener('keyup', onKey, true);
		};
	});
</script>

<svelte:window onfocus={() => (active = true)} onblur={() => (active = false)} />

<div class="clavier">
	{#if label}<span class="label">{label}</span>{/if}
	{#if error}<span class="error">{error}</span>{/if}
	{#if interactive && !active}
		<span class="error">Touches inactives : clique dans cette fenêtre.</span>
	{/if}

	<div class="list">
		{#each lines as line (line.id)}
			<div class="line">
				<kbd>{line.name}</kbd>
				<span class="pad">{nameOf(line)}</span>
			</div>
		{:else}
			<span class="empty">Aucune touche</span>
		{/each}
	</div>
</div>

<style>
	.clavier {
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
		cursor: default;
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
		gap: 4px;
	}
	.line {
		display: flex;
		align-items: center;
		gap: 8px;
		font-size: 13px;
		flex-shrink: 0;
	}
	kbd {
		flex-shrink: 0;
		min-width: 1.8em;
		padding: 2px 6px;
		border-radius: 4px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-1);
		font: inherit;
		font-size: 12px;
		text-align: center;
	}
	.pad {
		min-width: 0;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}
	.empty {
		font-size: 11px;
		color: var(--text-hint);
		font-style: italic;
	}
</style>

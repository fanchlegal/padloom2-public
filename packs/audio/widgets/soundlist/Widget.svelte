<script lang="ts">
	import { tick, untrack } from 'svelte';
	import { audioApi } from '../../api';
	import { EMPTY_LIVE, type WidgetProps } from '$lib/widgets/contract';

	// Les sons d'un dossier : en toucher un lance le flow du widget avec `file`, son chemin. Ce que le
	// choix fait (jouer, charger une platine) est l'affaire des blocs qui suivent.
	let { widget, interactive = false, live = EMPTY_LIVE, onChange }: WidgetProps = $props();

	type Listing = Awaited<ReturnType<typeof audioApi.listAudioFiles>>;

	const label = $derived(widget.style.label ?? '');
	const folder = $derived(((widget.style.folder as string) ?? '').trim().replace(/^\/+|\/+$/g, ''));

	let listing = $state<Listing | null>(null);
	let error = $state(false);
	let chosen = $state('');
	let asked = 0;
	let listEl = $state<HTMLDivElement>();

	const nameOf = (path: string) => (path.split('/').pop() ?? path).replace(/\.[^.]+$/, '');

	function open(dir: string) {
		const mine = ++asked;
		audioApi
			.listAudioFiles(dir)
			.then((l) => {
				if (mine !== asked) return; // un autre dossier a été ouvert entre-temps
				listing = l;
				error = false;
			})
			.catch(() => {
				if (mine === asked) error = true;
			});
	}

	$effect(() => open(folder));

	// Commande « choisi » (`pl.widget(…).emit("choisi", file=…)`) : montre un choix fait ailleurs, sur un
	// autre écran ou par un script, sans rien lancer.
	$effect(() => {
		if (live.command?.command !== 'choisi') return;
		const file = (live.command.payload as { file?: string } | undefined)?.file;
		if (typeof file === 'string') untrack(() => (chosen = file));
	});

	// Le son choisi reste sous les yeux : en ouvrant un dossier, ou choisi par un script.
	$effect(() => {
		void [listing, chosen];
		tick().then(() => {
			const row = listEl?.querySelector<HTMLElement>('.chosen');
			if (!listEl || !row) return;
			const top = row.offsetTop - listEl.offsetTop;
			if (top < listEl.scrollTop) listEl.scrollTop = top;
			else if (top + row.offsetHeight > listEl.scrollTop + listEl.clientHeight)
				listEl.scrollTop = top + row.offsetHeight - listEl.clientHeight;
		});
	});

	function pick(path: string) {
		if (!interactive) return;
		chosen = path;
		onChange?.({ file: path });
	}
</script>

<div class="soundlist" style:--choisi={widget.style.color ?? null}>
	<div class="head">
		{#if listing && listing.parent !== null}
			<button
				type="button"
				aria-label="Dossier du dessus"
				disabled={!interactive}
				onclick={() => open(listing?.parent ?? '')}>‹</button
			>
		{/if}
		<span class="title">{chosen ? nameOf(chosen) : label}</span>
		{#if interactive}
			<!-- Un son ajouté pendant le spectacle n'apparaît qu'en rouvrant le dossier. -->
			<button
				type="button"
				aria-label="Relire le dossier"
				onclick={() => open(listing?.current ?? folder)}>↻</button
			>
		{/if}
	</div>
	<div class="list" bind:this={listEl}>
		{#if error}
			<button type="button" class="row error" disabled={!interactive} onclick={() => open('')}>
				Dossier introuvable
			</button>
		{:else if listing}
			{#each listing.entries as entry (entry.path)}
				<button
					type="button"
					class="row"
					class:dir={entry.is_dir}
					class:chosen={entry.path === chosen}
					disabled={!interactive}
					onclick={() => (entry.is_dir ? open(entry.path) : pick(entry.path))}
					>{entry.is_dir ? `${entry.name} ›` : nameOf(entry.name)}</button
				>
			{:else}
				<span class="empty">Aucun son</span>
			{/each}
		{/if}
	</div>
</div>

<style>
	.soundlist {
		width: 100%;
		height: 100%;
		box-sizing: border-box;
		display: flex;
		flex-direction: column;
		gap: 6px;
		padding: 8px;
		border-radius: 8px;
		background: var(--surface-3);
		overflow: hidden;
	}
	.head {
		display: flex;
		align-items: center;
		gap: 8px;
		padding: 0 4px;
	}
	.title {
		flex: 1;
		min-width: 0;
		font-size: 13px;
		font-weight: 600;
		color: var(--text-primary);
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.head button {
		min-width: 28px;
		height: 24px;
		padding: 0;
		border: 0;
		background: none;
		color: var(--text-secondary);
		font-size: 18px;
		line-height: 1;
		cursor: pointer;
	}
	.list {
		flex: 1;
		min-height: 0;
		overflow-y: auto;
		display: flex;
		flex-direction: column;
		gap: 3px;
	}
	.row {
		flex: none;
		width: 100%;
		min-height: 32px;
		padding: 4px 10px;
		border: 0;
		border-radius: 6px;
		background: var(--surface-2);
		color: var(--text-primary);
		font: inherit;
		font-size: 13px;
		text-align: left;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
		cursor: pointer;
	}
	.row:disabled {
		cursor: default;
	}
	.dir {
		color: var(--text-secondary);
	}
	.error {
		color: var(--red);
	}
	.chosen {
		--fond: var(--choisi, var(--accent));
		background: var(--fond);
		color: lab(from var(--fond) clamp(7, (65 - l) * 1000, 94) 0 0);
		font-weight: 600;
	}
	.empty {
		padding: 6px 10px;
		font-size: 13px;
		color: var(--text-secondary);
	}
</style>

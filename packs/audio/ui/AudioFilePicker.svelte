<script lang="ts">
	import { audioApi, type FileUsage } from '../api';

	type Listing = Awaited<ReturnType<typeof audioApi.listAudioFiles>>;

	let { value, onSelect }: { value: string; onSelect: (path: string) => void } = $props();

	let dialog: HTMLDialogElement;
	let fileInput: HTMLInputElement;
	let listing = $state<Listing | null>(null);
	let error = $state<string | null>(null);
	let uploading = $state(false);
	let dragging = $state(false);
	let filter = $state('');

	const crumbs = $derived(
		(listing?.current ?? '')
			.split('/')
			.filter(Boolean)
			.map((name, i, all) => ({ name, path: all.slice(0, i + 1).join('/') }))
	);
	const shown = $derived(
		(listing?.entries ?? []).filter((e) => e.name.toLowerCase().includes(filter.toLowerCase()))
	);

	function load(dir: string) {
		filter = '';
		error = null;
		audioApi
			.listAudioFiles(dir)
			.then((l) => (listing = l))
			.catch((e) => (error = (e as Error).message));
	}

	function openDialog() {
		// ouvre dans le dossier du fichier courant s'il est relatif
		const dir = value && !value.startsWith('/') ? value.split('/').slice(0, -1).join('/') : '';
		load(dir);
		dialog.showModal();
	}

	function pick(path: string) {
		onSelect(path);
		dialog.close();
	}

	async function newFolder() {
		const name = prompt('Nom du nouveau dossier');
		if (!name) return;
		try {
			load((await audioApi.createAudioFolder(listing?.current ?? '', name)).path);
		} catch (err) {
			error = (err as Error).message;
		}
	}

	async function act(op: () => Promise<unknown>) {
		try {
			await op();
			load(listing?.current ?? '');
		} catch (err) {
			error = (err as Error).message;
		}
	}

	const SHOWN = 8;
	const lines = (places: string[]) =>
		places
			.slice(0, SHOWN)
			.map((p) => `• ${p}`)
			.concat(places.length > SHOWN ? [`… et ${places.length - SHOWN} autres endroits`] : [])
			.join('\n');
	const count = (n: number) => (n > 1 ? `${n} blocs` : '1 bloc');

	function move(path: string, dir: string, name?: string) {
		return act(async () => {
			const { usage } = await audioApi.moveAudioEntry(path, dir, name);
			const done = usage.blocks
				? `Le nouveau nom est repris dans ${count(usage.blocks)} :\n${lines(usage.places)}`
				: '';
			const todo = usage.scripts.length
				? `À changer à la main, un script y écrit l’ancien nom :\n${lines(usage.scripts)}`
				: '';
			if (done || todo) alert([done, todo].filter(Boolean).join('\n\n'));
			// L'éditeur ouvert tient encore les anciens noms, et les remettrait au prochain enregistrement.
			if (done) location.reload();
		});
	}

	function rename(e: { name: string; path: string }) {
		const name = prompt('Nouveau nom', e.name);
		if (name && name !== e.name) move(e.path, listing?.current ?? '', name);
	}

	function warning(usage: FileUsage) {
		const played = usage.blocks
			? `\n\n${count(usage.blocks)} ${usage.blocks > 1 ? 'le jouent et ne joueront' : 'le joue et ne jouera'} plus rien :\n${lines(usage.places)}`
			: '';
		const named = usage.scripts.length
			? `\n\nUn script écrit son nom :\n${lines(usage.scripts)}`
			: '';
		return played + named || '\n\nAucun bloc ne le joue.';
	}

	function remove(e: { name: string; path: string; is_dir: boolean }) {
		act(async () => {
			// Un dossier ne se supprime que vide : rien n'en est joué.
			const more = e.is_dir ? '' : warning(await audioApi.getAudioFileUsage(e.path));
			if (confirm(`Supprimer ${e.is_dir ? 'le dossier' : 'le fichier'} « ${e.name} » ?${more}`))
				await audioApi.deleteAudioEntry(e.path);
		});
	}

	// glisser une ligne sur un dossier (liste, « parent » ou fil d'Ariane) la déplace dedans
	let dragged: string | null = null;
	function dropTarget(dir: string) {
		return {
			ondragover: (e: DragEvent) => dragged && e.preventDefault(),
			ondrop: (e: DragEvent) => {
				if (!dragged) return;
				e.preventDefault();
				e.stopPropagation();
				const path = dragged;
				dragged = null;
				move(path, dir);
			}
		};
	}

	async function upload(file: File | undefined) {
		if (!file) return;
		uploading = true;
		error = null;
		try {
			pick((await audioApi.uploadAudioFile(file, listing?.current ?? '')).path);
		} catch (err) {
			error = (err as Error).message;
		} finally {
			uploading = false;
		}
	}
</script>

<div class="file-field">
	<input
		type="text"
		{value}
		placeholder="chemin relatif au dossier audio, ou chemin absolu"
		oninput={(e) => onSelect(e.currentTarget.value)}
	/>
	<button type="button" onclick={openDialog}>Parcourir…</button>
</div>

<dialog
	bind:this={dialog}
	onclick={(e) => e.target === dialog && dialog.close()}
	ondragover={(e) => {
		e.preventDefault();
		dragging = true;
	}}
	ondragleave={() => (dragging = false)}
	ondrop={(e) => {
		e.preventDefault();
		dragging = false;
		upload(e.dataTransfer?.files[0]);
	}}
>
	<div class="box" class:dragging>
		<header>
			<nav class="crumbs">
				<button type="button" onclick={() => load('')} {...dropTarget('')}>🏠 audio</button>
				{#each crumbs as c (c.path)}
					/ <button type="button" onclick={() => load(c.path)} {...dropTarget(c.path)}>
						{c.name}
					</button>
				{/each}
			</nav>
			<button type="button" class="close" aria-label="Fermer" onclick={() => dialog.close()}>
				✕
			</button>
		</header>
		<div class="tools">
			<!-- svelte-ignore a11y_autofocus -->
			<input type="search" placeholder="Filtrer…" bind:value={filter} autofocus />
			<input
				bind:this={fileInput}
				type="file"
				accept=".mp3,.wav,.ogg,.flac,.aiff,.aif,audio/*"
				hidden
				onchange={(e) => {
					upload(e.currentTarget.files?.[0]);
					e.currentTarget.value = '';
				}}
			/>
			<button type="button" disabled={uploading} onclick={() => fileInput.click()}>
				{uploading ? 'Import…' : '📤 Importer'}
			</button>
			<button type="button" onclick={newFolder}>📁+ Dossier</button>
		</div>
		{#if error}
			<p class="err">{error}</p>
		{/if}
		<div class="list">
			{#if listing && listing.parent !== null}
				<button
					type="button"
					class="entry dir"
					onclick={() => load(listing?.parent ?? '')}
					{...dropTarget(listing.parent)}
				>
					↩ .. (dossier parent)
				</button>
			{/if}
			{#each shown as entry (entry.path)}
				<div
					class="row"
					role="listitem"
					draggable="true"
					ondragstart={() => (dragged = entry.path)}
					ondragend={() => (dragged = null)}
					{...entry.is_dir ? dropTarget(entry.path) : {}}
				>
					{#if entry.is_dir}
						<button type="button" class="entry dir" onclick={() => load(entry.path)}>
							📁 {entry.name}
						</button>
					{:else}
						<button
							type="button"
							class="entry file"
							class:current={entry.path === value}
							onclick={() => pick(entry.path)}
						>
							🎵 {entry.name}
							{#if /\.m4a$/i.test(entry.name)}
								<em class="err">ne se lit pas : à convertir en WAV, FLAC ou MP3</em>
							{/if}
						</button>
					{/if}
					<span class="actions">
						<button type="button" title="Renommer" onclick={() => rename(entry)}>✏️</button>
						<button type="button" title="Supprimer" onclick={() => remove(entry)}>🗑</button>
					</span>
				</div>
			{/each}
			{#if listing && shown.length === 0}
				<p class="empty">{filter ? 'Aucun résultat.' : 'Dossier vide.'}</p>
			{/if}
		</div>
		<footer>
			Clic sur un fichier pour le choisir · glisser depuis l'ordinateur pour importer · glisser une
			ligne sur un dossier pour la déplacer
		</footer>
	</div>
</dialog>

<style>
	.file-field {
		display: flex;
		gap: 6px;
	}
	.file-field input {
		flex: 1;
		min-width: 0; /* sinon il garde sa largeur d'origine et pousse le bouton hors du panneau */
	}
	.file-field button {
		padding: 8px 10px;
		border-radius: 7px;
		border: 1px solid var(--border-visible);
		background: var(--surface-2);
		color: var(--text-primary);
		font-size: 12px;
		white-space: nowrap;
	}
	dialog {
		width: min(560px, 92vw);
		padding: 0;
		border: 1px solid var(--border-visible);
		border-radius: 10px;
		background: var(--surface-2);
		color: var(--text-primary);
	}
	dialog::backdrop {
		background: rgb(0 0 0 / 0.5);
	}
	.box {
		display: flex;
		flex-direction: column;
		height: min(560px, 80vh);
		outline: 2px dashed transparent;
		outline-offset: -6px;
	}
	.box.dragging {
		outline-color: var(--accent);
	}
	header,
	.tools {
		display: flex;
		gap: 8px;
		align-items: center;
		padding: 10px 12px;
	}
	header {
		justify-content: space-between;
		border-bottom: 1px solid var(--border-subtle);
		font-size: 13px;
		color: var(--text-hint);
	}
	.crumbs button,
	.close {
		border: none;
		background: transparent;
		color: var(--text-primary);
		font-size: 13px;
		padding: 2px 4px;
		border-radius: 4px;
	}
	.crumbs button:hover,
	.close:hover {
		background: var(--surface-3);
	}
	.tools input[type='search'] {
		flex: 1;
		padding: 8px 10px;
	}
	.tools button {
		padding: 8px 10px;
		border-radius: 7px;
		border: 1px solid var(--border-visible);
		background: var(--surface-3);
		color: var(--text-primary);
		font-size: 12px;
		white-space: nowrap;
	}
	.list {
		flex: 1;
		overflow: auto;
		padding: 0 8px;
	}
	.row {
		display: flex;
		align-items: center;
		border-radius: 5px;
	}
	.row:hover {
		background: var(--surface-3);
	}
	.row .entry {
		flex: 1;
		min-width: 0;
	}
	.actions {
		display: none;
		gap: 2px;
		padding-right: 4px;
	}
	.row:hover .actions {
		display: flex;
	}
	.actions button {
		border: none;
		background: transparent;
		font-size: 13px;
		padding: 4px 6px;
		border-radius: 4px;
	}
	.actions button:hover {
		background: var(--surface-2);
	}
	.entry {
		display: block;
		width: 100%;
		text-align: left;
		padding: 9px 10px;
		border-radius: 5px;
		border: none;
		background: transparent;
		color: var(--text-primary);
		font-size: 13px;
	}
	.entry:hover {
		background: var(--surface-3);
	}
	.entry.current {
		color: var(--accent);
		font-weight: 600;
	}
	footer {
		padding: 8px 12px;
		font-size: 11px;
		color: var(--text-hint);
		border-top: 1px solid var(--border-subtle);
	}
	.empty,
	.err {
		font-size: 12px;
		color: var(--text-hint);
		padding: 8px 12px;
	}
	.err {
		color: var(--red);
	}
</style>

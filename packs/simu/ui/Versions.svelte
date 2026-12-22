<script lang="ts">
	// « Versions » : garder l'état du spectacle sous un nom, le renommer, y revenir ; et
	// importer un spectacle (qui remplace celui-ci, gardé d'abord en version). Même fenêtre que
	// les versions d'une vue.
	import { simuApi, type Version } from '../api';
	import type { Editor } from './editor.svelte';
	import { openShowFile } from './exports';

	let { ed }: { ed: Editor } = $props();

	let dialog = $state<HTMLDialogElement>();
	let file = $state<HTMLInputElement>();
	let versions = $state<Version[]>([]);
	let name = $state('');
	let error = $state('');
	/** La version dont le nom est en cours de saisie (son id), et ce nom. */
	let renaming = $state('');
	let newName = $state('');

	export async function open() {
		error = '';
		dialog?.showModal();
		await refresh();
	}

	async function run(f: () => Promise<void>) {
		error = '';
		try {
			await f();
		} catch (e) {
			error = e instanceof SyntaxError ? 'Ce fichier n’est pas du JSON.' : (e as Error).message;
		}
	}

	const refresh = () => run(async () => void (versions = await simuApi.versions(ed.pid)));

	const keep = () =>
		run(async () => {
			await ed.flush();
			await simuApi.createVersion(ed.pid, name.trim());
			name = '';
			versions = await simuApi.versions(ed.pid);
		});

	const rename = (v: Version) =>
		run(async () => {
			if (renaming !== v.id) return; // Entrée puis la perte du focus : un seul envoi
			renaming = '';
			if (newName.trim() !== v.nom)
				v.nom = (await simuApi.renameVersion(ed.pid, v.id, newName)).nom;
		});

	const restore = (v: Version) =>
		run(async () => {
			await ed.flush();
			ed.replace(await simuApi.restoreVersion(ed.pid, v.id));
			dialog?.close();
		});

	/** Un fichier importé remplace le spectacle, gardé d'abord en version (et Annuler le rend). */
	const importFile = () =>
		run(async () => {
			const f = file!.files?.[0];
			file!.value = '';
			if (!f) return;
			const p = await openShowFile(ed.pid, JSON.parse(await f.text()));
			await ed.flush();
			await simuApi.createVersion(ed.pid, 'avant import');
			ed.replace(p);
			dialog?.close();
		});

	const when = (iso: string) =>
		new Date(iso).toLocaleString('fr-FR', { dateStyle: 'short', timeStyle: 'short' });
</script>

<dialog
	bind:this={dialog}
	class="versions"
	onclick={(e) => {
		if (e.target === dialog) dialog?.close();
	}}
>
	<div class="head">
		<h3>Versions</h3>
		<button class="icon-btn" aria-label="Fermer" onclick={() => dialog?.close()}>×</button>
	</div>
	<form
		class="save"
		onsubmit={(e) => {
			e.preventDefault();
			keep();
		}}
	>
		<input type="text" placeholder="Nom" bind:value={name} maxlength="120" />
		<button class="btn btn-primary">Garder cette version</button>
	</form>
	{#if error}<p class="err" role="alert">{error}</p>{/if}
	<ul>
		{#each versions as v (v.id)}
			<li>
				<div class="info">
					{#if renaming === v.id}
						<input
							type="text"
							aria-label="Nom de la version"
							{@attach (n) => n.select()}
							bind:value={newName}
							onblur={() => rename(v)}
							onkeydown={(e) => {
								if (e.key === 'Enter') rename(v);
								if (e.key === 'Escape') renaming = '';
							}}
						/>
					{:else}
						<span class="vn">{v.nom || '—'}</span>
					{/if}
					<span class="hint">{when(v.date)}</span>
					{#each v.rendus as r (r)}
						<a href={simuApi.renderUrl(ed.pid, r)} target="_blank" rel="noopener"
							>{r.replace(/^\S+ /, '')}</a
						>
					{/each}
				</div>
				<button
					class="btn btn-secondary"
					onclick={() => {
						newName = v.nom;
						renaming = v.id;
					}}>Renommer</button
				>
				<button class="btn btn-secondary" onclick={() => restore(v)}>Revenir</button>
			</li>
		{/each}
	</ul>
	<div class="foot">
		<button class="btn btn-secondary" onclick={() => file?.click()}>Importer un spectacle…</button>
	</div>
	<input
		bind:this={file}
		type="file"
		accept=".json,application/json"
		hidden
		onchange={importFile}
	/>
</dialog>

<style>
	.versions {
		width: min(560px, 92vw);
		padding: 20px;
		border: 1px solid var(--border-subtle);
		border-radius: 12px;
		background: var(--surface-1);
		color: var(--text-primary);
	}
	.versions::backdrop {
		background: rgba(0, 0, 0, 0.6);
	}
	.head {
		display: flex;
		align-items: center;
		justify-content: space-between;
		margin-bottom: 12px;
	}
	h3 {
		margin: 0;
		font-size: 15px;
	}
	.icon-btn {
		background: none;
		border: none;
		color: var(--text-secondary);
		font-size: 18px;
		cursor: pointer;
	}
	.save {
		display: flex;
		gap: 8px;
		margin-bottom: 12px;
	}
	.save input {
		flex: 1;
	}
	ul {
		list-style: none;
		margin: 0;
		padding: 0;
		max-height: 50vh;
		overflow: auto;
	}
	li {
		display: flex;
		align-items: center;
		gap: 8px;
		padding: 8px 0;
		border-top: 1px solid var(--border-subtle);
	}
	.info {
		flex: 1;
		min-width: 0;
		display: flex;
		flex-direction: column;
		gap: 2px;
	}
	.vn {
		font-size: 13px;
	}
	.hint {
		font-size: 12px;
		color: var(--text-hint);
	}
	.info a {
		font-size: 12px;
		color: var(--accent-hover);
	}
	li .btn {
		padding: 4px 10px;
		font-size: 12px;
	}
	.foot {
		margin-top: 14px;
	}
	.err {
		font-size: 12px;
		color: var(--red);
	}
</style>

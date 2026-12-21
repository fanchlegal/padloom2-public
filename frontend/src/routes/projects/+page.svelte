<script lang="ts">
	import { api } from '$lib/api';
	import { ALWAYS_VISIBLE, packVisibility } from '$lib/pack-visibility.svelte';
	import { packLabel, packOrder } from '$lib/packs/components';
	import { navPages } from '$lib/pages/registry';
	import { projectStore } from '$lib/project-store.svelte';
	import type {
		BlockOffer,
		BlockLibraryMeta,
		EntityKind,
		PortIssue,
		Project,
		ProjectImportResult
	} from '$lib/types';
	import { WIDGET_LIST } from '$lib/widgets/registry';

	let projects = $state<Project[]>([]);
	let error = $state<string | null>(null);
	let creating = $state(false);
	let newName = $state('');
	let editingId = $state<number | null>(null);
	let editName = $state('');
	let fileInput = $state<HTMLInputElement>();
	let busy = $state(false);
	let exportWarnings = $state<{ name: string; warnings: string[] } | null>(null);
	let imported = $state<ProjectImportResult | null>(null);
	// Port choisi par périphérique (préréglé sur le plus proche) et périphériques déjà corrigés.
	let portChoice = $state<Record<number, string>>({});
	let portFixed = $state<Set<number>>(new Set());
	let blocksInstalled = $state<Set<string>>(new Set());

	// --- packs visibles par projet -------------------------------------------------------
	let packsDialog = $state<HTMLDialogElement>();
	let packsFor = $state<number | null>(null);
	let packsHidden = $state<string[]>([]);
	let packsBusy = $state(false);
	let packsError = $state<string | null>(null);
	let libraryBlocks = $state<BlockLibraryMeta[]>([]);
	let entityKinds = $state<EntityKind[]>([]);

	/** Ce que chaque pack apporte, pour que décocher se fasse en connaissance de cause. */
	const packRows = $derived(
		packOrder().map((pack) => {
			const blocks = libraryBlocks.filter((b) => (b.pack ?? 'base') === pack).length;
			const widgets = WIDGET_LIST.filter((w) => w.pack === pack).length;
			// Ce qui disparaît du menu « Déclarer » : les pages du pack, plus ses types d'objets
			// qui en déclarent une. C'est la partie la plus visible du masquage.
			const entries =
				navPages().filter((p) => p.pack === pack).length +
				entityKinds.filter((k) => k.pack === pack && k.editable && k.page).length;
			const parts = [
				blocks ? `${blocks} bloc${blocks > 1 ? 's' : ''}` : null,
				widgets ? `${widgets} widget${widgets > 1 ? 's' : ''}` : null,
				entries ? `${entries} entrée${entries > 1 ? 's' : ''} de menu` : null
			].filter(Boolean);
			return {
				pack,
				label: packLabel(pack),
				summary: parts.join(' · '),
				visible: !packsHidden.includes(pack)
			};
		})
	);

	async function openPacks(projectId: number) {
		packsFor = projectId;
		packsError = null;
		try {
			if (libraryBlocks.length === 0) libraryBlocks = (await api.listBlockLibrary()).blocks;
			if (entityKinds.length === 0) entityKinds = await api.listEntityKinds();
			const rows = await api.listEntities<{ id: number; hidden?: string[] }>(
				'pack_visibility',
				projectId
			);
			packsHidden = rows[0]?.hidden ?? [];
		} catch (e) {
			packsError = (e as Error).message;
			packsHidden = [];
		}
		packsDialog?.showModal();
	}

	async function togglePack(pack: string) {
		if (packsFor === null || pack === ALWAYS_VISIBLE) return;
		const next = packsHidden.includes(pack)
			? packsHidden.filter((p) => p !== pack)
			: [...packsHidden, pack];
		packsBusy = true;
		packsError = null;
		try {
			// Le projet affiché n'est pas forcément le projet actif : on écrit toujours, et on ne
			// rafraîchit l'interface que si c'est bien celui qu'on est en train d'utiliser.
			if (packsFor === projectStore.currentProjectId) {
				await packVisibility.setHidden(packsFor, next);
			} else {
				await writeHiddenFor(packsFor, next);
			}
			packsHidden = next;
		} catch (e) {
			packsError = (e as Error).message;
		} finally {
			packsBusy = false;
		}
	}

	/** Écrit le réglage d'un projet qui n'est pas l'actif — sans toucher au store en mémoire. */
	async function writeHiddenFor(projectId: number, hidden: string[]) {
		const rows = await api.listEntities<{ id: number }>('pack_visibility', projectId);
		if (rows[0]) {
			await api.updateEntity('pack_visibility', rows[0].id, { data: { hidden } });
		} else {
			await api.createEntity('pack_visibility', {
				name: 'packs',
				project_id: projectId,
				data: { hidden }
			});
		}
	}

	async function refresh() {
		try {
			projects = await api.listProjects();
		} catch (e) {
			error = (e as Error).message;
		}
	}
	refresh();

	async function handleCreate() {
		if (!newName.trim()) return;
		try {
			await api.createProject({ name: newName.trim() });
			newName = '';
			creating = false;
			await refresh();
			await projectStore.refreshProjects();
		} catch (e) {
			error = (e as Error).message;
		}
	}

	async function handleRename(id: number) {
		if (!editName.trim()) return;
		try {
			await api.updateProject(id, { name: editName.trim() });
			editingId = null;
			await refresh();
			await projectStore.refreshProjects();
		} catch (e) {
			error = (e as Error).message;
		}
	}

	async function handleExport(project: Project) {
		busy = true;
		error = null;
		try {
			const { blob, warnings } = await api.exportProject(project.id);
			const url = URL.createObjectURL(blob);
			const link = document.createElement('a');
			link.href = url;
			link.download = `${project.name}.padloom2.zip`;
			link.click();
			URL.revokeObjectURL(url);
			exportWarnings = warnings.length ? { name: project.name, warnings } : null;
		} catch (e) {
			error = (e as Error).message;
		} finally {
			busy = false;
		}
	}

	async function handleImport(file: File | undefined) {
		if (!file) return;
		busy = true;
		error = null;
		imported = null;
		try {
			imported = await api.importProject(file);
			portChoice = Object.fromEntries(imported.ports.map((p) => [p.device_id, p.suggestion ?? '']));
			portFixed = new Set();
			blocksInstalled = new Set();
			await refresh();
			await projectStore.refreshProjects();
		} catch (e) {
			error = (e as Error).message;
		} finally {
			busy = false;
			if (fileInput) fileInput.value = '';
		}
	}

	async function applyPort(issue: PortIssue) {
		const port = portChoice[issue.device_id];
		if (!port) return;
		try {
			await api.updateDevice(issue.device_id, {
				config: { ...issue.config, [issue.config_key]: port }
			});
			portFixed = new Set([...portFixed, issue.device_id]);
		} catch (e) {
			error = (e as Error).message;
		}
	}

	async function installBlocks(offers: BlockOffer[]) {
		for (const offer of offers) {
			if (!offer.source || blocksInstalled.has(offer.kind)) continue;
			try {
				await api.createBlockLibraryEntry({ kind: offer.kind, source: offer.source });
				blocksInstalled = new Set([...blocksInstalled, offer.kind]);
			} catch (e) {
				error = `Bloc « ${offer.kind} » : ${(e as Error).message}`;
				return;
			}
		}
	}

	async function handleDelete(id: number, name: string) {
		if (
			!confirm(
				`Supprimer le projet « ${name} » ? Toutes ses vues, ses périphériques et ses données seront supprimés définitivement.`
			)
		) {
			return;
		}
		try {
			await api.deleteProject(id);
			await refresh();
			await projectStore.refreshProjects();
		} catch (e) {
			error = (e as Error).message;
		}
	}
</script>

<svelte:head>
	<title>Projets — padloom2</title>
</svelte:head>

<div class="page">
	<div class="page-header">
		<div>
			<div class="eyebrow">Installation</div>
			<h1>Projets</h1>
		</div>
		<div class="header-actions">
			<input
				bind:this={fileInput}
				type="file"
				accept=".zip,application/zip"
				hidden
				onchange={(e) => handleImport(e.currentTarget.files?.[0])}
			/>
			<button
				type="button"
				class="btn btn-secondary"
				disabled={busy}
				title="Crée un nouveau projet depuis un fichier exporté sur une autre machine"
				onclick={() => fileInput?.click()}
			>
				Importer un projet
			</button>
			<button type="button" class="btn btn-primary" onclick={() => (creating = true)}>
				<svg width="13" height="13" viewBox="0 0 13 13" fill="none"
					><path
						d="M6.5 1.5V11.5M1.5 6.5H11.5"
						stroke="currentColor"
						stroke-width="1.6"
						stroke-linecap="round"
					/></svg
				>
				Nouveau projet
			</button>
		</div>
	</div>

	{#if error}
		<div class="banner error">
			<svg width="15" height="15" viewBox="0 0 15 15" fill="none"
				><path
					d="M7.5 1.5L14 13H1L7.5 1.5Z"
					stroke="currentColor"
					stroke-width="1.3"
					stroke-linejoin="round"
				/><path
					d="M7.5 6V9"
					stroke="currentColor"
					stroke-width="1.3"
					stroke-linecap="round"
				/><circle cx="7.5" cy="11" r="0.7" fill="currentColor" /></svg
			>
			<span>{error}</span>
		</div>
	{/if}

	{#if imported}
		<div class="banner warn">
			<span>
				Projet « {imported.name} » importé ({Object.entries(imported.counts)
					.map(([k, n]) => `${n} ${k}`)
					.join(', ')}).
				{#if imported.ports.length}
					<div class="ports">
						Ces périphériques ont un port introuvable sur cette machine :
						{#each imported.ports as issue (issue.device_id)}
							<div class="port-row">
								<span>
									{issue.device_name} — « {issue.missing} »
								</span>
								{#if portFixed.has(issue.device_id)}
									<span class="fixed">✓ port remplacé</span>
								{:else}
									<select bind:value={portChoice[issue.device_id]}>
										<option value="">— choisir un port —</option>
										{#each issue.candidates as candidate (candidate)}
											<option value={candidate}>{candidate}</option>
										{/each}
									</select>
									<button
										type="button"
										class="btn btn-secondary"
										disabled={!portChoice[issue.device_id]}
										onclick={() => applyPort(issue)}>Remplacer</button
									>
								{/if}
							</div>
						{/each}
					</div>
				{/if}
				{#if imported.blocks.some((b) => b.status === 'missing')}
					{@const missing = imported.blocks.filter((b) => b.status === 'missing')}
					<div class="ports">
						Ce projet utilise {missing.length} bloc(s) perso absent(s) de cette machine. Ce sont des fichiers
						<strong>Python exécutés par le serveur</strong>
						: relis-les et n'installe que des blocs dont tu connais l'origine.
						{#each missing as offer (offer.kind)}
							<details>
								<summary>
									{offer.kind}
									{#if blocksInstalled.has(offer.kind)}<span class="fixed">✓ installé</span>{/if}
								</summary>
								<pre>{offer.source}</pre>
							</details>
						{/each}
						<button
							type="button"
							class="btn btn-secondary"
							disabled={missing.every((b) => blocksInstalled.has(b.kind))}
							onclick={() => installBlocks(missing)}
						>
							Installer {missing.length > 1 ? 'ces blocs' : 'ce bloc'}
						</button>
					</div>
				{/if}
				{#if imported.warnings.length}
					À vérifier :
					<ul>
						{#each imported.warnings as w (w)}<li>{w}</li>{/each}
					</ul>
				{/if}
			</span>
			<button type="button" class="btn btn-secondary" onclick={() => (imported = null)}
				>Fermer</button
			>
		</div>
	{/if}

	{#if exportWarnings}
		<div class="banner warn">
			<span>
				Export de « {exportWarnings.name} » téléchargé, mais :
				<ul>
					{#each exportWarnings.warnings as w (w)}<li>{w}</li>{/each}
				</ul>
			</span>
			<button type="button" class="btn btn-secondary" onclick={() => (exportWarnings = null)}
				>Fermer</button
			>
		</div>
	{/if}

	{#if creating}
		<form class="create-row" onsubmit={(e) => (e.preventDefault(), handleCreate())}>
			<input
				type="text"
				placeholder="Nom du projet"
				value={newName}
				oninput={(e) => (newName = e.currentTarget.value)}
			/>
			<button type="submit" class="btn btn-primary">Créer</button>
			<button type="button" class="btn btn-secondary" onclick={() => (creating = false)}
				>Annuler</button
			>
		</form>
	{/if}

	<div class="grid">
		{#each projects as project (project.id)}
			<div class="card">
				{#if editingId === project.id}
					<input
						type="text"
						value={editName}
						oninput={(e) => (editName = e.currentTarget.value)}
						onkeydown={(e) => e.key === 'Enter' && handleRename(project.id)}
					/>
					<div class="actions">
						<button
							type="button"
							class="btn btn-secondary"
							onclick={() => handleRename(project.id)}
						>
							Enregistrer
						</button>
						<button type="button" class="btn btn-secondary" onclick={() => (editingId = null)}>
							Annuler
						</button>
					</div>
				{:else}
					<span class="name">{project.name}</span>
					<div class="actions">
						<button
							type="button"
							class="btn btn-secondary"
							title="Choisir les packs que l'interface montre pour ce projet"
							onclick={() => openPacks(project.id)}
						>
							Packs
						</button>
						<button
							type="button"
							class="btn btn-secondary"
							onclick={() => {
								editingId = project.id;
								editName = project.name;
							}}
						>
							Renommer
						</button>
						<button
							type="button"
							class="btn btn-secondary"
							disabled={busy}
							title="Télécharge le projet (vues, périphériques, données des packs et fichiers) pour l'importer sur une autre machine"
							onclick={() => handleExport(project)}
						>
							Exporter
						</button>
						<button
							type="button"
							class="btn btn-danger"
							onclick={() => handleDelete(project.id, project.name)}
						>
							Supprimer
						</button>
					</div>
				{/if}
			</div>
		{/each}
	</div>
	<!-- Un `<dialog>` natif : la carte de projet est trop étroite pour une liste de cases, et
	     le réglage se prend rarement. -->
	<dialog bind:this={packsDialog} onclose={() => (packsFor = null)}>
		<h2>Packs visibles</h2>
		<p class="dialog-hint">
			Décocher un pack le retire des menus et des palettes de ce projet. <strong
				>Ça n'éteint rien</strong
			> : ses blocs continuent de tourner et ses widgets de s'afficher dans les vues existantes.
		</p>
		{#each packRows as row (row.pack)}
			<label class="pack-row" class:locked={row.pack === ALWAYS_VISIBLE}>
				<input
					type="checkbox"
					checked={row.visible}
					disabled={row.pack === ALWAYS_VISIBLE || packsBusy}
					onchange={() => togglePack(row.pack)}
				/>
				<span class="pack-label">{row.label}</span>
				<span class="pack-count">{row.summary}</span>
			</label>
		{/each}
		{#if packsError}<p class="error">{packsError}</p>{/if}
		<div class="actions">
			<button type="button" class="btn btn-secondary" onclick={() => packsDialog?.close()}>
				Fermer
			</button>
		</div>
	</dialog>
</div>

<style>
	.ports {
		margin: 8px 0;
	}
	.port-row {
		display: flex;
		align-items: center;
		gap: 8px;
		flex-wrap: wrap;
		margin-top: 6px;
	}
	.ports pre {
		max-height: 240px;
		overflow: auto;
		font-size: 12px;
	}
	.fixed {
		color: var(--green);
	}
	.grid {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
		gap: 12px;
		margin-bottom: 16px;
	}
	.card {
		border-radius: 11px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-1);
		padding: 12px;
		display: flex;
		flex-direction: column;
		gap: 8px;
	}
	.name {
		font-size: 13px;
		font-weight: 600;
	}
	.card input {
		padding: 6px 8px;
		border-radius: 6px;
		background: var(--surface-2);
		border: 1px solid var(--border-visible);
		color: var(--text-primary);
		font-size: 13px;
	}
	.actions {
		display: flex;
		flex-wrap: wrap;
		gap: 8px;
	}
	.actions .btn {
		/* `flex: 1` seul rognait « Supprimer » sur une carte étroite : la base est la largeur du
		   texte, et la ligne passe à la suivante plutôt que de couper un mot (ERGO-01 point 4). */
		flex: 1 1 auto;
		justify-content: center;
		white-space: nowrap;
	}
	dialog {
		border: 1px solid var(--border-visible);
		border-radius: 12px;
		background: var(--surface-1);
		color: var(--text-primary);
		padding: 18px;
		min-width: 340px;
		max-width: 440px;
	}
	dialog::backdrop {
		background: rgba(0, 0, 0, 0.5);
	}
	dialog h2 {
		font-size: 14px;
		margin: 0 0 6px;
	}
	.dialog-hint {
		font-size: 11.5px;
		color: var(--text-hint);
		line-height: 1.5;
		margin: 0 0 12px;
	}
	.pack-row {
		display: flex;
		align-items: center;
		gap: 9px;
		padding: 7px 8px;
		border-radius: 7px;
	}
	.pack-row:hover {
		background: var(--surface-2);
	}
	.pack-row.locked {
		opacity: 0.6;
	}
	.pack-label {
		font-size: 13px;
	}
	.pack-count {
		margin-left: auto;
		font-size: 11px;
		color: var(--text-hint);
	}
	dialog .actions {
		margin-top: 14px;
	}
	.create-row {
		display: flex;
		gap: 8px;
		max-width: 440px;
		margin-bottom: 16px;
	}
	.create-row input {
		flex: 1;
		padding: 9px 12px;
		border-radius: 8px;
		background: var(--surface-2);
		border: 1px solid var(--border-visible);
		color: var(--text-primary);
		font-size: 13px;
	}
</style>

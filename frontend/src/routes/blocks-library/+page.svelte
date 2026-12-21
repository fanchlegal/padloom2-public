<script lang="ts">
	import { packLabel, packOrder } from '$lib/packs/components';
	import { packVisibility } from '$lib/pack-visibility.svelte';
	import { api } from '$lib/api';
	import type { BlockLibraryMeta } from '$lib/types';
	import CodeEditor from '$lib/components/CodeEditor.svelte';

	const STARTER_SOURCE = `BLOCK = {
    "kind": "mon_bloc",
    "label": "Mon bloc",
    "category": "Perso",
    "fields": [
        {"key": "message", "label": "Message", "type": "text", "default": ""}
    ],
    "outputs": ["default"],
}


async def run(ctx, config, pl):
    # La façade pl : voir /aide?doc=pl (les packs installés y ajoutent leurs namespaces)
    ctx["message"] = config.get("message")
    return "default"
`;

	// Rangé par pack, comme la palette du canvas (ERGO-01 point 2) : les catégories héritées
	// mettaient 23 blocs sur 36 dans « Sortie ». Le noyau n'écrit aucun nom de famille — c'est
	// le `meta.ts` de chaque pack qui le donne.

	let sidebarOpen = $state(true);
	let blocks = $state<BlockLibraryMeta[]>([]);
	let fileErrors = $state<Record<string, string>>({});
	let selectedKind = $state<string | null>(null);
	let search = $state('');
	let source = $state('');
	let creating = $state(false);
	let newKind = $state('');
	let newPack = $state('base');
	// Le "kind" tel qu'il apparaît actuellement dans `source` — permet de le
	// remplacer dans le code à chaque frappe du champ "Nom du bloc", pour ne
	// pas avoir à éditer les deux séparément (source de confusion sinon : le
	// nom du fichier doit correspondre exactement à BLOCK['kind']).
	let templateKind = $state('mon_bloc');
	let error = $state<string | null>(null);
	let saving = $state(false);

	const selectedReadonly = $derived(
		!creating && !!blocks.find((b) => b.kind === selectedKind)?.readonly
	);
	const query = $derived(search.trim().toLowerCase());
	const filteredBlocks = $derived(
		query
			? blocks.filter(
					(b) => b.label.toLowerCase().includes(query) || b.kind.toLowerCase().includes(query)
				)
			: blocks
	);
	const sections = $derived.by(() => {
		const byPack = new Map<string, BlockLibraryMeta[]>();
		for (const block of filteredBlocks) {
			const key = block.pack ?? 'base';
			byPack.set(key, [...(byPack.get(key) ?? []), block]);
		}
		const named = packOrder().filter((p) => packVisibility.shows(p));
		const unnamed = [...byPack.keys()]
			.filter((k) => !named.includes(k) && packVisibility.shows(k))
			.sort();
		return [...named, ...unnamed]
			.filter((pack) => byPack.get(pack)?.length)
			.map((pack) => ({ pack, label: packLabel(pack), items: byPack.get(pack)! }));
	});

	async function refresh() {
		try {
			const catalog = await api.listBlockLibrary();
			blocks = catalog.blocks;
			fileErrors = catalog.errors;
		} catch (e) {
			error = (e as Error).message;
		}
	}
	refresh();

	async function reload() {
		error = null;
		try {
			const catalog = await api.reloadBlockLibrary();
			blocks = catalog.blocks;
			fileErrors = catalog.errors;
		} catch (e) {
			error = (e as Error).message;
		}
	}

	async function select(kind: string) {
		error = null;
		creating = false;
		selectedKind = kind;
		try {
			const entry = await api.getBlockLibraryEntry(kind);
			source = entry.source;
		} catch (e) {
			error = (e as Error).message;
		}
	}

	function startCreate(prefillSource?: string, prefillKind = 'mon_bloc') {
		error = null;
		selectedKind = null;
		creating = true;
		newKind = '';
		templateKind = prefillKind;
		source = prefillSource ?? STARTER_SOURCE;
	}

	function duplicate(block: BlockLibraryMeta) {
		select(block.kind).then(() => {
			const copyKind = `${block.kind}_copie`;
			startCreate(source.replace(`"kind": "${block.kind}"`, `"kind": "${copyKind}"`), copyKind);
			newKind = copyKind;
		});
	}

	async function personalize(kind: string) {
		error = null;
		try {
			const copy = await api.personalizeBlockLibraryEntry(kind);
			await refresh();
			if (copy.meta) await select(copy.meta.kind);
		} catch (e) {
			error = (e as Error).message;
		}
	}

	function handleNewKindInput(value: string) {
		source = source.replace(`"kind": "${templateKind}"`, `"kind": "${value}"`);
		templateKind = value;
		newKind = value;
	}

	async function save() {
		error = null;
		saving = true;
		try {
			if (creating) {
				await api.createBlockLibraryEntry({ kind: newKind.trim(), source, pack: newPack });
				creating = false;
				await refresh();
				await select(newKind.trim());
			} else if (selectedKind) {
				await api.updateBlockLibraryEntry(selectedKind, source);
				await refresh();
			}
		} catch (e) {
			error = (e as Error).message;
		} finally {
			saving = false;
		}
	}

	async function move(kind: string, pack: string) {
		error = null;
		try {
			await api.moveBlockLibraryEntry(kind, pack);
			await refresh();
		} catch (e) {
			error = (e as Error).message;
		}
	}

	async function remove(kind: string) {
		error = null;
		try {
			await api.deleteBlockLibraryEntry(kind);
			if (selectedKind === kind) {
				selectedKind = null;
				source = '';
			}
			await refresh();
		} catch (e) {
			error = (e as Error).message;
		}
	}
</script>

<svelte:head>
	<title>Blocs — padloom2</title>
</svelte:head>

<div class="page">
	<div class="page-header">
		<div class="title-row">
			<button
				type="button"
				class="toggle-sidebar"
				onclick={() => (sidebarOpen = !sidebarOpen)}
				title={sidebarOpen ? 'Masquer la liste' : 'Afficher la liste'}
			>
				<svg width="15" height="15" viewBox="0 0 15 15" fill="none"
					><path
						d="M1.5 4H13.5M1.5 7.5H13.5M1.5 11H13.5"
						stroke="currentColor"
						stroke-width="1.4"
						stroke-linecap="round"
					/></svg
				>
			</button>
			<div>
				<div class="eyebrow">Construire</div>
				<h1>Blocs</h1>
			</div>
		</div>
		<div class="header-actions">
			<button type="button" class="btn btn-secondary" onclick={reload}>Recharger</button>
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

	{#if Object.keys(fileErrors).length > 0}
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
			<div>
				{#each Object.entries(fileErrors) as [file, message] (file)}
					<p><strong>{file}</strong> : {message}</p>
				{/each}
			</div>
		</div>
	{/if}

	<div class="layout">
		{#if sidebarOpen}
			<div class="list">
				<div class="search-field">
					<svg width="14" height="14" viewBox="0 0 14 14" fill="none"
						><circle cx="6" cy="6" r="4.4" stroke="currentColor" stroke-width="1.3" /><path
							d="M12 12L9.5 9.5"
							stroke="currentColor"
							stroke-width="1.3"
							stroke-linecap="round"
						/></svg
					>
					<input type="text" placeholder="Rechercher un bloc…" bind:value={search} />
				</div>
				{#each sections as section (section.pack)}
					{@const items = section.items}
					<details open={query.length > 0}>
						<summary>{section.label} <span class="count">{items.length}</span></summary>
						{#each items as block (block.kind)}
							<div class="item" class:selected={selectedKind === block.kind}>
								<button type="button" class="item-main" onclick={() => select(block.kind)}>
									<span class="label">{block.label}</span>
									<span class="meta">{block.kind} · {block.source_file}</span>
								</button>
								<div class="item-actions">
									{#if block.readonly}
										<button
											type="button"
											class="btn btn-secondary"
											onclick={() => personalize(block.kind)}
										>
											Personnaliser
										</button>
									{:else}
										<button
											type="button"
											class="btn btn-secondary"
											onclick={() => duplicate(block)}
										>
											Dupliquer
										</button>
										<button type="button" class="btn btn-danger" onclick={() => remove(block.kind)}>
											Suppr.
										</button>
									{/if}
								</div>
							</div>
						{/each}
					</details>
				{/each}
				{#if blocks.length === 0}
					<p class="empty-hint">Aucun bloc pour l'instant.</p>
				{:else if filteredBlocks.length === 0}
					<p class="empty-hint">Aucun résultat pour « {search} ».</p>
				{/if}
				<button type="button" class="btn btn-primary add" onclick={() => startCreate()}>
					<svg width="13" height="13" viewBox="0 0 13 13" fill="none"
						><path
							d="M6.5 1.5V11.5M1.5 6.5H11.5"
							stroke="currentColor"
							stroke-width="1.6"
							stroke-linecap="round"
						/></svg
					>
					Nouveau bloc
				</button>
			</div>
		{/if}

		<div class="editor">
			{#if creating}
				<label class="kind-field">
					<span>Nom du bloc (kind)</span>
					<input
						type="text"
						value={newKind}
						oninput={(e) => handleNewKindInput(e.currentTarget.value)}
						placeholder="mon_bloc"
					/>
				</label>
				<label class="kind-field">
					<span>Pack</span>
					<select bind:value={newPack}>
						{#each packOrder() as p (p)}
							<option value={p}>{packLabel(p)}</option>
						{/each}
					</select>
				</label>
			{/if}
			{#if selectedReadonly}
				<p class="hint">
					Bloc fourni par un pack : il ne se modifie pas. <strong>Personnaliser</strong> en fait une copie
					à toi, que tu peux changer ; l'original reste tel quel.
				</p>
			{:else if selectedKind && !creating}
				{@const current = blocks.find((b) => b.kind === selectedKind)?.pack ?? 'base'}
				<label class="kind-field">
					<span>Pack</span>
					<select value={current} onchange={(e) => move(selectedKind!, e.currentTarget.value)}>
						{#each packOrder() as p (p)}
							<option value={p}>{packLabel(p)}</option>
						{/each}
					</select>
				</label>
			{/if}
			{#if creating || selectedKind}
				{#key selectedReadonly}
					<CodeEditor value={source} onChange={(v) => (source = v)} readonly={selectedReadonly} />
				{/key}
				{#if selectedReadonly}
					<button
						type="button"
						class="btn btn-primary save"
						onclick={() => personalize(selectedKind!)}
					>
						Personnaliser
					</button>
				{:else}
					<button type="button" class="btn btn-primary save" onclick={save} disabled={saving}>
						{saving ? 'Enregistrement…' : 'Enregistrer'}
					</button>
				{/if}
			{:else}
				<p class="hint">Sélectionne un bloc à éditer, ou crées-en un nouveau.</p>
			{/if}
		</div>
	</div>
</div>

<style>
	.title-row {
		display: flex;
		align-items: center;
		gap: 12px;
	}
	.toggle-sidebar {
		background: var(--surface-2);
		border: 1px solid var(--border-visible);
		border-radius: 8px;
		color: var(--text-secondary);
		width: 32px;
		height: 32px;
		display: flex;
		align-items: center;
		justify-content: center;
		cursor: pointer;
	}
	.toggle-sidebar:hover {
		color: var(--text-primary);
		border-color: var(--text-hint);
	}
	.layout {
		display: flex;
		gap: 20px;
		align-items: flex-start;
	}
	.list {
		width: 280px;
		flex-shrink: 0;
		display: flex;
		flex-direction: column;
		gap: 4px;
	}
	.list .search-field {
		width: 100%;
		margin-bottom: 6px;
	}
	details {
		margin-bottom: 4px;
	}
	summary {
		font-size: 11px;
		color: var(--text-secondary);
		padding: 6px 4px;
		cursor: pointer;
		user-select: none;
	}
	.count {
		color: var(--text-hint);
	}
	details .item {
		margin-top: 6px;
	}
	.item {
		border-radius: 9px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-1);
		padding: 8px;
	}
	.item.selected {
		border-color: var(--accent);
	}
	.item-main {
		width: 100%;
		display: flex;
		flex-direction: column;
		gap: 2px;
		background: none;
		border: none;
		text-align: left;
		color: var(--text-primary);
		padding: 4px;
	}
	.item-main .label {
		font-size: 13px;
		font-weight: 600;
	}
	.item-main .meta {
		font-size: 11px;
		color: var(--text-hint);
		font-family: var(--font-mono);
	}
	.item-actions {
		display: flex;
		gap: 6px;
		margin-top: 6px;
	}
	.item-actions .btn {
		flex: 1;
		padding: 5px 8px;
		font-size: 11px;
		justify-content: center;
	}
	.add {
		width: 100%;
		justify-content: center;
	}
	.editor {
		flex: 1;
		min-width: 0;
		display: flex;
		flex-direction: column;
		gap: 10px;
	}
	.kind-field {
		display: flex;
		flex-direction: column;
		gap: 4px;
		font-size: 12px;
		color: var(--text-secondary);
	}
	.kind-field input {
		padding: 8px 10px;
		border-radius: 7px;
		background: var(--surface-2);
		border: 1px solid var(--border-visible);
		color: var(--text-primary);
		font-size: 13px;
	}
	.save {
		align-self: flex-start;
	}
	.hint {
		font-size: 12px;
		color: var(--text-hint);
	}
</style>

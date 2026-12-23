<script lang="ts">
	import { tick } from 'svelte';
	import { beforeNavigate } from '$app/navigation';
	import type { PageProps } from '$lib/pages/registry';
	import { api } from '$lib/api';
	import { invalidateEntities } from '$lib/entities.svelte';
	import { projectStore } from '$lib/project-store.svelte';
	import type { Device } from '$lib/types';
	import { dmxApi } from '../../api';
	import type { Fixture, Scene, SceneEntry } from '../../types';
	import FixtureRow from './FixtureRow.svelte';
	import * as m from './memory';
	import { startPreview, type Feedback } from './preview';

	let {}: PageProps = $props();

	interface Draft {
		/** `null` : pas encore enregistrée. */
		id: number | null;
		name: string;
		values: m.Values;
	}

	let scenes = $state.raw<Scene[]>([]);
	let fixtures = $state.raw<Fixture[]>([]);
	let devices = $state.raw<Device[]>([]);
	let loaded = $state(false);
	let error = $state('');
	let notice = $state('');
	let search = $state('');
	let draft = $state.raw<Draft | null>(null);
	/** Le brouillon tel qu'il a été ouvert, pour savoir ce qui a changé. */
	let opened = $state.raw<Draft | null>(null);
	let hues = $state.raw<m.Hues>({});
	let nameField = $state<HTMLInputElement>();
	let busy = $state(false);

	const project = $derived(projectStore.currentProjectId);
	const dirty = $derived(
		draft !== null &&
			opened !== null &&
			(draft.name !== opened.name || !m.same(draft.values, opened.values))
	);
	const shown = $derived(
		scenes.filter((s) => s.name.toLowerCase().includes(search.trim().toLowerCase()))
	);
	const inside = $derived(draft ? fixtures.filter((f) => m.isIn(f, draft!.values)) : []);
	const outside = $derived(draft ? fixtures.filter((f) => !m.isIn(f, draft!.values)) : []);
	const strays = $derived(draft ? m.strays(draft.values, fixtures) : []);

	/** Les pastilles de la liste : un projecteur par pastille, dans l'ordre du patch. */
	const dots = $derived(
		new Map(
			scenes.map((s) => {
				const values = m.toValues(s.entries);
				return [
					s.id,
					fixtures.filter((f) => m.isIn(f, values)).map((f) => ({ f, ...m.look(f, values) }))
				];
			})
		)
	);
	const MAX_DOTS = 14;

	async function attempt(action: () => Promise<void>) {
		if (busy) return;
		busy = true;
		notice = '';
		try {
			await action();
			error = '';
		} catch (e) {
			error = (e as Error).message;
		} finally {
			busy = false;
		}
	}

	async function refresh(projectId: number) {
		const [allScenes, patch, allDevices] = await Promise.all([
			api.listEntities<Scene>('scene', projectId),
			api.listEntities<Fixture>('fixture', projectId),
			api.listDevices(projectId)
		]);
		if (projectId !== projectStore.currentProjectId) return; // projet changé entre-temps
		scenes = allScenes;
		fixtures = patch;
		devices = allDevices;
		loaded = true;
	}
	async function reload() {
		const projectId = projectStore.currentProjectId;
		if (projectId === null) return;
		try {
			await refresh(projectId);
		} catch (e) {
			error = (e as Error).message;
		}
	}
	$effect(() => {
		void project;
		close(); // une mémoire ouverte n'est pas à l'autre projet
		loaded = false;
		reload();
	});

	function edit(next: Draft | null) {
		draft = opened = next;
		hues = {};
	}
	function close() {
		live = false;
		edit(null);
	}

	const discard = () =>
		!dirty || confirm('Les modifications ne sont pas enregistrées. Les abandonner ?');
	beforeNavigate((navigation) => {
		// Onglet fermé ou rechargé : le navigateur pose lui-même la question.
		if (navigation.type === 'leave' ? dirty : !discard()) navigation.cancel();
	});

	function open(scene: Scene) {
		if (scene.id === draft?.id || !discard()) return;
		notice = '';
		// Relue : un pad a pu l'enregistrer ou la corriger depuis l'ouverture de la page.
		attempt(async () => {
			const { id, name, data } = await api.getEntity('scene', scene.id);
			const entries = ((data as { entries?: SceneEntry[] }).entries ?? []) as SceneEntry[];
			edit({ id, name, values: m.toValues(entries) });
		});
	}

	async function create() {
		if (!discard()) return;
		notice = '';
		edit({ id: null, name: '', values: {} });
		await tick();
		nameField?.focus();
	}

	const change = (values: m.Values) => {
		if (draft) draft = { ...draft, values };
	};

	const save = () =>
		attempt(async () => {
			if (!draft || !opened || project === null) return;
			const name = draft.name.trim();
			if (!name) {
				nameField?.focus();
				throw new Error('Donne un nom à la mémoire.');
			}
			const sent = draft;
			let { id, values } = sent;
			if (id === null) {
				const data = { entries: m.toEntries(values) };
				({ id } = await api.createEntity('scene', { name, project_id: project, data }));
			} else {
				const { data } = await api.getEntity('scene', id);
				const server = m.toValues((data as { entries?: SceneEntry[] }).entries ?? []);
				values = m.merge(opened.values, values, server);
				await api.updateEntity('scene', id, { name, data: { entries: m.toEntries(values) } });
			}
			opened = { id, name, values };
			// Un curseur bougé pendant l'envoi reste à l'écran, et à enregistrer.
			draft = {
				id,
				name: draft.name === sent.name ? name : draft.name,
				values: m.merge(sent.values, draft.values, values)
			};
			invalidateEntities('scene'); // les menus déroulants des blocs voient la nouveauté
			await refresh(project);
			notice = `« ${name} » est enregistrée.`;
		});

	function duplicate() {
		if (!draft || !discard()) return;
		const source = opened!;
		attempt(async () => {
			if (project === null) return;
			const name = `${source.name} (copie)`;
			const data = { entries: m.toEntries(source.values) };
			const { id } = await api.createEntity('scene', { name, project_id: project, data });
			edit({ id, name, values: source.values });
			invalidateEntities('scene');
			await refresh(project);
			await tick();
			nameField?.select();
		});
	}

	function destroy() {
		if (!draft || draft.id === null || project === null) return;
		const { id, name } = draft;
		if (!confirm(`Supprimer « ${name} » ? Les pads qui la rappellent ne feront plus rien.`)) return;
		attempt(async () => {
			await api.deleteEntity('scene', id);
			close();
			invalidateEntities('scene');
			await refresh(project);
		});
	}

	const takeLight = () =>
		attempt(async () => {
			if (!draft || project === null) return;
			const full = Object.keys(draft.values).length > 0;
			if (full && !confirm('Remplacer les réglages de cette mémoire par la lumière en place ?'))
				return;
			hues = {};
			change(m.toValues(await dmxApi.lightInPlace(project)));
		});

	function addAll() {
		if (!draft) return;
		change(outside.reduce((values, f) => m.add(f, values, hues), draft.values));
	}

	const strayName = (key: string) => {
		const [device, channel] = key.split(':');
		const name = devices.find((d) => d.id === Number(device))?.name ?? 'périphérique supprimé';
		return `Canal ${channel} · ${name}`;
	};
	function forget(key: string) {
		const next = { ...draft!.values };
		delete next[key];
		change(next);
	}

	// --- voir sur les projecteurs ---

	let live = $state(false);
	let link = $state<'attente' | 'ok' | 'perdue'>('attente');
	let feedback = $state<Feedback>({ erreur: '', general: 1 });
	let preview = $state.raw<ReturnType<typeof startPreview> | null>(null);

	$effect(() => {
		if (!live) return;
		link = 'attente';
		const started = startPreview(
			(f) => {
				feedback = f;
				link = 'ok';
			},
			() => (link = 'perdue')
		);
		preview = started;
		return () => {
			started.stop();
			preview = null;
		};
	});
	$effect(() => {
		if (preview && draft) preview.show(draft.values);
	});
</script>

<svelte:head>
	<title>Mémoires — padloom2</title>
</svelte:head>

<!-- Un pad du Player a pu enregistrer une mémoire dans un autre onglet. -->
<svelte:window onfocus={reload} />

<div class="page">
	<div class="page-header">
		<div>
			<div class="eyebrow">Déclarer</div>
			<h1>Mémoires</h1>
		</div>
		<div class="header-actions">
			{#if scenes.length > 0}
				<div class="search-field">
					<input
						type="search"
						placeholder="Rechercher…"
						aria-label="Rechercher une mémoire"
						bind:value={search}
					/>
				</div>
			{/if}
			<button type="button" class="btn btn-primary" onclick={create}>Nouvelle mémoire</button>
		</div>
	</div>

	{#if error}<div class="banner error" role="alert">{error}</div>{/if}

	{#if loaded && scenes.length === 0 && !draft}
		<p class="intro">
			Une mémoire garde une lumière : l'intensité et la couleur de chaque projecteur. Un pad la
			rappelle ensuite, d'un coup ou en fondu.
		</p>
	{/if}

	<div class="columns">
		{#if scenes.length > 0}
			<ul class="list" aria-label="Mémoires du projet">
				{#each shown as scene (scene.id)}
					{@const row = dots.get(scene.id) ?? []}
					<li>
						<button
							type="button"
							class:current={scene.id === draft?.id}
							aria-current={scene.id === draft?.id}
							onclick={() => open(scene)}
						>
							<span class="title">{scene.name}</span>
							<span class="dots">
								{#each row.slice(0, MAX_DOTS) as { f, hue, level } (f.id)}
									<span title={f.name} style:--hue={hue} style:--level="{level * 100}%"></span>
								{/each}
								{#if row.length > MAX_DOTS}+{row.length - MAX_DOTS}{/if}
								{#if scene.entries.length === 0}Vide{/if}
							</span>
						</button>
					</li>
				{:else}
					<li class="empty-hint">Aucune mémoire pour « {search} ».</li>
				{/each}
			</ul>
		{/if}

		{#if draft}
			<form
				class="editor"
				onsubmit={(e) => {
					e.preventDefault();
					save();
				}}
			>
				<div class="top">
					<input
						type="text"
						class="name"
						aria-label="Nom de la mémoire"
						placeholder="Nom, par exemple Quai la nuit"
						bind:this={nameField}
						value={draft.name}
						oninput={(e) => (draft = { ...draft!, name: e.currentTarget.value })}
					/>
					{#if draft.id !== null}
						<button type="button" class="btn btn-secondary" disabled={busy} onclick={duplicate}
							>Dupliquer</button
						>
						<button type="button" class="btn btn-danger" disabled={busy} onclick={destroy}
							>Supprimer</button
						>
					{/if}
				</div>

				<label class="live">
					<input type="checkbox" bind:checked={live} />
					Voir sur les projecteurs pendant que je règle
				</label>
				{#if live}
					{#if link === 'perdue'}
						<div class="banner error" role="alert">
							Liaison perdue avec padloom2 : les projecteurs ne suivent plus.
						</div>
					{:else if feedback.erreur}
						<div class="banner error" role="alert">{feedback.erreur}</div>
					{:else if feedback.general < 1}
						<div class="banner warn" role="status">
							Général à {Math.round(feedback.general * 100)} % : la lumière sort plus bas que tes réglages.
						</div>
					{/if}
					<p class="hint">
						La lumière d'avant revient quand tu décoches, ou quand tu quittes la page.
					</p>
				{/if}

				{#if fixtures.length === 0}
					<p class="hint">
						Aucun projecteur dans ce projet. <a href="/p/fixtures">Déclare-les</a>, puis reviens
						ici.
					</p>
				{:else}
					<div class="section">
						<h2>Réglés par cette mémoire</h2>
						<button type="button" class="btn btn-secondary" disabled={busy} onclick={takeLight}
							>Prendre la lumière en place</button
						>
					</div>
					{#if inside.length > 0}
						<ul class="rows">
							{#each inside as fixture (fixture.id)}
								<FixtureRow {fixture} values={draft.values} {hues} {change} />
							{/each}
						</ul>
					{:else}
						<p class="hint">
							Aucun projecteur pour l'instant. Ajoute-les un par un ci-dessous, ou prends la lumière
							en place.
						</p>
					{/if}
				{/if}

				{#if strays.length > 0}
					<div class="section"><h2>Canaux sans projecteur</h2></div>
					<p class="hint">
						Cette mémoire règle aussi des canaux qui ne sont plus à aucun projecteur du projet. Ils
						sont gardés tels quels.
					</p>
					<ul class="strays">
						{#each strays as key (key)}
							<li>
								<span>{strayName(key)}</span>
								<span>{draft.values[key]}</span>
								<button type="button" class="btn btn-danger" onclick={() => forget(key)}
									>Retirer</button
								>
							</li>
						{/each}
					</ul>
				{/if}

				{#if outside.length > 0}
					<div class="section">
						<h2>Ne changent pas quand on la rappelle</h2>
						<button type="button" class="btn btn-secondary" onclick={addAll}
							>Tout ajouter, éteint</button
						>
					</div>
					<p class="hint">Touche un projecteur pour que cette mémoire le règle.</p>
					<div class="chips">
						{#each outside as f (f.id)}
							<button
								type="button"
								class="btn btn-secondary"
								onclick={() => change(m.add(f, draft!.values, hues))}>+ {f.name}</button
							>
						{/each}
					</div>
				{/if}

				<div class="actions">
					<button
						type="submit"
						class="btn btn-primary"
						disabled={busy || (!dirty && draft.id !== null)}>Enregistrer</button
					>
					<button
						type="button"
						class="btn btn-secondary"
						onclick={() => (dirty && opened!.id !== null ? edit(opened) : discard() && close())}
						>{dirty && draft.id !== null ? 'Annuler les changements' : 'Fermer'}</button
					>
					<span role="status">{dirty ? 'Pas encore enregistré' : notice}</span>
				</div>
			</form>
		{:else if scenes.length > 0}
			<p class="hint pick">Choisis une mémoire pour la régler.</p>
		{/if}
	</div>
</div>

<style>
	.columns {
		display: grid;
		grid-template-columns: 260px minmax(0, 820px);
		gap: 24px;
		align-items: start;
	}
	.list,
	.rows,
	.strays {
		list-style: none;
		margin: 0;
		padding: 0;
	}
	.list {
		position: sticky;
		top: 16px;
		max-height: calc(100vh - 100px);
		overflow-y: auto;
	}
	.editor:first-child {
		grid-column: 1 / -1;
		width: 100%;
		max-width: 820px;
	}
	.list button {
		display: grid;
		gap: 6px;
		width: 100%;
		padding: 10px 12px;
		border: 0;
		border-radius: 10px;
		background: none;
		color: var(--text-primary);
		text-align: left;
		font: inherit;
		font-size: 13.5px;
		cursor: pointer;
	}
	.list button:hover {
		background: var(--surface-1);
	}
	.list button.current {
		background: var(--accent-soft);
	}
	.title {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.dots {
		display: flex;
		flex-wrap: wrap;
		gap: 3px;
		align-items: center;
		min-height: 12px;
		font-size: 11px;
		color: var(--text-hint);
	}
	.dots span {
		width: 12px;
		height: 12px;
		border-radius: 50%;
		border: 1px solid var(--border-visible);
		background: color-mix(in srgb, var(--hue) var(--level), #08070b);
	}
	.editor {
		padding: 18px 20px 0;
		border: 1px solid var(--border-subtle);
		border-radius: 14px;
		background: var(--surface-1);
	}
	.top {
		display: flex;
		flex-wrap: wrap;
		gap: 10px;
	}
	.name {
		flex: 1;
		min-width: 180px;
		padding: 8px 12px;
		border: 1px solid var(--border-visible);
		border-radius: 10px;
		background: var(--surface-2);
		color: var(--text-primary);
		font: inherit;
		font-size: 15px;
	}
	.live {
		display: flex;
		gap: 8px;
		align-items: center;
		width: fit-content;
		margin: 14px 0 8px;
		font-size: 13.5px;
		cursor: pointer;
	}
	.live + .banner {
		margin-bottom: 8px;
	}
	.section {
		display: flex;
		flex-wrap: wrap;
		gap: 10px;
		align-items: center;
		justify-content: space-between;
		margin: 20px 0 8px;
	}
	h2 {
		margin: 0;
		font-size: 14px;
		font-weight: 600;
	}
	.hint,
	.intro {
		max-width: 620px;
		margin: 0 0 10px;
		font-size: 13px;
		line-height: 1.5;
		color: var(--text-secondary);
	}
	.hint a {
		color: var(--accent-hover);
	}
	.pick {
		padding-top: 10px;
	}
	.strays li {
		display: grid;
		grid-template-columns: minmax(0, 1fr) 40px auto;
		gap: 12px;
		align-items: center;
		padding: 6px 0;
		border-top: 1px solid var(--border-subtle);
		font-size: 13px;
	}
	.chips {
		display: flex;
		flex-wrap: wrap;
		gap: 8px;
	}
	/* Toujours sous la main : une vraie mémoire a plus de projecteurs que l'écran n'a de hauteur. */
	.actions {
		position: sticky;
		bottom: 0;
		display: flex;
		flex-wrap: wrap;
		gap: 10px;
		align-items: center;
		margin: 20px -20px 0;
		padding: 12px 20px;
		border-top: 1px solid var(--border-subtle);
		border-radius: 0 0 14px 14px;
		background: var(--surface-1);
		font-size: 12.5px;
		color: var(--text-secondary);
	}
	@media (max-width: 860px) {
		.columns {
			grid-template-columns: minmax(0, 1fr);
		}
		.list {
			position: static;
			max-height: 34vh;
		}
	}
</style>

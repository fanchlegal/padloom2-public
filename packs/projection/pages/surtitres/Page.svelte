<script lang="ts">
	import { beforeNavigate } from '$app/navigation';
	import { api } from '$lib/api';
	import { invalidateEntities } from '$lib/entities.svelte';
	import type { PageProps } from '$lib/pages/registry';
	import { projectStore } from '$lib/project-store.svelte';
	import { projectionApi } from '../../api';
	import Surtitle from '../../ui/Surtitle.svelte';

	let {}: PageProps = $props();

	// Déclarer → Surtitres : les listes du projet. À droite de la saisie, ce que le texte donne, avec
	// les numéros. Le découpage vient du serveur : c'est le même que devant le public.

	const KIND = 'surtitres';
	interface Row {
		id: number;
		name: string;
		nombre: number;
	}
	interface Draft {
		id: number | null;
		name: string;
		data: { texte: string; taille: number; hauteur: number };
	}

	let rows = $state<Row[] | null>(null);
	let error = $state('');
	let draft = $state<Draft | null>(null);
	let saved = $state('');
	let lines = $state<string[]>([]);
	/** Le surtitre montré dans l'aperçu. */
	let sample = $state(0);

	const dirty = $derived(draft !== null && JSON.stringify(draft) !== saved);
	const project = $derived(projectStore.currentProjectId);

	async function attempt(work: () => Promise<void>) {
		try {
			await work();
			error = '';
		} catch (e) {
			error = (e as Error).message;
		}
	}

	async function refresh(projectId: number) {
		rows = await api.listEntities<Row>(KIND, projectId);
	}
	$effect(() => {
		const projectId = project;
		if (projectId) attempt(() => refresh(projectId));
	});

	const discard = () =>
		!dirty || confirm('Les modifications ne sont pas enregistrées. Les abandonner ?');

	beforeNavigate((navigation) => {
		// Onglet fermé ou rechargé : le navigateur pose lui-même la question.
		if (navigation.type === 'leave' ? dirty : !discard()) navigation.cancel();
	});

	function edit(next: Draft) {
		saved = JSON.stringify(next);
		draft = next;
		sample = 0;
	}

	const create = () => {
		if (discard()) edit({ id: null, name: '', data: { texte: '', taille: 7, hauteur: 100 } });
	};

	const open = (id: number) =>
		discard() &&
		attempt(async () => {
			const { name, data } = await api.getEntity(KIND, id);
			// Les valeurs manquantes sont celles d'une liste neuve (une liste écrite par un script).
			edit({ id, name, data: { texte: '', taille: 7, hauteur: 100, ...data } as Draft['data'] });
		});

	const save = () =>
		attempt(async () => {
			if (!draft || !project) return;
			const sent = $state.snapshot(draft) as Draft;
			const { id, name, data } = sent;
			// La liste reste ouverte : pendant une représentation, on corrige puis on continue. Ce qui
			// est tapé pendant l'envoi reste « à enregistrer ».
			if (id === null) {
				sent.id = (await api.createEntity(KIND, { name, project_id: project, data })).id;
				draft.id = sent.id;
			} else {
				await api.updateEntity(KIND, id, { name, data });
			}
			saved = JSON.stringify(sent);
			invalidateEntities(KIND); // les menus des blocs
			await refresh(project);
		});

	const remove = (row: Row) =>
		confirm(`Supprimer « ${row.name} » ? Les pads qui s’en servent ne feront plus rien.`) &&
		attempt(async () => {
			await api.deleteEntity(KIND, row.id);
			if (draft?.id === row.id) draft = null;
			invalidateEntities(KIND);
			if (project) await refresh(project);
		});

	// Le découpage, une fois la frappe posée.
	const text = $derived(draft?.data.texte ?? '');
	$effect(() => {
		const asked = text;
		const timer = setTimeout(
			() =>
				attempt(async () => {
					const answer = await projectionApi.splitSurtitles(asked);
					if (asked === text) lines = answer;
				}),
			200
		);
		return () => clearTimeout(timer);
	});
	const count = (n: number) => `${n} surtitre${n > 1 ? 's' : ''}`;
</script>

<div class="page">
	<div class="page-header">
		<div>
			<div class="eyebrow">Déclarer</div>
			<h1>Surtitres</h1>
		</div>
		<button type="button" class="btn btn-primary" onclick={create}>+ Ajouter</button>
	</div>

	<p class="hint">
		Une liste de textes projetés un par un : une traduction, les paroles d’un chant. Les pads
		<em>Surtitre suivant</em> et <em>Surtitre précédent</em> les font défiler sur l’écran du public.
	</p>
	{#if error}<p class="error" role="alert">{error}</p>{/if}

	<ul class="rows">
		{#each rows ?? [] as row (row.id)}
			<li class:open={draft?.id === row.id}>
				<div>
					<strong>{row.name}</strong>
					<span class="hint">{count(row.nombre)}</span>
				</div>
				<div class="actions">
					<button type="button" class="btn btn-secondary" onclick={() => open(row.id)}
						>Modifier</button
					>
					<button type="button" class="btn btn-danger" onclick={() => remove(row)}>Supprimer</button
					>
				</div>
			</li>
		{/each}
	</ul>
	{#if rows?.length === 0 && !draft}<p class="hint">Aucune liste pour l’instant.</p>{/if}

	{#if draft}
		<form
			onsubmit={(e) => {
				e.preventDefault();
				save();
			}}
		>
			<div class="bar">
				<input
					type="text"
					aria-label="Nom de la liste"
					placeholder="Nom de la liste"
					bind:value={draft.name}
					required
				/>
				<button type="submit" class="btn btn-primary" disabled={!dirty}
					>{dirty || draft.id === null ? 'Enregistrer' : 'Enregistré'}</button
				>
				<button type="button" class="btn btn-secondary" onclick={() => discard() && (draft = null)}
					>Fermer</button
				>
			</div>

			<div class="columns">
				<label class="field text">
					<span>Un surtitre par paragraphe</span>
					<textarea bind:value={draft.data.texte} spellcheck="false"></textarea>
					<span class="hint">
						Une ligne vide sépare deux surtitres ; un simple retour à la ligne fait un surtitre sur
						deux lignes. Un tiret seul (-) donne un surtitre vide.
					</span>
				</label>

				<div class="field">
					<span>{count(lines.length)}</span>
					<ol>
						{#each lines as line, i (i)}
							<li>
								<button
									type="button"
									class:chosen={i === sample}
									title="Voir dans l’aperçu"
									onclick={() => (sample = i)}
								>
									<span class="number">{i + 1}</span>
									{#if line}<span class="line">{line}</span>
									{:else}<span class="hint">(vide)</span>{/if}
								</button>
							</li>
						{/each}
					</ol>
				</div>

				<div class="look">
					<div class="preview" aria-label="Aperçu" role="img">
						<Surtitle
							text={lines[sample] ?? lines[0] ?? ''}
							size={draft.data.taille}
							height={draft.data.hauteur}
						/>
					</div>
					<label class="field">
						<span>Taille : {draft.data.taille} % de la hauteur de l’écran</span>
						<input type="range" min="2" max="30" step="0.5" bind:value={draft.data.taille} />
					</label>
					<label class="field">
						<span>Position : en haut ← → en bas</span>
						<input type="range" min="0" max="100" bind:value={draft.data.hauteur} />
					</label>
				</div>
			</div>
		</form>
	{/if}
</div>

<style>
	.page {
		flex: 1;
		padding: 24px;
	}
	.hint {
		font-size: 12px;
		line-height: 1.4;
		color: var(--text-hint);
	}
	.error {
		font-size: 13px;
		color: var(--red);
	}
	.rows {
		list-style: none;
		margin: 12px 0;
		padding: 0;
		display: flex;
		flex-direction: column;
		gap: 6px;
		max-width: 820px;
	}
	.rows li {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 12px;
		padding: 8px 12px;
		border: 1px solid var(--border-subtle);
		border-radius: 8px;
		background: var(--surface-1);
	}
	.rows li.open {
		border-color: var(--accent);
	}
	.actions,
	.bar {
		display: flex;
		gap: 8px;
	}
	form {
		padding: 16px;
		border: 1px solid var(--border-subtle);
		border-radius: 10px;
		background: var(--surface-1);
	}
	.bar {
		margin-bottom: 12px;
	}
	.bar input {
		flex: 1;
		max-width: 400px;
	}
	.bar input,
	textarea {
		font: inherit;
		font-size: 14px;
		padding: 6px 8px;
		border: 1px solid var(--border-subtle);
		border-radius: 6px;
		background: var(--surface-2);
		color: var(--text-primary);
	}
	.columns {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(min(280px, 100%), 1fr));
		gap: 16px;
	}
	.field {
		display: flex;
		flex-direction: column;
		gap: 4px;
		min-width: 0;
		font-size: 12px;
		color: var(--text-secondary);
	}
	textarea,
	ol {
		height: 55vh;
		box-sizing: border-box;
	}
	textarea {
		resize: vertical;
		line-height: 1.4;
	}
	ol {
		list-style: none;
		margin: 0;
		padding: 4px;
		overflow: auto;
		border: 1px solid var(--border-subtle);
		border-radius: 6px;
	}
	ol button {
		display: flex;
		gap: 8px;
		width: 100%;
		padding: 4px 6px;
		border: 0;
		border-radius: 4px;
		background: none;
		color: var(--text-primary);
		font: inherit;
		font-size: 13px;
		text-align: left;
		cursor: pointer;
	}
	ol button.chosen {
		background: var(--surface-2);
	}
	.number {
		flex-shrink: 0;
		width: 2.2em;
		text-align: right;
		color: var(--text-hint);
		font-variant-numeric: tabular-nums;
	}
	.line {
		white-space: pre-wrap;
		overflow-wrap: anywhere;
		unicode-bidi: plaintext;
	}
	.look {
		display: flex;
		flex-direction: column;
		gap: 12px;
		min-width: 0;
	}
	.preview {
		position: relative;
		overflow: hidden;
		aspect-ratio: 16 / 9;
		border-radius: 6px;
		/* Du clair au sombre, comme une image : le contraste se juge des deux côtés. */
		background: linear-gradient(100deg, #f4f4f0, #1a1a22);
	}
</style>

<script lang="ts">
	import { page } from '$app/state';
	import { api } from '$lib/api';
	import CodeEditor from '$lib/components/CodeEditor.svelte';
	import { invalidateEntities } from '$lib/entities.svelte';
	import type { MacroRun } from '$lib/types';

	// L'éditeur d'une macro, sur le modèle de l'éditeur de vue et de celui de séquence : une
	// barre en haut (retour, nom modifiable, actions), et tout le reste de l'écran pour le
	// travail. Un script qui pose 180 widgets ne s'écrit pas dans un encart de formulaire.

	const KIND = 'macro';
	const macroId = $derived(Number(page.params.id));

	let name = $state('');
	let code = $state('');
	let error = $state<string | null>(null);
	let result = $state<MacroRun | null>(null);
	let running = $state(false);
	let saveState = $state<'saved' | 'dirty' | 'saving' | 'error'>('saved');
	let loaded = $state(false);

	$effect(() => {
		const id = macroId;
		loaded = false;
		api
			.getEntity(KIND, id)
			.then((entity) => {
				name = entity.name;
				code = String(entity.data.code ?? '');
				saveState = 'saved';
				loaded = true;
			})
			.catch((e) => (error = (e as Error).message));
	});

	// Enregistrement différé pendant la frappe, comme l'éditeur de vue — mais toujours achevé
	// avant d'exécuter, sinon on lancerait la version d'avant la dernière frappe.
	let saveTimer: ReturnType<typeof setTimeout> | undefined;

	function touch() {
		saveState = 'dirty';
		clearTimeout(saveTimer);
		saveTimer = setTimeout(save, 600);
	}

	async function save() {
		clearTimeout(saveTimer);
		if (!loaded || saveState === 'saved') return;
		saveState = 'saving';
		try {
			await api.updateEntity(KIND, macroId, { name, data: { code } });
			invalidateEntities(KIND);
			saveState = 'saved';
			error = null;
		} catch (e) {
			saveState = 'error';
			error = (e as Error).message;
		}
	}

	async function run() {
		await save();
		if (saveState === 'error') return;
		running = true;
		result = null;
		try {
			result = await api.runMacro(macroId);
		} catch (e) {
			error = (e as Error).message;
		} finally {
			running = false;
		}
	}
</script>

<svelte:head><title>{name || 'Macro'} — padloom2</title></svelte:head>

<div class="page">
	<header>
		<a href="/macros">← Macros</a>
		<input
			class="title"
			aria-label="Nom de la macro"
			bind:value={name}
			oninput={touch}
			placeholder="Nom de la macro"
		/>
		<span class="save" class:error={saveState === 'error'}>
			{saveState === 'saved'
				? 'Enregistré'
				: saveState === 'error'
					? "Erreur d'enregistrement"
					: 'Enregistrement…'}
		</span>
		<button type="button" class="btn btn-primary run" onclick={run} disabled={running}>
			{running ? 'En cours…' : '▶ Exécuter'}
		</button>
	</header>

	{#if error}
		<div class="error-banner"><div class="banner error">{error}</div></div>
	{/if}

	<div class="editor">
		{#if loaded}
			<CodeEditor
				value={code}
				onChange={(v) => {
					code = v;
					touch();
				}}
				height="100%"
			/>
		{:else}
			<p class="loading">Chargement…</p>
		{/if}
	</div>

	{#if result}
		<!-- Le compte rendu, sous le code comme une sortie de console : ce que la macro a
		     imprimé, et l'erreur avec sa ligne s'il y en a une. -->
		<div class="report" class:failed={!result.ok}>
			<div class="report-head">
				<strong>{result.ok ? '✓ Exécutée' : '✗ Interrompue'}</strong>
				<button type="button" class="icon-btn" onclick={() => (result = null)}>×</button>
			</div>
			{#if result.error}<pre class="error-line">{result.error}</pre>{/if}
			{#if result.output}<pre>{result.output}</pre>{/if}
			{#if !result.error && !result.output}
				<span class="hint">Rien d'imprimé — ajoutez un <code>print()</code> pour savoir.</span>
			{/if}
		</div>
	{/if}
</div>

<style>
	.page {
		height: 100%;
		display: flex;
		flex-direction: column;
	}
	header {
		min-height: 48px;
		flex-shrink: 0;
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 10px 16px;
		padding: 8px 20px;
		border-bottom: 1px solid var(--border-subtle);
		background: var(--surface-1);
	}
	header a {
		color: var(--text-secondary);
		text-decoration: none;
		font-size: 13px;
	}
	header a:hover {
		color: var(--text-primary);
	}
	.title {
		font-size: 14px;
		font-weight: 600;
		min-width: 0;
		flex: 1;
		max-width: 420px;
		background: none;
		border: none;
		outline: none;
		color: var(--text-primary);
		padding: 4px 0;
	}
	.save {
		font-size: 11px;
		color: var(--text-hint);
	}
	.save.error {
		color: var(--red);
	}
	.run {
		margin-left: auto;
		flex-shrink: 0;
	}
	.error-banner {
		padding: 12px 20px 0;
	}
	/* Tout l'espace restant va au code : c'est le travail de cette page. */
	.editor {
		flex: 1;
		min-height: 0;
		padding: 16px 20px;
		display: flex;
	}
	.editor :global(.editor) {
		flex: 1;
		min-height: 0;
		max-height: none;
	}
	.loading {
		color: var(--text-hint);
		font-size: 12px;
	}
	.report {
		flex-shrink: 0;
		max-height: 30vh;
		overflow: auto;
		margin: 0 20px 16px;
		padding: 10px 12px;
		border: 1px solid var(--green, var(--border-subtle));
		border-radius: 8px;
		background: var(--surface-2);
		font-size: 12px;
	}
	.report.failed {
		border-color: var(--red);
	}
	.report-head {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 12px;
	}
	.report pre {
		margin: 6px 0 0;
		white-space: pre-wrap;
		word-break: break-word;
		font-size: 12px;
		color: var(--text-secondary);
	}
	.report .error-line {
		color: var(--red);
	}
	.hint {
		font-size: 11px;
		color: var(--text-hint);
	}
</style>

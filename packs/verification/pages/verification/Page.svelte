<script lang="ts">
	import type { PageProps } from '$lib/pages/registry';
	import { projectStore } from '$lib/project-store.svelte';
	import { checkApi, type Check } from '../../api';

	let {}: PageProps = $props();

	let check = $state<Check | null>(null);
	let at = $state('');
	let error = $state('');
	let busy = $state(false);
	let last = 0;

	const project = $derived(
		projectStore.projects.find((p) => p.id === projectStore.currentProjectId)
	);

	async function run(projectId: number) {
		const mine = ++last;
		busy = true;
		error = '';
		// Un ancien « rien à signaler » ne doit pas rester sous les yeux si la vérification rate.
		check = null;
		try {
			const found = await checkApi.run(projectId);
			if (mine !== last) return; // projet changé entre-temps
			check = found;
			at = new Date().toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
		} catch (e) {
			if (mine === last) error = (e as Error).message;
		} finally {
			if (mine === last) busy = false;
		}
	}

	$effect(() => {
		if (projectStore.currentProjectId !== null) run(projectStore.currentProjectId);
	});
</script>

<div class="page">
	<div class="page-header">
		<h1>Vérifier avant le spectacle</h1>
		<button
			type="button"
			class="btn btn-primary"
			disabled={busy || !project}
			onclick={() => project && run(project.id)}>Vérifier à nouveau</button
		>
	</div>

	{#if error}<p class="error" role="alert">Vérification impossible : {error}</p>{/if}

	{#if check}
		{@const n = check.problemes.length}
		<p class="state" class:bad={n > 0} role="status">
			{n === 0
				? '✓ Rien à signaler'
				: n === 1
					? '1 problème à corriger'
					: `${n} problèmes à corriger`}
			<span class="when">{project?.name}, à {at}</span>
		</p>

		{#if n > 0}
			<ul class="list">
				{#each check.problemes as p, i (i)}
					<li>
						<span>{p.texte}</span>
						{#if p.lien}<a href={p.lien}>{p.lieu}</a>{:else}<span class="where">{p.lieu}</span>{/if}
					</li>
				{/each}
			</ul>
		{/if}

		{#if check.non_verifiables.length > 0}
			<h2>À essayer toi-même</h2>
			<p class="hint">
				padloom2 ne sait pas si ces appareils sont allumés et reçoivent. Allume-les, puis déclenche
				un pad qui s'en sert.
			</p>
			<ul class="list">
				{#each check.non_verifiables as p, i (i)}
					<li><span>{p.texte}</span><a href={p.lien}>{p.lieu}</a></li>
				{/each}
			</ul>
		{/if}

		<h2>Vérifié</h2>
		<ul class="done">
			{#each check.verifies as text, i (i)}<li>{text}</li>{/each}
		</ul>
		<p class="hint">
			« Branché » veut dire que l'ordinateur voit l'appareil, pas que la lumière s'allume. Ce que
			font les scripts, les adresses web et l'écran du public n'est pas regardé. Vérifier ne lance
			aucun pad et n'envoie rien.
		</p>
	{:else if busy}
		<p class="hint" role="status">Vérification…</p>
	{/if}
</div>

<style>
	.page {
		flex: 1;
		max-width: 760px;
		padding: 24px;
		font-size: 14px;
	}
	h2 {
		margin: 28px 0 8px;
		font-size: 15px;
	}
	.state {
		padding: 12px 14px;
		border: 1px solid var(--green);
		border-radius: 8px;
		background: var(--surface-1);
		font-size: 16px;
		font-weight: 600;
	}
	.state.bad {
		border-color: var(--red);
	}
	.when {
		margin-left: 8px;
		font-size: 13px;
		font-weight: 400;
		color: var(--text-hint);
	}
	.list {
		margin: 0;
		padding: 0;
		list-style: none;
	}
	.list li {
		display: flex;
		flex-direction: column;
		gap: 2px;
		padding: 10px 14px;
		border-bottom: 1px solid var(--border-subtle);
		overflow-wrap: anywhere;
	}
	.list a {
		color: var(--accent);
	}
	.where {
		color: var(--text-secondary);
	}
	.done {
		margin: 0;
		padding-left: 18px;
		color: var(--text-secondary);
		overflow-wrap: anywhere;
	}
	.hint {
		font-size: 13px;
		color: var(--text-hint);
	}
	.error {
		color: var(--red);
	}
</style>

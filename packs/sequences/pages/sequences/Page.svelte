<script lang="ts">
	import { sequencesApi } from '../../api';
	import type { PageProps } from '$lib/pages/registry';

	// Page de pack : reçoit ses paramètres de route du registre, aucun ici.
	let {}: PageProps = $props();
	import { goto } from '$app/navigation';
	import { api } from '$lib/api';
	import { projectStore } from '$lib/project-store.svelte';
	import type { Sequence } from '../../types';
	import {
		formatTime,
		resolveTiming,
		totalDuration,
		TRACK_COLORS
	} from '$packs/sequences/ui/timeline';

	let sequences = $state<Sequence[]>([]);
	let error = $state<string | null>(null);
	let newName = $state('');

	async function refresh(projectId: number) {
		try {
			sequences = await sequencesApi.listSequences(projectId);
		} catch (e) {
			error = (e as Error).message;
		}
	}
	$effect(() => {
		if (projectStore.currentProjectId) refresh(projectStore.currentProjectId);
	});

	const durationOf = (s: Sequence) => formatTime(totalDuration(resolveTiming(s.blocks)));

	async function create() {
		const projectId = projectStore.currentProjectId;
		if (!projectId || !newName.trim()) return;
		try {
			const created = await sequencesApi.createSequence({
				name: newName.trim(),
				project_id: projectId,
				tracks: [{ id: 'piste1', name: 'Piste 1', muted: false, color: TRACK_COLORS[0] }]
			});
			await goto(`/p/sequences/${created.id}`);
		} catch (e) {
			error = (e as Error).message;
		}
	}

	async function duplicate(id: number) {
		try {
			await sequencesApi.duplicateSequence(id);
			if (projectStore.currentProjectId) await refresh(projectStore.currentProjectId);
		} catch (e) {
			error = (e as Error).message;
		}
	}

	async function remove(sequence: Sequence) {
		if (!confirm(`Supprimer la séquence « ${sequence.name} » ?`)) return;
		try {
			await sequencesApi.deleteSequence(sequence.id);
			if (projectStore.currentProjectId) await refresh(projectStore.currentProjectId);
		} catch (e) {
			error = (e as Error).message;
		}
	}
</script>

<div class="page">
	<div class="page-header">
		<div>
			<div class="eyebrow">Déclarer</div>
			<h1>Séquences</h1>
		</div>
	</div>

	<p class="hint">
		Une séquence place des blocs (lumière, son, OSC…) sur une timeline : un pad la lance avec le
		bloc « Lancer séquence ».
	</p>

	{#if error}
		<div class="banner error">{error}</div>
	{/if}

	<form
		class="create"
		onsubmit={(e) => {
			e.preventDefault();
			create();
		}}
	>
		<input placeholder="Nom de la nouvelle séquence" bind:value={newName} />
		<button type="submit" class="btn btn-primary" disabled={!newName.trim()}>Créer</button>
	</form>

	<div class="grid">
		{#each sequences as sequence (sequence.id)}
			<div class="card">
				<a class="name" href="/p/sequences/{sequence.id}">{sequence.name}</a>
				<span class="meta">
					{sequence.blocks.length} bloc{sequence.blocks.length > 1 ? 's' : ''} ·
					{sequence.tracks.length} piste{sequence.tracks.length > 1 ? 's' : ''} · {durationOf(
						sequence
					)}
				</span>
				<div class="actions">
					<a class="btn btn-secondary" href="/p/sequences/{sequence.id}">Ouvrir</a>
					<button type="button" class="btn btn-secondary" onclick={() => duplicate(sequence.id)}>
						Dupliquer
					</button>
					<button type="button" class="btn btn-danger" onclick={() => remove(sequence)}>
						Supprimer
					</button>
				</div>
			</div>
		{/each}
	</div>
	{#if sequences.length === 0}
		<p class="empty-hint">Aucune séquence pour l'instant.</p>
	{/if}
</div>

<style>
	.page {
		padding: 24px;
		max-width: 960px;
	}
	.hint {
		color: var(--text-secondary);
		margin: 0 0 16px;
	}
	.create {
		display: flex;
		gap: 8px;
		margin-bottom: 20px;
	}
	.create input {
		flex: 1;
		padding: 8px 10px;
		background: var(--surface-2);
		border: 1px solid var(--border-visible);
		border-radius: 6px;
		color: var(--text-primary);
	}
	.grid {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
		gap: 12px;
	}
	.card {
		display: flex;
		flex-direction: column;
		gap: 6px;
		padding: 14px;
		background: var(--surface-1);
		border: 1px solid var(--border-subtle);
		border-radius: 10px;
	}
	.name {
		font-weight: 600;
		color: var(--text-primary);
		text-decoration: none;
	}
	.name:hover {
		color: var(--accent-hover);
	}
	.meta {
		font-size: 12px;
		color: var(--text-secondary);
	}
	.actions {
		display: flex;
		gap: 6px;
		margin-top: 6px;
	}
	.btn {
		padding: 6px 10px;
		border-radius: 6px;
		border: 1px solid var(--border-visible);
		font-size: 12px;
		text-decoration: none;
		color: var(--text-primary);
		background: var(--surface-3);
	}
	.btn-primary {
		background: var(--accent);
		border-color: var(--accent);
		color: white;
	}
	.btn-primary:disabled {
		opacity: 0.45;
		cursor: not-allowed;
	}
	.btn-danger {
		color: var(--red);
		border-color: color-mix(in srgb, var(--red) 40%, transparent);
	}
	.banner.error {
		padding: 8px 12px;
		margin-bottom: 12px;
		border-radius: 6px;
		background: var(--red-soft);
		color: var(--red);
	}
	.empty-hint {
		color: var(--text-hint);
	}
</style>

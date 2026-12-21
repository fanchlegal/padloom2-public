<script lang="ts">
	import { api } from '$lib/api';
	import { packLabel } from '$lib/packs/components';
	import CodeEditor from '$lib/components/CodeEditor.svelte';
	import type { BlockLibraryRead } from '$lib/types';

	// Aperçu en lecture seule du code d'un bloc, ouvert au double-clic sur un nœud (UI-04).
	// Rien à faire ici pour un bloc natif (Déclencheur, Point d'entrée nommé) : ils n'ont pas
	// de fichier — FlowNode ne nous appelle pas pour eux.

	let dialogEl = $state<HTMLDialogElement>();
	let kind = $state('');
	let entry = $state<BlockLibraryRead | null>(null);
	let error = $state<string | null>(null);
	let loading = $state(false);

	export async function open(blockKind: string) {
		kind = blockKind;
		entry = null;
		error = null;
		loading = true;
		dialogEl?.showModal();
		try {
			entry = await api.getBlockLibraryEntry(blockKind);
		} catch (e) {
			error = (e as Error).message;
		} finally {
			loading = false;
		}
	}
</script>

<dialog
	bind:this={dialogEl}
	class="source-dialog"
	onclick={(e) => {
		if (e.target === dialogEl) dialogEl?.close();
	}}
>
	<div class="header">
		<div>
			<strong>{entry?.meta?.label ?? kind}</strong>
			{#if entry?.meta}<span class="hint">{packLabel(entry.meta.pack ?? 'base')} · {kind}</span
				>{/if}
		</div>
		<button type="button" class="icon-btn" onclick={() => dialogEl?.close()}>×</button>
	</div>
	{#if loading}
		<p class="hint">Chargement…</p>
	{:else if error}
		<p class="error">{error}</p>
	{:else if entry}
		{#if entry.error}<p class="error">{entry.error}</p>{/if}
		<CodeEditor value={entry.source} readonly height="60vh" />
	{/if}
</dialog>

<style>
	.source-dialog {
		width: min(720px, 92vw);
		padding: 20px;
		border: 1px solid var(--border-subtle);
		border-radius: 12px;
		background: var(--surface-1);
		color: var(--text-primary);
	}
	.source-dialog::backdrop {
		background: rgba(0, 0, 0, 0.6);
	}
	.header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 12px;
		margin-bottom: 12px;
		font-size: 14px;
	}
	.hint {
		font-size: 12px;
		color: var(--text-hint);
	}
	.error {
		font-size: 12px;
		color: var(--danger, #e05a5a);
	}
	.icon-btn {
		background: none;
		border: none;
		color: var(--text-secondary);
		font-size: 18px;
		cursor: pointer;
		flex-shrink: 0;
	}
	.icon-btn:hover {
		color: var(--text-primary);
	}
</style>

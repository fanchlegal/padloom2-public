<script lang="ts">
	import { api } from '$lib/api';
	import type { View, ViewVersion } from '$lib/types';

	// Points de restauration d'une Vue (DEC-72). `<dialog>` natif, comme les autres éditeurs à plusieurs champs.
	let {
		viewId,
		beforeRestore = async () => {},
		onRestored
	}: {
		viewId: number;
		beforeRestore?: () => Promise<void>;
		onRestored: (view: View) => void;
	} = $props();

	let dialogEl = $state<HTMLDialogElement>();
	let versions = $state<ViewVersion[]>([]);
	let name = $state('');
	let error = $state<string | null>(null);
	let busy = $state(false);

	export async function open() {
		error = null;
		dialogEl?.showModal();
		await refresh();
	}

	async function refresh() {
		try {
			versions = await api.listViewVersions(viewId);
		} catch (e) {
			error = (e as Error).message;
		}
	}

	async function run(action: () => Promise<void>) {
		busy = true;
		error = null;
		try {
			await action();
		} catch (e) {
			error = (e as Error).message;
		} finally {
			busy = false;
		}
	}

	const save = () =>
		run(async () => {
			await beforeRestore(); // enregistre d'abord les modifications en attente : elles font partie de la version
			await api.createViewVersion(viewId, name.trim());
			name = '';
			await refresh();
		});

	const restore = (version: ViewVersion) =>
		run(async () => {
			if (
				!confirm(
					`Restaurer « ${version.name} » ? La vue reprend son état de cette version ; l'état actuel est gardé comme nouvelle version.`
				)
			) {
				return;
			}
			await beforeRestore();
			onRestored(await api.restoreViewVersion(viewId, version.id));
			dialogEl?.close();
		});

	const remove = (version: ViewVersion) =>
		run(async () => {
			if (!confirm(`Supprimer la version « ${version.name} » ?`)) return;
			await api.deleteViewVersion(viewId, version.id);
			await refresh();
		});

	const format = (iso: string) =>
		new Date(iso.endsWith('Z') ? iso : `${iso}Z`).toLocaleString('fr-FR', {
			dateStyle: 'short',
			timeStyle: 'short'
		});
</script>

<dialog
	bind:this={dialogEl}
	class="versions-dialog"
	onclick={(e) => {
		if (e.target === dialogEl) dialogEl?.close();
	}}
>
	<div class="header">
		<strong>Versions de la vue</strong>
		<button type="button" class="icon-btn" onclick={() => dialogEl?.close()}>×</button>
	</div>
	<p class="hint">
		Une version garde les widgets de la vue avec leurs blocs, leurs déclencheurs, la grille et le
		script d'init. Restaurer remplace la vue par cette version.
	</p>
	<form
		class="save"
		onsubmit={(e) => {
			e.preventDefault();
			if (name.trim()) save();
		}}
	>
		<input type="text" placeholder="Nom (ex. avant refonte)" bind:value={name} maxlength="120" />
		<button class="btn btn-primary" disabled={busy || !name.trim()}>Enregistrer une version</button>
	</form>
	{#if error}<p class="error">{error}</p>{/if}
	{#if versions.length === 0}
		<p class="hint">Aucune version pour l'instant.</p>
	{:else}
		<ul>
			{#each versions as version (version.id)}
				<li>
					<div class="info">
						<span class="version-name">{version.name}</span>
						<span class="hint">{format(version.created_at)} · {version.widget_count} widget(s)</span
						>
					</div>
					<button class="btn btn-secondary" disabled={busy} onclick={() => restore(version)}>
						Restaurer
					</button>
					<button
						class="icon-btn"
						title="Supprimer"
						disabled={busy}
						onclick={() => remove(version)}
					>
						×
					</button>
				</li>
			{/each}
		</ul>
	{/if}
</dialog>

<style>
	.versions-dialog {
		width: min(560px, 92vw);
		padding: 20px;
		border: 1px solid var(--border-subtle);
		border-radius: 12px;
		background: var(--surface-1);
		color: var(--text-primary);
	}
	.versions-dialog::backdrop {
		background: rgba(0, 0, 0, 0.6);
	}
	.header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		margin-bottom: 8px;
		font-size: 14px;
	}
	.hint {
		font-size: 12px;
		color: var(--text-hint);
		margin: 0 0 12px;
	}
	.error {
		font-size: 12px;
		color: var(--danger, #e05a5a);
	}
	.save {
		display: flex;
		gap: 8px;
		margin-bottom: 12px;
	}
	.save input {
		flex: 1;
		padding: 8px 10px;
		border-radius: 7px;
		background: var(--surface-2);
		border: 1px solid var(--border-visible);
		color: var(--text-primary);
		font-size: 13px;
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
		display: flex;
		flex-direction: column;
	}
	.info .hint {
		margin: 0;
	}
	.version-name {
		font-size: 13px;
	}
	.icon-btn {
		background: none;
		border: none;
		color: var(--text-secondary);
		font-size: 18px;
		cursor: pointer;
	}
	.icon-btn:hover {
		color: var(--text-primary);
	}
</style>

<script lang="ts">
	import { api } from '$lib/api';
	import { deviceForm } from '$lib/packs/components';
	import type { Device } from '$lib/types';

	// Le noyau ne connaît aucun protocole : il demande un nom et un `kind`, puis laisse le pack
	// qui gère ce `kind` rendre sa propre configuration (`packs/<pack>/devices/<kind>.svelte`).
	// La liste des kinds vient du backend, qui la tient des packs chargés.
	let {
		device = null,
		onSave,
		onCancel
	}: {
		device?: Device | null;
		onSave: (data: { name: string; kind: string; config: Record<string, unknown> }) => void;
		onCancel?: () => void;
	} = $props();

	let kinds = $state<Record<string, string>>({});
	let name = $state(device?.name ?? '');
	let kind = $state(device?.kind ?? '');
	let config = $state<Record<string, unknown>>({ ...(device?.config ?? {}) });

	$effect(() => {
		api
			.listDeviceKinds()
			.then((k) => {
				kinds = k;
				if (!kind) kind = Object.keys(k)[0] ?? '';
			})
			.catch(() => (kinds = {}));
	});

	const Form = $derived(deviceForm(kind));
</script>

<form
	class="form"
	onsubmit={(e) => {
		e.preventDefault();
		onSave({ name, kind, config });
	}}
>
	<input type="text" placeholder="Nom" bind:value={name} required />

	<div class="row">
		<select
			bind:value={kind}
			onchange={() => (config = {})}
			disabled={device !== null}
			title={device ? 'Le type ne se change pas après création' : undefined}
		>
			{#each Object.entries(kinds) as [value, label] (value)}
				<option {value}>{label}</option>
			{/each}
		</select>
	</div>

	{#if Form}
		<Form {config} onChange={(next) => (config = next)} />
	{:else}
		<p class="hint">
			Aucun pack installé ne sait configurer « {kind} ». Le périphérique peut être enregistré, mais rien
			ne lui enverra quoi que ce soit.
		</p>
	{/if}

	<div class="actions">
		<button type="submit" class="btn btn-primary">Enregistrer</button>
		{#if onCancel}
			<button type="button" class="btn btn-secondary" onclick={() => onCancel?.()}>Annuler</button>
		{/if}
	</div>
</form>

<style>
	.form {
		display: flex;
		flex-direction: column;
		gap: 8px;
	}
	.row {
		display: flex;
		gap: 8px;
	}
	.row > * {
		flex: 1;
	}
	.form :global(input),
	.form :global(select) {
		font-size: 13px;
		padding: 7px 9px;
		border-radius: 7px;
		border: 1px solid var(--border-visible);
		background: var(--surface-2);
		color: var(--text-primary);
	}
	.hint {
		font-size: 11px;
		color: var(--text-hint);
		line-height: 1.4;
	}
	.actions {
		display: flex;
		gap: 8px;
		margin-top: 4px;
	}
</style>

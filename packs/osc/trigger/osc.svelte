<script lang="ts">
	import type { TriggerExtraProps } from '$lib/packs/components';

	import { oscApi } from '../api';

	// Adresse OSC qui déclenche ce widget — stockée dans les données du nœud Déclencheur
	// (`osc_address`), pas sur le widget (cf. DEC-71). « Apprendre » = prochain message reçu.
	let { data, onChange }: TriggerExtraProps = $props();

	// `data` est OPTIONNEL sur un nœud (cf. docs/api.md, « Format d'un nœud ») : un flow écrit par
	// un script ou une API peut très bien poser `{id, type}` tout court. Le supposer présent
	// faisait planter la page de blocs entière, qui restait sur « Chargement… » (BUG-058).
	const values = $derived(data ?? {});
	const address = $derived((values.osc_address as string) ?? '');

	let learning = $state(false);
	let error = $state<string | null>(null);
	let port = $state<number | null>(null);

	$effect(() => {
		oscApi
			.oscStatus()
			.then((status) => (port = status.port))
			.catch(() => (port = null));
	});

	async function learn() {
		learning = true;
		error = null;
		try {
			onChange({ ...values, osc_address: (await oscApi.oscLearn()).address });
		} catch (e) {
			error = (e as Error).message;
		} finally {
			learning = false;
		}
	}
</script>

<div class="osc-binding">
	<span class="field-label">Entrée OSC</span>
	<input
		type="text"
		placeholder="/pad/1"
		value={address}
		oninput={(e) => onChange({ ...values, osc_address: e.currentTarget.value.trim() })}
	/>
	<button
		type="button"
		class="btn btn-primary"
		disabled={learning || port === null}
		onclick={learn}
	>
		{learning ? 'En écoute… (envoie le message OSC)' : 'Apprendre'}
	</button>
	{#if error}
		<p class="learn-error">{error}</p>
	{/if}
	<p class="hint-text">
		{#if port === null}
			Entrée OSC inactive (variable OSC_IN_PORT).
		{:else}
			Envoie tes messages OSC vers le port UDP {port} de cette machine. Vide = pas de déclenchement OSC
			; « * » fonctionne comme joker (/pad/*).
		{/if}
	</p>
</div>

<style>
	.osc-binding {
		display: flex;
		flex-direction: column;
		gap: 6px;
		margin-bottom: 14px;
		font-size: 12px;
		color: var(--text-secondary);
	}
	.osc-binding input {
		padding: 8px 10px;
		border-radius: 7px;
		background: var(--surface-2);
		border: 1px solid var(--border-visible);
		color: var(--text-primary);
		font-size: 13px;
	}
	.hint-text {
		font-size: 11px;
		color: var(--text-hint);
		line-height: 1.4;
	}
	.learn-error {
		font-size: 12px;
		color: var(--danger, #e05a5a);
	}
</style>

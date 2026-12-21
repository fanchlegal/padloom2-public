<script lang="ts">
	import type { DeviceConfigProps } from '$lib/packs/components';
	import { hueApi } from '../api';

	let { config, onChange }: DeviceConfigProps = $props();

	const set = (patch: Record<string, unknown>) => onChange({ ...config, ...patch });

	let pairing = $state(false);
	let pairError = $state<string | null>(null);

	async function pair() {
		const host = (config.host as string) ?? '';
		if (!host) return;
		pairing = true;
		pairError = null;
		try {
			const { username } = await hueApi.pair(host);
			set({ username });
		} catch (e) {
			pairError = (e as Error).message;
		} finally {
			pairing = false;
		}
	}
</script>

<label class="field">
	<span>Adresse du bridge</span>
	<input
		type="text"
		placeholder="192.168.1.20 ou hue-bridge.local"
		value={(config.host as string) ?? ''}
		oninput={(e) => set({ host: e.currentTarget.value })}
	/>
</label>

<label class="field">
	<span>Clé API</span>
	<div class="pair-row">
		<input
			type="text"
			placeholder="obtenue en appairant"
			value={(config.username as string) ?? ''}
			oninput={(e) => set({ username: e.currentTarget.value })}
		/>
		<button type="button" class="btn btn-secondary" onclick={pair} disabled={!config.host || pairing}>
			{pairing ? 'Appairage…' : 'Appairer'}
		</button>
	</div>
	<span class="hint">Appuie sur le bouton du bridge juste avant de cliquer « Appairer ».</span>
	{#if pairError}<p class="error">{pairError}</p>{/if}
</label>

<style>
	.field {
		display: flex;
		flex-direction: column;
		gap: 4px;
		font-size: 12px;
		color: var(--text-secondary);
	}
	.field input {
		font-size: 13px;
		padding: 6px 8px;
		border-radius: 6px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-2);
		color: var(--text-primary);
	}
	.pair-row {
		display: flex;
		gap: 8px;
	}
	.pair-row input {
		flex: 1;
	}
	.hint {
		font-size: 11px;
		color: var(--text-hint);
	}
	.error {
		font-size: 11px;
		color: var(--red);
		margin: 2px 0 0;
	}
</style>

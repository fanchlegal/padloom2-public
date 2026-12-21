<script lang="ts">
	import { api } from '$lib/api';
	import type { ExecutionLog } from '$lib/types';

	// Panneau « Tester » de l'éditeur de blocs : déclenche le widget avec un contexte JSON et affiche le
	// journal d'exécution. `run()` est aussi appelée depuis le menu contextuel d'un bloc.
	let { widgetId }: { widgetId: number } = $props();

	let testContext = $state('{"v": 1}');
	let testResult = $state<ExecutionLog | null>(null);
	let testError = $state<string | null>(null);
	let testing = $state(false);

	export async function run() {
		testError = null;
		testResult = null;
		let context: Record<string, unknown>;
		try {
			context = JSON.parse(testContext);
		} catch {
			testError = 'Contexte JSON invalide';
			return;
		}
		testing = true;
		try {
			testResult = await api.triggerWidget(widgetId, context);
		} catch (e) {
			testError = (e as Error).message;
		} finally {
			testing = false;
		}
	}
</script>

<div class="test-panel">
	<div class="title">Tester</div>
	<textarea bind:value={testContext} rows="2"></textarea>
	<button class="btn btn-primary" onclick={run} disabled={testing}>
		{testing ? 'Exécution…' : 'Déclencher'}
	</button>
	{#if testError}
		<p class="test-error">{testError}</p>
	{/if}
	{#if testResult}
		<pre class="result">{JSON.stringify(testResult, null, 2)}</pre>
	{/if}
</div>

<style>
	.test-panel {
		width: 260px;
		flex-shrink: 0;
		border-left: 1px solid var(--border-subtle);
		border-top: 1px solid var(--border-subtle);
		background: var(--surface-1);
		padding: 16px;
	}
	.test-panel .title {
		font-size: 12px;
		font-weight: 600;
		margin-bottom: 8px;
	}
	.test-panel textarea {
		width: 100%;
		padding: 8px 10px;
		border-radius: 7px;
		background: var(--surface-2);
		border: 1px solid var(--border-visible);
		color: var(--text-primary);
		font-family: var(--font-mono);
		font-size: 12px;
		margin-bottom: 8px;
		resize: vertical;
	}
	.test-panel .btn {
		width: 100%;
		justify-content: center;
	}
	.test-error {
		color: var(--red);
		font-size: 11px;
		margin-top: 8px;
	}
	.result {
		margin-top: 10px;
		font-size: 10px;
		font-family: var(--font-mono);
		background: var(--surface-2);
		border-radius: 7px;
		padding: 8px;
		max-height: 220px;
		overflow: auto;
		white-space: pre-wrap;
	}
</style>

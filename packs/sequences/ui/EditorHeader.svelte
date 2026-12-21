<script lang="ts">
	import { formatTime } from '$packs/sequences/ui/timeline';
	import type { SequenceTransport } from './transport.svelte';

	let {
		name = $bindable(),
		pxPerSec = $bindable(),
		saveState,
		ready,
		total,
		transport,
		recording,
		canRecord,
		onRecord,
		onRename
	}: {
		name: string;
		pxPerSec: number;
		saveState: 'saved' | 'dirty' | 'saving' | 'error';
		ready: boolean;
		total: number;
		transport: SequenceTransport;
		recording: boolean;
		canRecord: boolean;
		onRecord: () => void;
		onRename: () => void;
	} = $props();
</script>

<header class="topbar">
	<a class="back" href="/p/sequences">← Séquences</a>
	<input class="title" aria-label="Nom de la séquence" bind:value={name} oninput={onRename} />
	<span class="save" class:error={saveState === 'error'}>
		{saveState === 'saved'
			? 'Enregistré'
			: saveState === 'error'
				? 'Erreur d’enregistrement'
				: 'Enregistrement…'}
	</span>

	<div class="transport">
		{#if recording}
			<span class="rec-on">● Enregistrement</span>
		{/if}
		{#if transport.running}
			{#if transport.paused}
				<button type="button" class="btn play" onclick={transport.resume}>▶ Reprendre</button>
			{:else}
				<button type="button" class="btn pause" onclick={transport.pause}>❚❚ Pause</button>
			{/if}
			<button type="button" class="btn stop" onclick={transport.stop}>■ Stop</button>
		{:else}
			<button type="button" class="btn play" onclick={() => transport.play()} disabled={!ready}>
				▶ Lire
			</button>
			<button
				type="button"
				class="btn rec"
				onclick={onRecord}
				disabled={!ready || !canRecord}
				title={canRecord
					? 'Lit depuis le curseur et pose un bloc à chaque pad touché'
					: 'Il faut le bloc « Déclencher un widget » (pack base)'}
			>
				● Enregistrer
			</button>
		{/if}
		<label class="loop">
			<input type="checkbox" checked={transport.loop} onchange={transport.toggleLoop} /> Boucle
		</label>
		<span class="time">{formatTime(transport.playhead)} / {formatTime(total)}</span>
	</div>

	<label class="zoom">
		Zoom
		<input type="range" min="20" max="300" bind:value={pxPerSec} />
	</label>
</header>

<style>
	.topbar {
		display: flex;
		align-items: center;
		gap: 16px;
		padding: 8px 16px;
		border-bottom: 1px solid var(--border-subtle);
		background: var(--surface-1);
		flex-wrap: wrap;
	}
	.back {
		color: var(--text-secondary);
		text-decoration: none;
		font-size: 13px;
	}
	.title {
		min-width: 200px;
		background: transparent;
		border: 1px solid transparent;
		border-radius: 6px;
		color: var(--text-primary);
		font-size: 16px;
		font-weight: 600;
		padding: 4px 8px;
	}
	.title:hover,
	.title:focus {
		border-color: var(--border-visible);
		outline: none;
	}
	.save {
		font-size: 12px;
		color: var(--text-hint);
	}
	.save.error {
		color: var(--red);
	}
	.transport {
		display: flex;
		align-items: center;
		gap: 12px;
		margin-left: auto;
	}
	.time {
		font: 13px var(--font-mono);
		color: var(--text-primary);
	}
	.loop,
	.zoom {
		display: flex;
		align-items: center;
		gap: 6px;
		font-size: 12px;
		color: var(--text-secondary);
	}
	.btn {
		padding: 6px 12px;
		border-radius: 6px;
		border: 1px solid var(--border-visible);
		background: var(--surface-3);
		color: var(--text-primary);
		font-size: 12px;
	}
	.btn:disabled {
		opacity: 0.45;
		cursor: not-allowed;
	}
	.btn.play {
		background: var(--green-soft);
		border-color: var(--green);
		color: var(--green);
	}
	.btn.pause {
		background: var(--orange-soft);
		border-color: var(--orange);
		color: var(--orange);
	}
	.btn.rec {
		color: var(--red);
	}
	.rec-on {
		font-size: 12px;
		font-weight: 600;
		color: var(--red);
		animation: blink 1s steps(2) infinite;
	}
	@keyframes blink {
		50% {
			opacity: 0.35;
		}
	}
	.btn.stop {
		background: var(--red-soft);
		border-color: var(--red);
		color: var(--red);
	}
</style>

<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { api } from '$lib/api';
	import type { View } from '$lib/types';
	import { applyMessage, initialSlices, loadSlices } from '$lib/live/registry';
	import { openLive } from '$lib/live/socket';
	import PlayerCanvas from '$lib/components/PlayerCanvas.svelte';
	import type { LiveState } from '$lib/widgets/contract';

	const viewId = $derived(Number(page.params.id));

	let view = $state<View | null>(null);
	let flashedIds = $state<Set<number>>(new Set());
	let widgetValues = $state<Record<number, number>>({});
	let widgetColors = $state<Record<number, string>>({});
	// Payload libre poussé par le bloc "Commande widget" (ex. Timer.set_remaining,
	// Checklist.add_item) — `seq` force la réactivité même si command+payload sont
	// identiques à l'appel précédent.
	let widgetCommands = $state<Record<number, { command: string; payload: unknown; seq: number }>>(
		{}
	);
	let commandSeq = 0;
	// Une part par pack (cf. lib/live/registry.ts) : le Player ne sait pas ce qu'il y a dedans,
	// il la charge, la met à jour sur message, et la passe aux widgets.
	let packSlices = $state<Record<string, unknown>>(initialSlices());

	// L'état live vu par un widget : sa part à lui (valeur, couleur, dernière commande — du
	// générique, que le noyau sait interpréter) et les parts des packs, qu'il lit s'il les
	// connaît. Ni cette page ni le canvas n'ont à savoir quelle sorte de widget veut quoi.
	const liveFor = (widgetId: number): LiveState => ({
		value: widgetValues[widgetId],
		color: widgetColors[widgetId],
		command: widgetCommands[widgetId],
		pack: packSlices
	});

	let error = $state<string | null>(null);

	// Alternative à l'installation PWA (manifest seul, cf. MOBILE-01) : l'API
	// Fullscreen natif fonctionne en HTTP simple, sans certificat — contrairement
	// à "Installer l'application", qui exige un contexte sécurisé (HTTPS ou
	// localhost) que ce serveur LAN en HTTP brut ne fournit pas.
	let isFullscreen = $state(false);

	function toggleFullscreen() {
		if (document.fullscreenElement) {
			document.exitFullscreen();
		} else {
			document.documentElement.requestFullscreen().catch(() => {});
		}
	}

	// Le raccourci Android prend le start_url du manifeste : on bascule sur celui de cette vue.
	$effect(() => {
		const link = document.querySelector<HTMLLinkElement>('link[rel="manifest"]');
		if (!link) return;
		const prev = link.href;
		link.href = `/player/${viewId}/manifest.json`;
		return () => (link.href = prev);
	});

	$effect(() => {
		const update = () => (isFullscreen = document.fullscreenElement != null);
		document.addEventListener('fullscreenchange', update);
		return () => document.removeEventListener('fullscreenchange', update);
	});

	/** La vue et la part de chaque pack : à l'ouverture, et après une coupure. */
	async function load(id: number) {
		try {
			const v = await api.getView(id);
			if (id !== viewId) return;
			view = v;
			error = null;
			// Chaque pack charge sa part de l'état live (projecteurs et univers DMX,
			// séquences du projet...). Le Player ne sait pas ce qu'il y a dedans.
			const loaded = await loadSlices(v.project_id, id);
			// `packSlices` se lit APRÈS l'attente : le WebSocket a pu le mettre à jour entre-temps.
			if (id === viewId) packSlices = { ...packSlices, ...loaded };
		} catch (e) {
			if (id === viewId) error = (e as Error).message;
		}
	}

	$effect(() => {
		const id = viewId;
		view = null;
		error = null;

		packSlices = initialSlices();
		load(id);

		return openLive(receive, (send, again) => {
			if (again) {
				// Ce que rien ne relit (un son en cours) repart de zéro : sa fin a pu passer pendant la
				// coupure. S'il joue encore, le prochain message le remontre.
				packSlices = { ...packSlices, ...initialSlices((s) => !s.load) };
				load(id);
			}
			// Déclare quelle vue ce Player affiche, pour que la résolution des liaisons
			// MIDI physiques (backend/midi_dispatch.py) sache quelles vues sont
			// réellement à l'écran plutôt que de deviner (cf. .dev/BUGS.md BUG-013).
			send({ type: 'hello', view_id: id, again });
		});

		// eslint-disable-next-line @typescript-eslint/no-explicit-any
		function receive(message: any) {
			// Un pack reconnaît-il ce message ? Si oui, sa part est mise à jour et on s'arrête :
			// le noyau n'a pas à savoir ce que `dmx_state` ou `audio_progress` veulent dire.
			const updated = applyMessage(message, packSlices, (key, update) => {
				packSlices = { ...packSlices, [key]: update(packSlices[key]) };
			});
			if (updated) {
				packSlices = updated;
				return;
			}

			// Le reste est générique : ce qu'un bloc pousse vers UN widget, et la navigation.
			if (message.type === 'widget_triggered') {
				flashedIds = new Set([...flashedIds, message.widget_id]);
				setTimeout(() => {
					const next = new Set(flashedIds);
					next.delete(message.widget_id);
					flashedIds = next;
				}, 200);
			} else if (message.type === 'view_changed' && message.view_id !== viewId) {
				goto(`/player/${message.view_id}`);
			} else if (message.type === 'view_reload' && message.view_ids?.includes(viewId)) {
				// Une macro vient de changer cette vue. On relit sa structure sans toucher à
				// l'état live (valeurs, couleurs, parts de packs) : un pad ajouté apparaît, un
				// fader en cours de mouvement ne saute pas.
				api
					.getView(viewId)
					.then((v) => (view = v))
					.catch((e) => (error = (e as Error).message));
			} else if (message.type === 'widget_value') {
				widgetValues = { ...widgetValues, [message.widget_id]: message.v };
			} else if (message.type === 'widget_color') {
				widgetColors = { ...widgetColors, [message.widget_id]: message.color };
			} else if (message.type === 'widget_command') {
				commandSeq += 1;
				widgetCommands = {
					...widgetCommands,
					[message.widget_id]: {
						command: message.command,
						payload: message.payload,
						seq: commandSeq
					}
				};
			}
		}
	});

	function handleTrigger(widgetId: number) {
		api.triggerWidget(widgetId, {}).catch((e) => (error = (e as Error).message));
	}

	function handleChange(widgetId: number, payload: Record<string, unknown>) {
		api.triggerWidget(widgetId, payload).catch((e) => (error = (e as Error).message));
	}
</script>

<svelte:head>
	<title>{view ? view.name : 'Player'} — padloom2</title>
</svelte:head>

<div class="player">
	<button
		type="button"
		class="fullscreen-btn"
		onclick={toggleFullscreen}
		aria-label={isFullscreen ? 'Quitter le plein écran' : 'Plein écran'}
		title={isFullscreen ? 'Quitter le plein écran' : 'Plein écran'}
	>
		{isFullscreen ? '⤡' : '⛶'}
	</button>

	{#if error}
		<p class="error">{error}</p>
	{/if}

	{#if view}
		<PlayerCanvas
			config={view.canvas_config as never}
			mode={view.canvas_mode}
			widgets={view.widgets}
			{flashedIds}
			{liveFor}
			onTrigger={handleTrigger}
			onChange={handleChange}
		/>
	{:else if !error}
		<p class="loading">Chargement…</p>
	{/if}
</div>

<style>
	:global(body) {
		background: #000;
	}
	.player {
		height: 100vh;
		width: 100vw;
		display: flex;
		align-items: center;
		justify-content: center;
		overflow: auto;
		padding: 24px;
	}
	@media (max-width: 768px), (max-height: 600px) {
		.player {
			padding: 6px;
		}
	}
	.fullscreen-btn {
		position: fixed;
		top: 8px;
		right: 8px;
		z-index: 10;
		width: 32px;
		height: 32px;
		border-radius: 8px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-1);
		color: var(--text-hint);
		font-size: 16px;
		line-height: 1;
		cursor: pointer;
		opacity: 0.35;
		transition: opacity 0.15s ease;
	}
	.fullscreen-btn:hover {
		opacity: 1;
		color: var(--text-primary);
	}
	.loading,
	.error {
		color: var(--text-hint);
	}
	.error {
		color: var(--red);
	}
</style>

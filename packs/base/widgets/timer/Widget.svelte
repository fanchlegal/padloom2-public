<script lang="ts">
	import { EMPTY_LIVE, type WidgetProps } from '$lib/widgets/contract';
	import { onDestroy, onMount } from 'svelte';

	// Repris de padloom v1 : minuteur/chronomètre auto-suffisant — gère lui-même
	// son cycle start/pause/reset au clic (pas un simple bouton "trigger" comme
	// un pad), et appelle `onTrigger` une seule fois, à la fin du décompte.
	let { widget, interactive = false, live = EMPTY_LIVE, onTrigger }: WidgetProps = $props();
	const command = $derived(live.command);

	const label = $derived(widget.style.label ?? '');
	const duration = $derived((widget.style.duration as number) ?? 60);
	const countdown = $derived((widget.style.countdown as boolean) ?? true);
	const autoStart = $derived((widget.style.auto_start as boolean) ?? false);

	let elapsed = $state(0);
	let running = $state(false);
	let interval: ReturnType<typeof setInterval> | null = null;

	const displayed = $derived(countdown ? Math.max(0, duration - elapsed) : elapsed);
	const finished = $derived(countdown && elapsed >= duration);

	// Commande "set_remaining" (bloc "Commande widget") : force le temps restant
	// affiché sans changer le fait que le minuteur tourne ou non — même chemin
	// que le clic (redémarre le décompte si `finished`, sinon garde l'état courant).
	$effect(() => {
		if (command?.command !== 'set_remaining') return;
		const seconds = Number((command.payload as { seconds?: number } | undefined)?.seconds);
		if (!Number.isFinite(seconds)) return;
		elapsed = countdown ? Math.max(0, duration - seconds) : Math.max(0, seconds);
	});

	function fmt(secs: number): string {
		const s = Math.floor(secs) % 60;
		const m = Math.floor(secs / 60) % 60;
		const h = Math.floor(secs / 3600);
		const pad = (n: number) => String(n).padStart(2, '0');
		return h > 0 ? `${pad(h)}:${pad(m)}:${pad(s)}` : `${pad(m)}:${pad(s)}`;
	}

	function start() {
		if (running || finished) return;
		running = true;
		let counted = performance.now();
		interval = setInterval(() => {
			// Un onglet en arrière-plan saute des tics : on compte les secondes passées, pas les tics.
			const seconds = Math.round((performance.now() - counted) / 1000);
			counted += seconds * 1000;
			elapsed += seconds;
			if (countdown && elapsed >= duration) {
				stop();
				onTrigger?.();
			}
		}, 1000);
	}

	function stop() {
		running = false;
		if (interval) {
			clearInterval(interval);
			interval = null;
		}
	}

	function reset() {
		stop();
		elapsed = 0;
	}

	function toggle() {
		if (!interactive) return;
		if (finished) {
			reset();
			start();
			return;
		}
		running ? stop() : start();
	}

	onMount(() => {
		if (interactive && autoStart) start();
	});
	onDestroy(() => stop());
</script>

<div
	class="timer"
	class:running
	class:finished
	class:interactive
	role="button"
	tabindex="-1"
	onclick={toggle}
	onkeydown={(e) => e.key === 'Enter' && toggle()}
>
	<div class="time">{fmt(displayed)}</div>
	{#if label}
		<div class="sub">{label}</div>
	{/if}
</div>

<style>
	.timer {
		width: 100%;
		height: 100%;
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		gap: 4px;
		border-radius: 8px;
		background: var(--surface-3);
		border: 1px solid var(--border-subtle);
		user-select: none;
		overflow: hidden;
		box-sizing: border-box;
		padding: 4px;
	}
	.interactive {
		cursor: pointer;
	}
	.running {
		border-color: var(--accent);
	}
	.finished {
		border-color: var(--red);
	}
	.time {
		font-size: 18px;
		font-variant-numeric: tabular-nums;
		font-weight: 600;
		letter-spacing: 1px;
		white-space: nowrap;
	}
	.finished .time {
		color: var(--red);
	}
	.sub {
		font-size: 11px;
		color: var(--text-hint);
	}
</style>

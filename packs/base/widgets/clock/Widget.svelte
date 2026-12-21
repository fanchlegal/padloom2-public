<script lang="ts">
	import { EMPTY_LIVE, type WidgetProps } from '$lib/widgets/contract';
	import { onDestroy, onMount } from 'svelte';

	// Repris de padloom v1 : horloge auto-suffisante, déclenche `onTrigger` une
	// fois à l'heure configurée (style.trigger_at, "HH:MM" ou "HH:MM:SS").
	let { widget, interactive = false, onTrigger }: WidgetProps = $props();

	const label = $derived(widget.style.label ?? '');
	const showSeconds = $derived((widget.style.show_seconds as boolean) ?? false);
	const triggerAt = $derived((widget.style.trigger_at as string) ?? '');
	const repeat = $derived((widget.style.repeat as boolean) ?? true);

	let now = $state(new Date());
	let fired = $state(false); // évite de déclencher plusieurs fois dans la même minute/seconde
	let interval: ReturnType<typeof setInterval> | null = null;

	const pad = (n: number) => String(n).padStart(2, '0');
	const timeStr = $derived(
		`${pad(now.getHours())}:${pad(now.getMinutes())}${showSeconds ? ':' + pad(now.getSeconds()) : ''}`
	);

	function normalizeTrigger(t: string): [number, number, number] | null {
		const parts = t.trim().split(':').map(Number);
		if (parts.length === 2) return [parts[0], parts[1], 0];
		if (parts.length === 3) return [parts[0], parts[1], parts[2]];
		return null;
	}

	function tick() {
		now = new Date();
		if (!interactive || !triggerAt) return;
		const target = normalizeTrigger(triggerAt);
		if (!target) return;
		const [th, tm, ts] = target;
		const matches = now.getHours() === th && now.getMinutes() === tm && now.getSeconds() === ts;
		if (matches) {
			if (!fired) {
				fired = true;
				onTrigger?.();
			}
		} else if (fired && repeat) {
			fired = false;
		}
	}

	onMount(() => {
		interval = setInterval(tick, 1000);
	});
	onDestroy(() => {
		if (interval) clearInterval(interval);
	});
</script>

<div class="clock">
	<div class="time">{timeStr}</div>
	{#if triggerAt}
		<div class="trigger-row" class:fired>⏰ {triggerAt}</div>
	{/if}
	{#if label}
		<div class="sub">{label}</div>
	{/if}
</div>

<style>
	.clock {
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
	.time {
		font-size: 18px;
		font-variant-numeric: tabular-nums;
		font-weight: 600;
		letter-spacing: 1px;
		white-space: nowrap;
	}
	.trigger-row {
		font-size: 11px;
		color: var(--text-hint);
	}
	.trigger-row.fired {
		color: var(--accent);
	}
	.sub {
		font-size: 11px;
		color: var(--text-hint);
	}
</style>

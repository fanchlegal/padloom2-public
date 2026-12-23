<script lang="ts">
	import type { DmxLive } from '../../live';
	import { EMPTY_LIVE, type WidgetProps } from '$lib/widgets/contract';
	import { liveFixtureColor } from '$packs/dmx/ui/fixture-color';
	import type { Fixture } from '../../types';

	let { widget, live = EMPTY_LIVE }: WidgetProps = $props();
	// La part de ce pack dans l'état live (cf. `packs/dmx/live.ts`).
	const dmx = $derived((live.pack.dmx ?? { fixtures: [], state: {} }) as DmxLive);
	const fixtures = $derived(dmx.fixtures);
	const dmxState = $derived(dmx.state);

	const label = $derived(widget.style.label ?? 'Light');
	const fixture = $derived<Fixture | undefined>(
		fixtures.find((f) => f.id === widget.style.fixture_id)
	);
	// Dans l'éditeur de vue il n'y a pas d'état live : on s'en tient au réglage du widget (BUG-149).
	const assigned = $derived(live.pack.dmx ? !!fixture : widget.style.fixture_id != null);
	const color = $derived(liveFixtureColor(fixture, dmxState));
</script>

<div class="light">
	<div class="bulb" style:background={color ?? 'var(--surface-3)'}></div>
	<span class="label">{assigned ? label : `${label} (non assigné)`}</span>
</div>

<style>
	.light {
		width: 100%;
		height: 100%;
		display: flex;
		align-items: center;
		gap: 10px;
		border-radius: 8px;
		background: var(--surface-2);
		border: 1px solid var(--border-subtle);
		padding: 0 12px;
		user-select: none;
	}
	.bulb {
		width: 22px;
		height: 22px;
		border-radius: 50%;
		flex-shrink: 0;
		border: 1px solid var(--border-visible);
	}
	.label {
		font-size: 12px;
		color: var(--text-secondary);
	}
</style>

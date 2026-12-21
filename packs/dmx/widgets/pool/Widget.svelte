<script lang="ts">
	import type { DmxLive } from '../../live';
	import { EMPTY_LIVE, type WidgetProps } from '$lib/widgets/contract';
	import { liveFixtureBeam } from '$packs/dmx/ui/fixture-color';
	import type { Fixture } from '../../types';

	// Prévisualisation de plateau, vue de dessus : la tache que le projecteur fait au sol.
	// La BOÎTE du widget donne la taille et la forme de la tache — carrée pour un cercle,
	// large et basse pour une tache étirée.

	let { widget, live = EMPTY_LIVE }: WidgetProps = $props();
	const dmx = $derived((live.pack.dmx ?? null) as DmxLive | null);
	const label = $derived(widget.style.label ?? '');

	const fixture = $derived<Fixture | undefined>(
		(dmx?.fixtures ?? []).find((f) => f.id === widget.style.fixture_id)
	);
	const beam = $derived(liveFixtureBeam(fixture, dmx?.state ?? {}));

	// Cf. le widget Faisceau : pas d'état live = éditeur de vue, on montre en veilleuse.
	const opacity = $derived(dmx === null ? 0.25 : (beam?.level ?? 0));
	const hue = $derived(beam?.hue ?? 'rgb(255, 212, 163)');
</script>

{#if widget.style.fixture_id === undefined || widget.style.fixture_id === null}
	<div class="unassigned">{label || 'Tache'} (non assigné)</div>
{:else}
	<div
		class="pool"
		title={label || fixture?.name}
		style:background="radial-gradient(closest-side, {hue}, transparent)"
		style:opacity
	></div>
{/if}

<style>
	.pool {
		width: 100%;
		height: 100%;
		/* Deux taches qui se recouvrent s'additionnent, comme de la lumière. */
		mix-blend-mode: screen;
	}
	.unassigned {
		width: 100%;
		height: 100%;
		display: flex;
		align-items: center;
		justify-content: center;
		text-align: center;
		font-size: 10px;
		color: var(--text-hint);
		border: 1px dashed var(--border-visible);
		border-radius: 50%;
	}
</style>

<script lang="ts">
	import type { DmxLive } from '../../live';
	import { EMPTY_LIVE, type WidgetProps } from '$lib/widgets/contract';
	import { liveFixtureBeam } from '$packs/dmx/ui/fixture-color';
	import type { Fixture } from '../../types';

	// Prévisualisation de plateau, vue de face. La BOÎTE du widget est le faisceau lui-même :
	// le projecteur est au milieu de son bord haut, la hauteur donne la portée, la largeur
	// l'ouverture — une case de large c'est une découpe, six cases un wash. Pas de champ pour
	// ça, la grille le dit déjà. L'angle fait pivoter le tout autour du projecteur, donc un
	// faisceau peut sortir de sa case : c'est voulu, un contre traverse le plateau.
	//
	// ponytail: l'angle est fixe. Pour une lyre il devra suivre `pan`/`tilt`, qui se lisent
	// comme `red`/`green`/`blue` — ce sera un SECOND widget, pas un champ « mobile » ici.

	let { widget, live = EMPTY_LIVE }: WidgetProps = $props();
	const dmx = $derived((live.pack.dmx ?? null) as DmxLive | null);
	const label = $derived(widget.style.label ?? '');

	const fixture = $derived<Fixture | undefined>(
		(dmx?.fixtures ?? []).find((f) => f.id === widget.style.fixture_id)
	);
	const beam = $derived(liveFixtureBeam(fixture, dmx?.state ?? {}));

	// Dans l'éditeur de vue il n'y a pas d'état live du tout : un faisceau éteint y serait
	// invisible, donc impossible à placer. On l'y montre en veilleuse.
	const opacity = $derived(dmx === null ? 0.25 : (beam?.level ?? 0));
	const hue = $derived(beam?.hue ?? 'rgb(255, 212, 163)');

	// Négatif parce que `rotate()` tourne dans l'autre sens que la lecture attendue : on veut
	// 90 à droite. Le `transform` est porté par le cône LUI-MÊME et par le corps, jamais par
	// un parent commun : un transform isole le mélange de ses DESCENDANTS, pas le sien. Un
	// wrapper rotatif ferait cesser les faisceaux de s'additionner (cf. `mix-blend-mode`).
	const spin = $derived(`rotate(${-Number(widget.style.angle ?? 0)}deg)`);
</script>

{#if widget.style.fixture_id === undefined || widget.style.fixture_id === null}
	<div class="unassigned">{label || 'Faisceau'} (non assigné)</div>
{:else}
	<div class="beam" title={label || fixture?.name}>
		<div
			class="cone"
			style:transform={spin}
			style:background="linear-gradient(to bottom, {hue}, transparent)"
			style:opacity
		></div>
		<div
			class="body"
			style:transform={spin}
			style:background={hue}
			style:opacity={0.3 + opacity * 0.7}
		></div>
	</div>
{/if}

<style>
	.beam {
		position: relative;
		width: 100%;
		height: 100%;
	}
	.cone {
		position: absolute;
		inset: 0;
		clip-path: polygon(38% 0, 62% 0, 100% 100%, 0 100%);
		/* Le projecteur, donc le sommet du cône et le centre de la rotation. */
		transform-origin: 50% 0;
		/* Deux faisceaux qui se croisent s'ADDITIONNENT, comme de la lumière. C'est ce qui
		   fait que la prévisualisation ressemble à un plateau et non à des vignettes. Aucun
		   ANCÊTRE ne doit porter `transform`, `filter` ni `opacity` : ça isolerait le mélange
		   et chaque faisceau redeviendrait une vignette opaque. Sur le cône lui-même, en
		   revanche, un transform ne gêne pas. */
		mix-blend-mode: screen;
	}
	.body {
		position: absolute;
		top: 0;
		left: 38%;
		right: 38%;
		height: 8px;
		border-radius: 2px;
		transform-origin: 50% 0;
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
		border-radius: 8px;
	}
</style>

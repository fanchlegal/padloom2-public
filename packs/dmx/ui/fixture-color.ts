import type { Fixture } from '../types';

/** Blanc chaud d'un halogène : la teinte d'un projecteur qui n'a qu'un gradateur. */
const HALOGEN = 'rgb(255, 212, 163)';

function channelValue(
	fixture: Fixture,
	dmxState: Record<number, number[]>,
	role: string
): number | undefined {
	const offset = fixture.roles[role];
	if (offset === undefined) return undefined;
	const channels = dmxState[fixture.device_id];
	if (!channels) return undefined;
	return channels[fixture.base_channel + offset - 1] ?? 0;
}

/** Ce qu'un widget de prévisualisation a besoin de savoir : la teinte à pleine luminosité,
 *  et l'intensité **à part**. `liveFixtureColor` les recombine en une seule couleur, ce qui
 *  suffit à une pastille mais pas à un faisceau : un rouge à 10 % doit rester rouge et
 *  devenir transparent, pas devenir marron. */
export interface FixtureBeam {
	/** Teinte à pleine luminosité, `rgb(...)`. */
	hue: string;
	/** Intensité de 0 à 1, gradateur et couleur combinés. */
	level: number;
}

export function liveFixtureBeam(
	fixture: Fixture | undefined,
	dmxState: Record<number, number[]>
): FixtureBeam | null {
	if (!fixture) return null;
	const value = (role: string) => channelValue(fixture, dmxState, role);

	const dimmer = value('dimmer');
	const colour = ['red', 'green', 'blue', 'white', 'amber'].map(value);
	if (colour.every((c) => c === undefined)) {
		// Aucun canal de couleur : un gradateur seul, donc du blanc chaud d'halogène.
		return dimmer === undefined ? null : { hue: HALOGEN, level: dimmer / 255 };
	}

	// Un PAR LED n'a pas que du rouge-vert-bleu : son canal blanc pousse les trois, son ambre
	// le rouge et le vert. Sans ce mélange, un projecteur ouvert en blanc seul apparaîtrait
	// éteint. ponytail: l'UV est ignoré — il faudrait simuler la fluorescence pour le voir.
	const [red, green, blue, white, amber] = colour.map((c) => c ?? 0);
	const mix = [red + white + amber, green + white + amber * 0.6, blue + white];

	const peak = Math.max(...mix);
	if (peak === 0) return { hue: HALOGEN, level: 0 };
	const [r, g, b] = mix.map((c) => Math.round((c / peak) * 255));
	// Un projecteur qui a À LA FOIS un gradateur et des couleurs les multiplie (BUG-064).
	return {
		hue: `rgb(${r}, ${g}, ${b})`,
		level: Math.min(1, peak / 255) * ((dimmer ?? 255) / 255)
	};
}

// Couleur live d'une Fixture depuis l'état DMX courant — même logique pour
// tout widget qui veut refléter la sortie réelle d'un projecteur (LightWidget,
// PadWidget d'un pad de sélection...), pas juste le widget "light". Une seule
// pastille de couleur : la teinte de `liveFixtureBeam`, assombrie par son
// intensité (blanc/ambre et gradateur compris, BUG-064).
export function liveFixtureColor(
	fixture: Fixture | undefined,
	dmxState: Record<number, number[]>
): string | null {
	const beam = liveFixtureBeam(fixture, dmxState);
	if (!beam) return null;
	const [r, g, b] = beam.hue
		.slice(4, -1)
		.split(',')
		.map((channel) => Math.round(Number(channel) * beam.level));
	return `rgb(${r}, ${g}, ${b})`;
}

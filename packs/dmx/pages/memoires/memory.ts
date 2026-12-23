// Une mémoire vue par ses projecteurs : intensité et couleur, au lieu de canaux. Logique pure, testée
// par `node --test packs/dmx/pages/memoires/memory.test.mjs`.
//
// Les canaux restent la seule vérité : ce qu'on lit en est déduit, et un geste n'écrit que les canaux
// de ce projecteur. Ouvrir puis enregistrer ne change donc jamais une valeur.

import type { Fixture, SceneEntry } from '../../types';
import { liveFixtureBeam } from '../../ui/fixture-color.ts';

/** `device:canal` -> 0-255. Un canal absent n'est pas dans la mémoire : la rappeler n'y touche pas. */
export type Values = Record<string, number>;
/** La teinte de chaque projecteur à pleine intensité (rôle -> 0-255), gardée le temps de la page : sans
 *  elle, descendre un PAR LED sans gradateur à 0 ferait oublier sa couleur. */
export type Hues = Record<number, Record<string, number>>;

/** `red`, ou `red_3` pour la troisième ampoule d'une guirlande. */
const COLOR = /^(red|green|blue|white|amber|uv)(_\d+)?$/;
const PICKED = /^(red|green|blue|white|amber)(_\d+)?$/;

export const channelKey = (f: Fixture, role: string) =>
	`${f.device_id}:${f.base_channel + f.roles[role]}`;
const colors = (f: Fixture) => Object.keys(f.roles).filter((r) => COLOR.test(r));
const hasDimmer = (f: Fixture) => f.roles.dimmer !== undefined;

export const hasLevel = (f: Fixture) => hasDimmer(f) || colors(f).length > 0;
/** Il faut les trois pour faire une couleur au choix. */
export const hasColor = (f: Fixture) =>
	['red', 'green', 'blue'].every((c) => colors(f).some((r) => r.split('_')[0] === c));
/** Les rôles que ni l'intensité ni la couleur ne règlent seules : lyre, stroboscope, blanc, UV… */
export const otherRoles = (f: Fixture) =>
	Object.keys(f.roles).filter((r) => r !== 'dimmer' && !/^(red|green|blue)(_\d+)?$/.test(r));

export const toValues = (entries: SceneEntry[]): Values =>
	Object.fromEntries(entries.map((e) => [`${e.device_id}:${e.channel}`, e.value]));

export const toEntries = (values: Values): SceneEntry[] =>
	Object.entries(values).map(([key, value]) => {
		const [device_id, channel] = key.split(':').map(Number);
		return { device_id, channel, value };
	});

export const isIn = (f: Fixture, values: Values) =>
	Object.keys(f.roles).some((r) => channelKey(f, r) in values);

/** Les canaux de la mémoire qui ne sont à aucun projecteur du projet. */
export function strays(values: Values, fixtures: Fixture[]): string[] {
	const known = new Set(fixtures.flatMap((f) => Object.keys(f.roles).map((r) => channelKey(f, r))));
	return Object.keys(values).filter((key) => !known.has(key));
}

/** L'intensité en %, ou `null` si la mémoire ne la règle pas. */
export function level(f: Fixture, values: Values): number | null {
	const roles = hasDimmer(f) ? ['dimmer'] : colors(f);
	const found = roles.map((r) => values[channelKey(f, r)]).filter((v) => v !== undefined);
	if (found.length === 0) return null;
	const top = Math.max(...found);
	// Presque éteint n'est pas éteint.
	return top === 0 ? 0 : Math.max(1, Math.round((top / 255) * 100));
}

/** La teinte à pleine intensité. Celle qu'on avait retenue, tant qu'elle redonne les mêmes canaux :
 *  la recalculer à 1 % d'intensité la ferait dériver. */
function hue(f: Fixture, values: Values, hues: Hues): Record<string, number> {
	const now = Object.fromEntries(colors(f).map((r) => [r, values[channelKey(f, r)] ?? 0]));
	const top = Math.max(0, ...Object.values(now));
	const kept = hues[f.id];
	if (top === 0) return kept ?? Object.fromEntries(colors(f).map((r) => [r, isWhite(r) ? 255 : 0]));
	const same = (scale: number) =>
		Object.keys(now).every((r) => Math.round((kept[r] ?? 0) * scale) === now[r]);
	if (kept && same(top / Math.max(1, ...Object.values(kept)))) return kept;
	return Object.fromEntries(Object.entries(now).map(([r, v]) => [r, (v * 255) / top]));
}
/** Blanc de départ : rouge, vert et bleu à fond, le reste éteint. */
const isWhite = (role: string) => /^(red|green|blue)/.test(role);

/** Règle l'intensité, sans toucher à la teinte. */
export function setLevel(f: Fixture, values: Values, hues: Hues, percent: number): Values {
	const top = Math.round((percent / 100) * 255);
	if (hasDimmer(f)) return { ...values, [channelKey(f, 'dimmer')]: top };
	const full = (hues[f.id] = hue(f, values, hues));
	const next = { ...values };
	for (const [role, v] of Object.entries(full))
		next[channelKey(f, role)] = Math.round((v * top) / 255);
	return next;
}

/** Donne une couleur (`#rrggbb`) à la même intensité. Le blanc et l'ambre d'un PAR à plus de trois
 *  couleurs s'éteignent : ils délaveraient la couleur choisie. */
export function setColor(f: Fixture, values: Values, hues: Hues, hex: string): Values {
	const rgb = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
	const top = Math.max(...rgb);
	if (top === 0) return values; // du noir : c'est l'intensité qui éteint
	const picked: Record<string, number> = {
		red: (rgb[0] * 255) / top,
		green: (rgb[1] * 255) / top,
		blue: (rgb[2] * 255) / top
	};
	const full = { ...hue(f, values, hues) };
	for (const role of colors(f)) if (PICKED.test(role)) full[role] = picked[role.split('_')[0]] ?? 0;
	hues[f.id] = full;
	const scale = hasDimmer(f) ? 1 : (level(f, values) ?? 0) / 100;
	const next = { ...values };
	for (const [role, v] of Object.entries(full))
		// Sans choix pour lui (UV), un canal que la mémoire ne règle pas reste absent.
		if (PICKED.test(role) || channelKey(f, role) in values)
			next[channelKey(f, role)] = Math.round(v * scale);
	return next;
}

/** Entre dans la mémoire, éteint : rien ne s'allume d'un coup pendant qu'on regarde les projecteurs.
 *  Une lyre n'y gagne pas de position, elle partirait en butée. */
export function add(f: Fixture, values: Values, hues: Hues): Values {
	if (!hasLevel(f))
		return {
			...values,
			...Object.fromEntries(Object.keys(f.roles).map((r) => [channelKey(f, r), 0]))
		};
	const next = setLevel(f, values, hues, 0);
	return hasDimmer(f) && colors(f).length > 0 ? setColor(f, next, hues, '#ffffff') : next;
}

export function remove(f: Fixture, values: Values): Values {
	const gone = new Set(Object.keys(f.roles).map((r) => channelKey(f, r)));
	return Object.fromEntries(Object.entries(values).filter(([key]) => !gone.has(key)));
}

/** La couleur d'une pastille : la teinte à pleine lumière et l'intensité de 0 à 1. */
export function look(f: Fixture, values: Values): { hue: string; level: number } {
	const roles = Object.keys(f.roles).filter((r) => channelKey(f, r) in values);
	const state: Record<number, number[]> = { [f.device_id]: [] };
	for (const r of roles)
		state[f.device_id][f.base_channel + f.roles[r] - 1] = values[channelKey(f, r)];
	// Une guirlande : son ampoule la plus vive.
	const suffixes = new Set(roles.map((r) => COLOR.exec(r)?.[2] ?? ''));
	let best = { hue: 'rgb(0, 0, 0)', level: 0 };
	for (const suffix of suffixes) {
		const cell: Record<string, number> = {};
		for (const r of roles) {
			const color = COLOR.exec(r);
			if (r === 'dimmer') cell.dimmer = f.roles[r];
			else if (color && (color[2] ?? '') === suffix) cell[color[1]] = f.roles[r];
		}
		const beam = liveFixtureBeam({ ...f, roles: cell }, state);
		if (beam && beam.level > best.level) best = beam;
	}
	return best;
}

/** La couleur à montrer dans le sélecteur, `#rrggbb` à pleine intensité. */
export function colorOf(f: Fixture, values: Values, hues: Hues): string {
	const full = hue(f, values, hues);
	const lit = look(
		{ ...f, roles: Object.fromEntries(colors(f).map((r) => [r, f.roles[r]])) },
		Object.fromEntries(Object.entries(full).map(([r, v]) => [channelKey(f, r), v]))
	);
	return (
		'#' +
		lit.hue
			.slice(4, -1)
			.split(',')
			.map((c) => Number(c).toString(16).padStart(2, '0'))
			.join('')
	);
}

/** Ce qu'il faut enregistrer quand la mémoire a pu changer ailleurs depuis l'ouverture (un pad
 *  *Corriger une mémoire*, le simulateur) : la version du serveur, plus les seuls canaux changés ici. */
export function merge(opened: Values, mine: Values, server: Values): Values {
	const out = { ...server };
	for (const key of new Set([...Object.keys(opened), ...Object.keys(mine)])) {
		if (opened[key] === mine[key]) continue;
		if (key in mine) out[key] = mine[key];
		else delete out[key];
	}
	return out;
}

export const same = (a: Values, b: Values) =>
	Object.keys(a).length === Object.keys(b).length && Object.keys(a).every((k) => a[k] === b[k]);

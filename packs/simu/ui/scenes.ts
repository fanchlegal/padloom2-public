// Un tableau gardé est une mémoire (`scene`) du projet padloom2 : ses niveaux sont ceux de la
// mémoire `scene_id`. Ici, la logique pure : du tableau aux canaux DMX (par les fixtures du
// patch) et retour, et la réconciliation « qui a bougé gagne », canal par canal. Aucune
// dépendance à Svelte ni à l'API : se teste avec `node --test packs/simu/ui/scenes.test.mjs`.

import type { Cue, Garland } from '../engine/types';
import { isGarland, type Light, type PatchFixture } from './patch.ts';

/** Un canal d'une mémoire padloom2. */
export interface Entry {
	device_id: number;
	channel: number;
	value: number;
}

/** Une mémoire telle que la liste `GET /api/entities/scene`. */
export interface PatchScene {
	id: number;
	name: string;
	entries: Entry[];
}

/** Dernières valeurs lues de padloom2, par mémoire : son nom et ses canaux (`univers:canal`). */
export type SeenScenes = Map<number, { n: string; ch: Map<string, number> }>;

const key = (device: number, channel: number) => `${device}:${channel}`;
const RGB = ['red', 'green', 'blue'];
/** De 0-255 à un niveau en % : au dixième, ce qui redonne toujours le même octet. */
const pct = (v: number) => Math.round((v * 1000) / 255) / 10;
const hex = (v: number) => v.toString(16).padStart(2, '0');

const owner = (f: Light, patch: Map<number, PatchFixture>) =>
	f.fixture_id == null ? undefined : patch.get(f.fixture_id);
const at = (p: PatchFixture, role: string) =>
	p.roles[role] == null ? null : key(p.device_id, p.base_channel + p.roles[role]);
const byte = (h: string, i: number) => parseInt(h.slice(1 + 2 * i, 3 + 2 * i), 16);

/** Couleur d'après trois canaux R, V, B (`null` : rôle absent, la composante de `old` reste),
 * pour un niveau `m` (le plus fort des trois sans `dimmer`, 255 avec). */
const colorOf = (vs: (number | null)[], m: number, old: string) =>
	'#' +
	vs
		.map((v, i) =>
			v != null ? hex(Math.min(255, Math.round((v * 255) / m))) : old.slice(1 + 2 * i, 3 + 2 * i)
		)
		.join('');

/** Niveaux et couleurs d'une guirlande dans un tableau, créés au besoin. */
const bulbs = (c: Cue, g: Garland) => (c.g[g.id] ??= { l: [] });
const bulbColor = (c: Cue, g: Garland, i: number) => c.g[g.id]?.c?.[i] || g.c[i] || '#ffffff';

/**
 * Les canaux qu'un tableau donne, pour chaque projecteur au patch. Le niveau va sur `dimmer`.
 * La couleur d'un PAR LED va sur `red`, `green`, `blue` : pleine s'il a un `dimmer`, sinon
 * multipliée par le niveau (un PAR LED à 3 canaux n'a que ses couleurs pour baisser). Un rôle
 * que la fixture n'a pas est laissé de côté, les autres rôles (stroboscope, mode…) ne sont pas
 * touchés. Une guirlande est faite comme d'autant de PAR LED sans `dimmer` que d'ampoules :
 * `red_1`, `green_1`, `blue_1` pour la première, et ainsi de suite (couleur × niveau).
 */
export function channels(
	c: Cue,
	fx: Light[],
	patch: Map<number, PatchFixture>
): Map<string, number> {
	const out = new Map<string, number>();
	for (const f of fx) {
		const p = owner(f, patch);
		if (!p) continue;
		if (isGarland(f)) {
			for (let i = 0; i < f.nb; i++) {
				const l = (c.g[f.id]?.l[i] || 0) / 100,
					h = bulbColor(c, f, i);
				RGB.forEach((r, k) => {
					const ch = at(p, `${r}_${i + 1}`);
					if (ch) out.set(ch, Math.round(byte(h, k) * l));
				});
			}
			continue;
		}
		const d = at(p, 'dimmer'),
			l = (c.lv[f.id] || 0) / 100;
		if (d) out.set(d, Math.round(l * 255));
		if (f.t != 'led') continue;
		const h = c.co[f.id] || '#ffffff';
		RGB.forEach((r, i) => {
			const k = at(p, r),
				v = byte(h, i);
			if (k) out.set(k, d ? v : Math.round(v * l));
		});
	}
	return out;
}

/** Réécrit dans le tableau les canaux `changed` (valeurs prises dans `ch`). */
export function apply(
	c: Cue,
	fx: Light[],
	patch: Map<number, PatchFixture>,
	ch: Map<string, number>,
	changed: Set<string>
): void {
	for (const f of fx) {
		const p = owner(f, patch);
		if (!p) continue;
		if (isGarland(f)) {
			for (let i = 0; i < f.nb; i++) {
				const ks = RGB.map((r) => at(p, `${r}_${i + 1}`));
				if (!ks.some((k) => k && changed.has(k))) continue;
				// Comme un PAR LED sans `dimmer` : niveau = le plus fort des trois, exact.
				const vs = ks.map((k) => (k ? ch.get(k)! : null)),
					m = Math.max(0, ...vs.map((v) => v ?? 0)),
					s = bulbs(c, f);
				for (let j = s.l.length; j < f.nb; j++) s.l[j] = 0;
				s.l[i] = (m * 100) / 255;
				if (!m) continue;
				s.c ??= Array.from({ length: f.nb }, (_, j) => bulbColor(c, f, j));
				s.c[i] = colorOf(vs, m, bulbColor(c, f, i));
			}
			continue;
		}
		const d = at(p, 'dimmer');
		if (d && changed.has(d)) c.lv[f.id] = pct(ch.get(d)!);
		const ks = f.t == 'led' ? RGB.map((r) => at(p, r)) : [];
		if (!ks.some((k) => k && changed.has(k))) continue;
		const old = c.co[f.id] || '#ffffff',
			vs = ks.map((k) => (k ? ch.get(k)! : 0));
		// Sans `dimmer`, le niveau est le plus fort des trois, la couleur ce qui reste une fois
		// divisé par lui ; tout éteint : niveau 0, couleur inchangée. Niveau exact, pas au
		// dixième : la couleur, arrondie à l'octet, le multiplie, et l'arrondi du niveau
		// suffirait à décaler un canal d'un cran au tour suivant (testé sur toutes les valeurs).
		const m = d ? 255 : Math.max(...vs);
		if (!d) c.lv[f.id] = (m * 100) / 255;
		if (m > 0)
			c.co[f.id] = colorOf(
				ks.map((k, i) => (k ? vs[i] : null)),
				m,
				old
			);
	}
}

/**
 * Les canaux d'une mémoire pour un PAR LED qui passe de l'ancien défaut (intensité, R, V, B à
 * partir de `base`) à R, V, B sans intensité : chaque couleur multipliée par l'intensité, le
 * canal libéré retiré. Ce que la console a enregistré garde son sens. Rend `null` si la
 * mémoire n'a aucun canal de ce projecteur. Un canal absent vaut 0, comme partout.
 */
export function dropDimmer(entries: Entry[], device: number, base: number): Entry[] | null {
	const mine = (e: Entry) => e.device_id === device && e.channel >= base && e.channel <= base + 3;
	if (!entries.some(mine)) return null;
	const v = (ch: number) =>
		entries.find((e) => e.device_id === device && e.channel === ch)?.value ?? 0;
	const d = v(base);
	return [
		...entries.filter((e) => !mine(e)),
		...[1, 2, 3].map((i) => ({
			device_id: device,
			channel: base + i - 1,
			value: Math.round((v(base + i) * d) / 255)
		}))
	];
}

export const toEntries = (ch: Map<string, number>): Entry[] =>
	[...ch].map(([k, value]) => {
		const [device_id, channel] = k.split(':').map(Number);
		return { device_id, channel, value };
	});

/**
 * Accorde les tableaux gardés avec les mémoires du projet.
 *
 * Canal par canal (et pour le nom) : si padloom2 a changé depuis la dernière lecture (`seen`),
 * sa valeur gagne et passe dans le tableau ; sinon une différence vient du simulateur et part
 * vers la mémoire. Un canal absent de la mémoire vaut 0. Les canaux de la mémoire qu'aucun
 * projecteur du simulateur ne donne sont gardés tels quels.
 *
 * Un brouillon n'a pas de mémoire. Une mémoire disparue laisse le tableau *sans mémoire*
 * (`sm`) ; une mémoire déjà prise par un tableau précédent (copie) le laisse sans lien, à
 * recréer. `made` retient la mémoire de chaque tableau (par son `id`) : un tableau qui a perdu
 * son lien par une annulation (⌘Z) le retrouve au lieu d'en créer une autre. Modifie `cues`,
 * `seen` et `made` ; rend les mémoires à réécrire et les tableaux à qui en créer une.
 */
export function reconcileScenes(
	cues: Cue[],
	fx: Light[],
	fixtures: PatchFixture[],
	scenes: PatchScene[],
	seen: SeenScenes,
	made: Map<string, number> = new Map()
): { push: PatchScene[]; create: Cue[] } {
	const patch = new Map(fixtures.map((p) => [p.id, p]));
	const byId = new Map(scenes.map((s) => [s.id, s]));
	const taken = new Set<number>();
	const push: PatchScene[] = [],
		create: Cue[] = [];
	for (const c of cues) {
		if (c.br) {
			delete c.scene_id;
			continue;
		}
		if (c.scene_id == null && !c.sm && byId.has(made.get(c.id)!)) c.scene_id = made.get(c.id);
		const s = c.scene_id == null ? undefined : byId.get(c.scene_id);
		if (c.scene_id != null && !s) c.sm = true;
		if (!s || taken.has(s.id)) {
			delete c.scene_id;
			if (!c.sm) create.push(c);
			continue;
		}
		taken.add(s.id);
		made.set(c.id, s.id);
		const old = seen.get(s.id),
			remote = new Map(s.entries.map((e) => [key(e.device_id, e.channel), e.value])),
			local = channels(c, fx, patch),
			changed = new Set<string>();
		if (!old || old.n !== s.name) c.n = s.name;
		for (const [k, v] of local) {
			const r = remote.get(k) ?? 0;
			if ((!old || (old.ch.get(k) ?? 0) !== r) && v !== r) {
				local.set(k, r);
				changed.add(k);
			}
		}
		apply(c, fx, patch, local, changed);
		if (c.n !== s.name || [...local].some(([k, v]) => (remote.get(k) ?? 0) !== v)) {
			for (const [k, v] of local) remote.set(k, v);
			push.push({ id: s.id, name: c.n, entries: toEntries(remote) });
		}
		seen.set(s.id, { n: c.n, ch: remote });
	}
	for (const id of seen.keys()) if (!byId.has(id)) seen.delete(id);
	return { push, create };
}

/** Le curseur unique d'une guirlande : la ligne montre l'ampoule la plus forte, et la régler
 * met toutes les ampoules à l'échelle, en gardant leurs écarts (en proportion). `base` : les
 * niveaux au début du geste, pour que passer par 0 ne les perde pas. Tout à 0 : tout à `v`. */
export function scaleAll(base: number[], v: number): number[] {
	const m = Math.max(0, ...base);
	return base.map((b) => (m ? Math.round((b * v) / m) : v));
}

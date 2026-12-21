// Un projecteur du simulateur est une fixture du projet padloom2 (`fixture_id`). Ici, la
// logique pure de la liaison : quels rôles DMX selon le type, et la réconciliation entre le
// projet ouvert et la liste des fixtures. Aucune dépendance à Svelte ni à l'API : se teste
// avec `node --test packs/simu/ui/patch.test.mjs`.

import type { Fixture, FixtureKind, Garland } from '../engine/types';

/** Une fixture telle que la liste `GET /api/entities/fixture`. */
export interface PatchFixture {
	id: number;
	name: string;
	device_id: number;
	base_channel: number;
	roles: Record<string, number>;
	category: string | null;
}

/** Ce qui peut être une fixture du projet : un projecteur ou une guirlande. */
export type Light = Fixture | Garland;
export const isGarland = (l: Light): l is Garland => 'nb' in l;
/** Projecteurs et guirlandes d'un spectacle, dans une seule liste. */
export const lights = (P: { fx: Fixture[]; gu: Garland[] }): Light[] => [...P.fx, ...P.gu];

/** Catégorie écrite sur la fixture d'une guirlande. */
export const GARLAND = 'Guirlande';

/** Rôles d'une guirlande : rouge, vert, bleu de chaque ampoule, ampoules numérotées à partir de
 * 1 (`red_1`, `green_1`, `blue_1`, `red_2`…), à la suite. */
export function garlandRoles(nb: number): Record<string, number> {
	const r: Record<string, number> = {};
	for (let i = 0; i < nb; i++)
		['red', 'green', 'blue'].forEach((c, k) => (r[`${c}_${i + 1}`] = 3 * i + k));
	return r;
}

/** Nombre d'ampoules d'une fixture de guirlande (0 si ce n'en est pas une). */
export const bulbsOf = (roles: Record<string, number>): number => {
	let n = 0;
	while (`red_${n + 1}` in roles) n++;
	return n;
};

/** Dernières valeurs lues de padloom2, par fixture : ce qui permet de savoir de quel côté une
 * différence vient. */
export type Seen = Map<number, { n: string; ad: number }>;

/** Rôles d'un appareil neuf : l'intensité seule, ou rouge, vert, bleu sans intensité pour un
 * PAR LED (le cas courant des PAR LED à 3 canaux ; un modèle multi-canaux se règle dans
 * *Projecteurs*). */
export function rolesFor(t: FixtureKind): Record<string, number> {
	return t == 'led' ? { red: 0, green: 1, blue: 2 } : { dimmer: 0 };
}

/** L'ancien défaut d'un PAR LED (avant le 19/12/2026), toujours traité comme un défaut. */
const OLD_LED = { dimmer: 0, red: 1, green: 2, blue: 3 };

const same = (a: Record<string, number>, b: Record<string, number>) =>
	JSON.stringify(Object.entries(a).sort()) === JSON.stringify(Object.entries(b).sort());
const isDefault = (t: FixtureKind, roles: Record<string, number>) =>
	same(roles, rolesFor(t)) || (t == 'led' && same(roles, OLD_LED));

/** Les PAR LED que le simulateur a créés avec l'ancien défaut à 4 canaux, à ramener à 3 :
 * liés à un PAR LED du simulateur, rôles exactement l'ancien défaut, catégorie « PAR LED »
 * (celle que le simulateur écrit). Un PAR 4 canaux déclaré dans padloom2 avec cette même
 * catégorie et accroché ici ne se distingue pas : il serait ramené aussi. */
export function oldLeds(fx: Fixture[], patch: PatchFixture[]): PatchFixture[] {
	const leds = new Set(fx.filter((f) => f.t == 'led').map((f) => f.fixture_id));
	return patch.filter((p) => leds.has(p.id) && same(p.roles, OLD_LED) && p.category === 'PAR LED');
}

/** Rôles à écrire quand on change le type d'un projecteur dans le simulateur, ou `null` pour
 * n'y pas toucher : des rôles réglés dans padloom2 (un autre mode DMX) font foi. */
export function retypeRoles(
	from: FixtureKind,
	to: FixtureKind,
	roles: Record<string, number>
): Record<string, number> | null {
	return isDefault(from, roles) && !same(roles, rolesFor(to)) ? rolesFor(to) : null;
}

/** Type d'un projecteur accroché depuis le patch : un PAR LED s'il a rouge, vert et bleu. */
export const kindOf = (roles: Record<string, number>): FixtureKind =>
	['red', 'green', 'blue'].every((r) => r in roles) ? 'led' : 'pc';

/** Nombre de canaux occupés par une fixture, d'après ses rôles. */
export const footprint = (p: PatchFixture): number => Math.max(0, ...Object.values(p.roles)) + 1;

/** Circuits d'un projecteur ou d'une guirlande hors patch : l'intensité, R V B pour un PAR LED,
 * R V B par ampoule pour une guirlande. */
export const width = (l: Light): number => (isGarland(l) ? 3 * l.nb : l.t == 'led' ? 3 : 1);

/** Premier canal libre d'un univers : après les fixtures de cet univers (guirlandes comprises)
 * et les projecteurs ou guirlandes hors patch (qui n'ont pas d'univers et comptent partout). */
export function freeAddress(
	patch: PatchFixture[],
	device: number,
	fx: Fixture[],
	gu: Garland[]
): number {
	let m = 1;
	for (const p of patch) if (p.device_id === device) m = Math.max(m, p.base_channel + footprint(p));
	for (const f of [...fx, ...gu]) if (f.fixture_id == null) m = Math.max(m, f.ad + width(f));
	return Math.min(m, 512);
}

/** Adresse où mettre au patch `n` canaux voulus à `ad` : `ad` si la plage est libre dans cet
 * univers, sinon le premier canal libre après ses fixtures (une guirlande d'un ancien fichier,
 * adressée à 1 canal par ampoule, en chevaucherait une autre à 3). */
export function placeAt(patch: PatchFixture[], device: number, ad: number, n: number): number {
	const mine = patch.filter((p) => p.device_id === device);
	const clash = mine.some((p) => ad < p.base_channel + footprint(p) && p.base_channel < ad + n);
	if (!clash) return ad;
	return Math.min(512, Math.max(1, ...mine.map((p) => p.base_channel + footprint(p))));
}

/**
 * Accorde les projecteurs et guirlandes liés avec la liste des fixtures du projet.
 *
 * Pour le nom et l'adresse : si padloom2 a changé depuis la dernière lecture (`seen`), sa valeur
 * gagne ; sinon une différence vient du simulateur et part vers padloom2. Une fixture disparue
 * (ou déjà prise par un projecteur précédent) délie le projecteur, qui garde sa place et sa
 * dernière adresse. Modifie `fx` et `seen` ; rend les fixtures à réécrire.
 */
export function reconcile(fx: Light[], patch: PatchFixture[], seen: Seen): PatchFixture[] {
	const byId = new Map(patch.map((p) => [p.id, p]));
	const taken = new Set<number>();
	const push: PatchFixture[] = [];
	for (const f of fx) {
		if (f.fixture_id == null) continue;
		const p = byId.get(f.fixture_id);
		if (!p || taken.has(p.id)) {
			f.fixture_id = null;
			continue;
		}
		taken.add(p.id);
		const s = seen.get(p.id);
		if (!s || s.n !== p.name) f.n = p.name;
		if (!s || s.ad !== p.base_channel) f.ad = p.base_channel;
		if (f.n !== p.name || f.ad !== p.base_channel)
			push.push({ ...p, name: f.n, base_channel: f.ad });
		seen.set(p.id, { n: f.n, ad: f.ad });
	}
	for (const id of seen.keys()) if (!byId.has(id)) seen.delete(id);
	return push;
}

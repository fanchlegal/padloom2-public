// Les salles (SIMU-07) : une fiche de salle est un modèle — plateau, accroche de base,
// adresses — rangé hors projet. La poser dans un spectacle la **copie**, sans lien vivant.
// Ici, la logique pure : la fiche d'après le spectacle, le spectacle d'après la fiche, et la
// réécriture des mémoires sur la nouvelle accroche. Aucune dépendance à Svelte ni à l'API : se
// teste avec `node --test packs/simu/ui/rooms.test.mjs`.

import type { Fixture, Garland, Project } from '../engine/types';
import { lights, type Light, type PatchFixture } from './patch.ts';
import { channels, toEntries, type Entry } from './scenes.ts';

/** Une fiche de salle, telle que la valide `schema.Room`. */
export interface Room {
	nom: string;
	W: number;
	D: number;
	H: number;
	sol: Project['sol'];
	fond: Project['fond'];
	/** L'accroche : des projecteurs sans `fixture_id` (une salle n'appartient à aucun projet). */
	fx: Fixture[];
	/** Les guirlandes, de même (absent d'une fiche enregistrée avant le 19/12/2026 : le
	 * spectacle garde alors les siennes). */
	gu?: Garland[];
	/** Rôles DMX de chaque projecteur (par son `id`), s'il en avait au patch. */
	roles: Record<string, Record<string, number>>;
}

const copy = <X>(o: X): X => JSON.parse(JSON.stringify(o));

/** La fiche de salle d'après le spectacle ouvert : son plateau, son accroche et ses adresses
 * (et les rôles des projecteurs au patch, pour garder un mode DMX réglé à la main). */
export function roomOf(P: Project, nom: string, patch: PatchFixture[]): Room {
	const byId = new Map(patch.map((p) => [p.id, p]));
	const roles: Room['roles'] = {};
	const strip = <L extends Light>(f: L): L => {
		const { fixture_id, ...rest } = copy(f);
		const p = fixture_id == null ? undefined : byId.get(fixture_id);
		if (p) rest.ad = p.base_channel;
		return rest as L;
	};
	const fx = P.fx.map((f) => {
		const p = f.fixture_id == null ? undefined : byId.get(f.fixture_id);
		if (p) roles[f.id] = { ...p.roles };
		return strip(f);
	});
	return { nom, W: P.W, D: P.D, H: P.H, sol: P.sol, fond: P.fond, fx, gu: P.gu.map(strip), roles };
}

/**
 * Le spectacle posé dans une salle : plateau et accroche (projecteurs et guirlandes) de la
 * fiche, tout le reste (décor, cadrage, tableaux, intentions) du spectacle.
 *
 * Un projecteur est **toujours là** s'il porte le même nom dans les deux accroches (le premier
 * de ce nom, une seule fois) : chaque tableau lui garde son niveau et sa couleur, et sa fixture
 * du projet est reprise (`reuse`, id du nouveau projecteur → fixture), pour que les pads qui la
 * visent marchent encore. Un projecteur neuf part éteint. Les fixtures des projecteurs qui ne
 * sont plus là sont rendues dans `drop`. Les guirlandes suivent la même règle (clé `g:<id>`
 * dans `reuse`) ; une fiche sans guirlandes laisse celles du spectacle telles quelles.
 */
export function pose(
	P: Project,
	room: Room
): { doc: Project; reuse: Map<number | string, number>; drop: number[] } {
	const doc = copy(P),
		fx = copy(room.fx),
		old = [...P.fx],
		match = new Map<number, Fixture>(),
		reuse = new Map<number | string, number>();
	for (const f of fx) {
		delete f.fixture_id;
		const i = old.findIndex((o) => o.n === f.n);
		if (i < 0) continue;
		const o = old.splice(i, 1)[0];
		match.set(f.id, o);
		if (o.fixture_id != null) reuse.set(f.id, o.fixture_id);
	}
	for (const c of doc.cues) {
		const lv: Project['cues'][0]['lv'] = {},
			co: Project['cues'][0]['co'] = {};
		for (const f of fx) {
			const o = match.get(f.id);
			lv[f.id] = o ? (c.lv[o.id] ?? 0) : 0;
			if (o && f.t == 'led' && c.co[o.id]) co[f.id] = c.co[o.id];
		}
		c.lv = lv;
		c.co = co;
	}
	Object.assign(doc, { W: room.W, D: room.D, H: room.H, sol: room.sol, fond: room.fond, fx });
	if (room.gu) {
		const gu = copy(room.gu),
			oldG = [...P.gu],
			gm = new Map<string, Garland>();
		for (const g of gu) {
			delete g.fixture_id;
			const i = oldG.findIndex((o) => o.n === g.n);
			if (i < 0) continue;
			const o = oldG.splice(i, 1)[0];
			gm.set(g.id, o);
			if (o.fixture_id != null) reuse.set('g:' + g.id, o.fixture_id);
		}
		for (const c of doc.cues) {
			const old = c.g,
				g: Project['cues'][0]['g'] = {};
			for (const q of gu) {
				const o = gm.get(q.id);
				g[q.id] = o && old[o.id] ? old[o.id] : { l: Array(q.nb).fill(0) };
			}
			c.g = g;
		}
		doc.gu = gu;
	}
	doc.salle = room.nom;
	const kept = new Set(reuse.values());
	const drop = lights(room.gu ? P : { fx: P.fx, gu: [] })
		.map((f) => f.fixture_id)
		.filter((id): id is number => id != null && !kept.has(id));
	return { doc, reuse, drop };
}

/** Canaux (`univers:canal`) que les projecteurs et guirlandes `fx` occupent, d'après leurs fixtures. */
export function usedKeys(fx: Light[], patch: Map<number, PatchFixture>): Set<string> {
	const out = new Set<string>();
	for (const f of fx) {
		const p = f.fixture_id == null ? undefined : patch.get(f.fixture_id);
		if (p) for (const r of Object.values(p.roles)) out.add(`${p.device_id}:${p.base_channel + r}`);
	}
	return out;
}

/**
 * La mémoire d'un tableau gardé, réécrite sur la nouvelle accroche : les canaux de l'ancienne
 * accroche (`oldKeys`) n'ont plus de sens et partent ; ceux de la nouvelle prennent les niveaux
 * du tableau ; les canaux que le simulateur ne montre pas (une machine à fumée réglée à la
 * console) restent tels quels.
 */
export function rewrite(
	entries: Entry[],
	oldKeys: Set<string>,
	c: Project['cues'][0],
	fx: Light[],
	patch: Map<number, PatchFixture>
): Entry[] {
	const ch = channels(c, fx, patch);
	const others = entries.filter((e) => {
		const k = `${e.device_id}:${e.channel}`;
		return !oldKeys.has(k) && !ch.has(k);
	});
	return [...others, ...toEntries(ch)];
}

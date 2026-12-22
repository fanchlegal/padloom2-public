// L'état de l'éditeur : le projet ouvert, ce qui est sélectionné, l'historique (annuler /
// rétablir) et l'enregistrement automatique dans le projet padloom2.
//
// Le projet est un `$state` profond : les composants le modifient directement (comme le
// prototype modifiait `P`), et le moteur lit le même objet à chaque image.

import { SvelteSet } from 'svelte/reactivity';
import { showUrl, simuApi } from '../api';
import { BC, T } from '../engine/catalog';
import { cl } from '../engine/math';
import type {
	Camera,
	Cue,
	Fixture,
	FixtureKind,
	Garland,
	Item,
	ItemKind,
	Project
} from '../engine/types';
import { movable } from './pick';

/** Qui passe devant à égalité dans `pick.ts` : `mon` sur le plan (les projecteurs), `tab` en
 * Vue 3D (les personnages). Plus un temps de l'interface depuis SIMU-UX-1 : la page le règle
 * d'après Plan | Vue 3D. Tout objet se glisse dans les deux (SIMU-UX-2). */
export type Time = 'mon' | 'tab' | 'env';
/** `ok` : le fichier est à jour ; `modifie` : un enregistrement va partir ; `envoi` : il est en
 * route ; `erreur` : le dernier a échoué (le message dit pourquoi). */
export type SaveState = 'ok' | 'modifie' | 'envoi' | 'erreur';

const AUTOSAVE_MS = 800;
const HISTORY = 100;

export const clone = <X>(o: X): X => JSON.parse(JSON.stringify(o));

/** Un projecteur neuf, aux réglages du prototype. */
export const newFixture = (
	id: number,
	t: FixtureKind,
	n: string,
	p: number[],
	v: number[],
	a: number,
	g: string,
	ad: number
): Fixture => ({
	id,
	t,
	n,
	x: p[0],
	y: p[1],
	z: p[2],
	tx: v[0],
	ty: v[1],
	tz: v[2],
	a,
	g,
	ad,
	rot: 0,
	net: t == 'dec' ? 70 : 30,
	c: [0, 0, 0, 0]
});

/** Nom affiché de chaque sorte d'élément du plateau. */
export const ITEMS: Record<ItemKind, string> = {
	perso: 'Personnage',
	table: 'Table',
	chaise: 'Chaise',
	cube: 'Praticable',
	rhino: 'Tête de rhinocéros',
	modele: 'Objet importé'
};

/** Circuits occupés par un projecteur : l'intensité, ou R, V, B pour un PAR LED. */
export const dmxUsed = (f: Fixture): number => (f.t == 'led' ? 3 : 1);
export const nid = (a: { id: number }[]): number => a.reduce((m, x) => Math.max(m, x.id), 0) + 1;

/** Nom affiché d'un tableau : la variante n'apparaît que si le nom est partagé. */
export const cueLabel = (P: Project, c: Cue): string =>
	c.n + (P.cues.filter((d) => d.n == c.n).length > 1 ? ' ' + c.v : '');

/** Les variantes d'un même tableau (lui compris). */
export const group = (P: Project, c: Cue): Cue[] =>
	P.cues.filter((q) => (q.de ?? q.id) === (c.de ?? c.id));

/** Les mémoires, chacune avec ses variantes, dans l'ordre de leur première apparition. */
export function groups(P: Project): Cue[][] {
	const m = new Map<string, Cue[]>();
	for (const q of P.cues) {
		const g = m.get(q.de ?? q.id);
		if (g) g.push(q);
		else m.set(q.de ?? q.id, [q]);
	}
	return [...m.values()];
}

/** Un identifiant de tableau libre (`t7`). */
export function cueId(P: Project): string {
	let n = P.cues.length + 1;
	while (P.cues.some((q) => q.id === 't' + n)) n++;
	return 't' + n;
}

/** Fait de `c` la variante gardée (jouée) de son tableau ; les autres passent en brouillon.
 * La mémoire du tableau passe à `c` : les pads qui la rappellent jouent désormais `c`. */
export function keep(P: Project, c: Cue): void {
	const was = group(P, c).find((q) => !q.br);
	if (was && was !== c) {
		c.scene_id = was.scene_id;
		if (was.sm) c.sm = true;
		else delete c.sm;
		delete was.scene_id;
		delete was.sm;
	}
	for (const q of group(P, c)) {
		if (q === c) delete q.br;
		else q.br = true;
	}
}

/** Sur ce poste, la mémoire choisie dans l'éditeur (son id) : la page de régie s'ouvre dessus. */
export const cueKey = (pid: number) => 'simu.memoire.' + pid;

export class Editor {
	P = $state<Project>(null!);
	/** Projet padloom2 dont le spectacle est ouvert (0 : aucun). */
	pid = $state(0);
	cur = $state(0);
	time = $state<Time>('mon');
	/** Projecteur, élément, guirlande et ampoules sélectionnés. */
	sF = $state<number | null>(null);
	sI = $state<number | null>(null);
	sG = $state(0);
	sB = new SvelteSet<number>();
	/** Dernier objet touché sur l'image ou le plan (`f7`, `i3`, `g0`) : dit quelle guirlande
	 * est choisie, pour que re-cliquer passe à l'objet suivant (`pick.ts`). */
	got = $state<string | null>(null);
	plan = $state(true);
	solo = $state<number | null>(null);
	/** Caméra de la vue en cours ; l'export suit `P.cam`. */
	V = $state<Camera>({ az: 0, el: 1, d: 11.2, ty: 1.95 });
	save = $state<SaveState>('ok');
	saveError = $state('');
	savedAt = $state('');
	canUndo = $state(false);
	canRedo = $state(false);
	/** Lumières cachées sur le plan (`f7`, `gA`), gardées sur ce poste par projet. */
	hidden = new SvelteSet<string>();
	/** Lumières éteintes pour regarder en Vue 3D, le temps de la session : ni la mémoire, ni la
	 * console, ni les exports n'en savent rien. */
	off = new SvelteSet<string>();
	/** L'ajout de la palette en cours de glisser (`Palette.svelte`), lâché par `drop`. */
	drag: (() => unknown) | null = null;

	private last = '';
	private saved = '';
	private undoS: string[] = [];
	private redoS: string[] = [];
	private timer: ReturnType<typeof setTimeout> | undefined;

	get C(): Cue {
		return this.P.cues[this.cur];
	}
	get F(): Fixture | undefined {
		return this.P.fx.find((f) => f.id === this.sF);
	}

	/** Ouvre le spectacle (déjà enregistré) du projet `pid`. */
	open(pid: number, p: Project): void {
		clearTimeout(this.timer);
		this.pid = pid;
		this.P = p;
		this.off.clear();
		this.hidden.clear();
		for (const k of JSON.parse(localStorage.getItem(this.hideKey()) ?? '[]')) this.hidden.add(k);
		this.cur = Math.max(
			0,
			p.cues.findIndex((c) => c.id === localStorage.getItem(cueKey(pid)))
		);
		this.V = { ...p.cam };
		this.clearSelection();
		this.solo = null;
		this.plan = this.time == 'mon';
		this.last = this.saved = JSON.stringify(p);
		this.undoS = [];
		this.redoS = [];
		this.history();
		this.save = 'ok';
	}

	private hideKey = () => 'simu.plan.cachees.' + this.pid;
	/** Enregistre sur ce poste les lumières cachées du plan (jamais dans le fichier). */
	keepHidden(): void {
		localStorage.setItem(this.hideKey(), JSON.stringify([...this.hidden]));
	}

	/** L'objet choisi, au sens de `pick.ts` : projecteur, sinon élément, sinon guirlande touchée. */
	get held(): string | null {
		if (this.sF != null) return 'f' + this.sF;
		if (this.sI != null) return 'i' + this.sI;
		return this.got === 'g' + this.sG ? this.got : null;
	}

	/** Choisit un objet touché sur l'image ou le plan (lui seul) ; ne change pas d'onglet. */
	choose(o: string): void {
		const n = +o.slice(1);
		this.sF = this.sI = null;
		this.got = o;
		if (o[0] == 'f') this.sF = n;
		else if (o[0] == 'i') this.sI = n;
		if (o[0] != 'g' || this.sG !== n) this.sB.clear();
		if (o[0] == 'g') this.sG = n;
	}

	/** Ouvre ou referme la ligne d'un objet dans le panneau. */
	toggle(o: string): void {
		if (this.held !== o) return this.choose(o);
		this.sF = this.sI = null;
		this.got = null;
	}

	/** Ce qu'un glissé peut déplacer maintenant (`pick.ts`). */
	moves(k: string): boolean {
		return movable(this.time, k);
	}

	/** Plan ou Vue 3D ; règle avec ce que les gestes attrapent (`Time`). */
	setView(plan: boolean): void {
		this.plan = plan;
		this.time = plan ? 'mon' : 'tab';
	}

	/** Pose l'objet `o` (`f7`, `i3`, `g0`) au point (`x`, `z`) du sol, en mètres : un projecteur
	 * garde sa visée relative, une guirlande y est centrée, un élément y prend sa place dans la
	 * mémoire choisie (et y devient visible). */
	put(o: string | null, x: number, z: number): void {
		if (!o) return;
		const n = +o.slice(1),
			r = (v: number) => Math.round(v * 100) / 100;
		if (o[0] == 'i') {
			const p = this.C.pl[n];
			if (p) Object.assign(p, { x: r(x), z: r(z), on: 1 });
		} else if (o[0] == 'f') {
			const f = this.P.fx.find((f) => f.id === n);
			if (f)
				Object.assign(f, {
					tx: r(f.tx + x - f.x),
					tz: r(f.tz + z - f.z),
					x: r(x),
					z: r(z)
				});
		} else if (o[0] == 'g') {
			const g = this.P.gu[n];
			if (!g) return;
			const dx = x - (g.x1 + g.x2) / 2,
				dz = z - (g.z1 + g.z2) / 2;
			Object.assign(g, { x1: r(g.x1 + dx), x2: r(g.x2 + dx), z1: r(g.z1 + dz), z2: r(g.z2 + dz) });
		}
	}

	/** Lâcher d'un élément de la palette : il est créé (choisi), puis posé au point `at` (x, z) du
	 * plan. Sans `at` (Vue 3D), il garde sa place de départ, comme si on l'avait touché. */
	async drop(at?: [number, number]): Promise<void> {
		const add = this.drag;
		this.drag = null;
		if (!add) return;
		await add();
		if (at) this.put(this.held, ...at);
		this.commit();
	}

	clearSelection(): void {
		this.got = null;
		this.sF = this.sI = null;
		this.sG = 0;
		this.sB.clear();
	}

	/** Premier circuit libre après tous les projecteurs et guirlandes. */
	free(): number {
		let m = 1;
		for (const f of this.P.fx) m = Math.max(m, f.ad + dmxUsed(f));
		for (const g of this.P.gu) m = Math.max(m, g.ad + 3 * g.nb);
		return Math.min(m, 512);
	}

	go(i: number): void {
		if (i === this.cur) return;
		this.cur = i;
		// La page de régie (Direct ↗) suit la mémoire choisie ici, avant tout ordre de la console.
		localStorage.setItem(cueKey(this.pid), this.C.id);
	}

	/** Supprime une mémoire du spectacle, avec toutes ses variantes ; il en reste au moins une. */
	removeMemory(c: Cue): void {
		const gone = group(this.P, c),
			at = this.P.cues.indexOf(gone[0]),
			shown = this.C.id;
		if (gone.length === this.P.cues.length) return;
		for (const q of gone) this.P.cues.splice(this.P.cues.indexOf(q), 1);
		// Celle qu'on regardait reste choisie ; si c'est elle qui part, sa voisine.
		const i = this.P.cues.findIndex((q) => q.id === shown);
		this.cur = i >= 0 ? i : Math.min(at, this.P.cues.length - 1);
		localStorage.setItem(cueKey(this.pid), this.C.id);
	}

	/** Identifiant de la prochaine guirlande : la première lettre libre. */
	garlandId(): string {
		let id = 'A';
		while (this.P.gu.some((q) => q.id === id)) id = String.fromCharCode(id.charCodeAt(0) + 1);
		return id;
	}

	/** Un élément neuf, visible dans la mémoire choisie seulement ; choisi. `more` : ce qui est
	 * propre à un objet importé (nom, couleurs, modèle). */
	addItem(t: ItemKind, more: Partial<Item> = {}): void {
		const id = nid(this.P.it);
		this.P.it.push({
			id,
			t,
			n: ITEMS[t] + ' ' + id,
			c1: t == 'perso' ? '#5f7a6a' : '#8a8378',
			c2: '#33333a',
			...more
		});
		for (const q of this.P.cues)
			q.pl[id] = { x: 0, y: 0, z: -1.2, r: 0, on: q === this.C ? 1 : 0, p: 'debout' };
		this.choose('i' + id);
	}

	/** Pose dans la mémoire choisie un élément du spectacle qui n'y était pas, à sa dernière
	 * place dans cette mémoire ; choisi. */
	pose(id: number): void {
		const p = (this.C.pl[id] ??= { x: 0, y: 0, z: -1.2, r: 0, on: 1, p: 'debout' });
		p.on = 1;
		this.choose('i' + id);
	}

	/** Retire un élément de la mémoire choisie : il reste au spectacle, dans la palette. */
	retire(id: number): void {
		const p = this.C.pl[id];
		if (p) p.on = 0;
		if (this.sI === id) this.toggle('i' + id);
	}

	/** Une guirlande neuve de `nb` ampoules, allumée à 70 % dans le tableau courant seulement ;
	 * rend la guirlande, choisie. */
	addGarland(nb = 12, n = 'Guirlande ' + this.garlandId()): Garland {
		const id = this.garlandId();
		this.P.gu.push({
			id,
			n,
			nb,
			x1: -3.5,
			y1: 3.6,
			z1: -2.5,
			x2: 3.5,
			y2: 3.6,
			z2: -2.5,
			fl: 0.5,
			ad: this.free(),
			c: Array(nb).fill(BC[0])
		});
		for (const q of this.P.cues) q.g[id] = { l: Array(nb).fill(q === this.C ? 70 : 0) };
		this.choose('g' + (this.P.gu.length - 1));
		return this.P.gu[this.P.gu.length - 1];
	}

	addFixture(t: FixtureKind): void {
		const id = nid(this.P.fx);
		this.P.fx.push(
			newFixture(id, t, T[t].n + ' ' + id, [0, 4.6, -0.6], [0, 1, -2.5], 30, '', this.free())
		);
		for (const q of this.P.cues) q.lv[id] = 0;
		this.C.lv[id] = 70;
		this.choose('f' + id);
	}

	// ---------- Historique ----------

	/** Fait d'un changement en cours une étape d'annulation. Appelé à la fin d'un geste (saisie
	 * validée, glissé relâché, bouton) : un curseur qu'on fait glisser = une seule étape. */
	commit(): void {
		if (!this.P) return;
		const j = JSON.stringify(this.P);
		if (j === this.last) return;
		this.undoS.push(this.last);
		if (this.undoS.length > HISTORY) this.undoS.shift();
		this.redoS = [];
		this.last = j;
		this.history();
	}

	undo(): void {
		this.commit();
		const j = this.undoS.pop();
		if (j === undefined) return;
		this.redoS.push(this.last);
		this.restore(j);
	}

	redo(): void {
		const j = this.redoS.pop();
		if (j === undefined) return;
		this.undoS.push(this.last);
		this.restore(j);
	}

	/** Remplace le projet entier (retour à l'exemple, version restaurée) ; s'annule. */
	replace(p: Project): void {
		this.commit();
		this.undoS.push(this.last);
		this.redoS = [];
		this.restore(JSON.stringify(p));
		this.V = { ...p.cam };
	}

	private restore(j: string): void {
		this.last = j;
		this.P = JSON.parse(j);
		this.cur = cl(this.cur, 0, this.P.cues.length - 1);
		this.clearSelection();
		this.history();
	}

	private history(): void {
		this.canUndo = this.undoS.length > 0;
		this.canRedo = this.redoS.length > 0;
	}

	// ---------- Enregistrement ----------

	/** Le projet a changé (`j` : son JSON) : enregistrer bientôt. */
	changed(j: string): void {
		if (j === this.saved) {
			if (this.save === 'modifie') this.save = 'ok';
			return;
		}
		if (this.save !== 'envoi') this.save = 'modifie';
		clearTimeout(this.timer);
		this.timer = setTimeout(() => this.flush(), AUTOSAVE_MS);
	}

	/** Enregistre tout de suite ce qui ne l'est pas encore. */
	async flush(): Promise<void> {
		clearTimeout(this.timer);
		const j = JSON.stringify(this.P);
		if (j === this.saved || !this.pid) return;
		const pid = this.pid;
		this.save = 'envoi';
		try {
			const r = await simuApi.saveShow(pid, JSON.parse(j));
			if (pid !== this.pid) return;
			this.saved = j;
			this.savedAt = r.enregistre;
			this.saveError = '';
			this.save = JSON.stringify(this.P) === j ? 'ok' : 'modifie';
			if (this.save === 'modifie') this.timer = setTimeout(() => this.flush(), AUTOSAVE_MS);
		} catch (e) {
			this.save = 'erreur';
			this.saveError = (e as Error).message;
		}
	}

	/** À la fermeture de l'onglet : un dernier envoi qui survit à la page. */
	flushOnExit(): void {
		const j = this.P && JSON.stringify(this.P);
		if (!j || j === this.saved || !this.pid) return;
		fetch(showUrl(this.pid), {
			method: 'PUT',
			headers: { 'Content-Type': 'application/json' },
			body: j,
			keepalive: true
		});
	}
}

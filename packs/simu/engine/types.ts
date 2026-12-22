// Le document d'un projet, tel que le valide `packs/simu/schema.py` (v: 2). Les noms de champs
// courts sont ceux du prototype : les garder évite de réécrire le moteur et les fichiers déjà
// exportés.

export type Vec3 = number[];
export type FixtureKind = 'pc' | 'par' | 'dec' | 'led';
export type ItemKind = 'perso' | 'table' | 'chaise' | 'cube' | 'rhino' | 'modele';
export type Pose = 'debout' | 'robe' | 'fete' | 'assis' | 'prostre';
export type Floor = 'bois' | 'noir' | 'gris';
export type Back = 'velours' | 'toile' | 'cyclo';

export interface Camera {
	az: number;
	el: number;
	d: number;
	ty: number;
}

/** Projecteur : accroche (x, y, z), visée (tx, ty, tz), ouverture `a` en degrés, gélatine `g`. */
export interface Fixture {
	id: number;
	t: FixtureKind;
	n: string;
	x: number;
	y: number;
	z: number;
	tx: number;
	ty: number;
	tz: number;
	a: number;
	g: string;
	ad: number;
	rot: number;
	net: number;
	/** Couteaux gauche, droit, haut, bas, en %. */
	c: number[];
	/** La fixture du projet padloom2 que ce projecteur est : son univers et son adresse font
	 * foi, `ad` n'en est que le reflet. Absent ou `null` : hors patch. */
	fixture_id?: number | null;
}

export interface Garland {
	id: string;
	n: string;
	nb: number;
	x1: number;
	y1: number;
	z1: number;
	x2: number;
	y2: number;
	z2: number;
	/** Flèche, en mètres. */
	fl: number;
	/** Ancienne case « ampoules RVB » : lue dans les anciens fichiers, sans effet. Toute
	 * guirlande est en pixel, R, V, B par ampoule. */
	rgb?: boolean;
	/** Première adresse : reflet de celle de sa fixture, comme `Fixture.ad`. */
	ad: number;
	/** Couleur de chaque ampoule quand le tableau n'en donne pas. */
	c: string[];
	/** La fixture du projet que cette guirlande est (rôles `red_1`, `green_1`, `blue_1`…).
	 * Absent ou `null` : hors patch. */
	fixture_id?: number | null;
}

export interface Item {
	id: number;
	t: ItemKind;
	n: string;
	c1: string;
	c2?: string;
	s?: number;
	w?: number;
	h?: number;
	d?: number;
	/** `modele` : le fichier `.glb` importé, par l'empreinte de son contenu. */
	m?: string;
	/** `modele` : quarts de tour qui le redressent, vers l'avant (x) et sur le côté (z). */
	rx?: number;
	rz?: number;
}

/** Place d'un élément dans une mémoire. `on: 0` : pas posé dans cette mémoire (il attend dans la
 * palette, *Personnages et décor*), sa dernière place gardée pour le reposer. */
export interface Placement {
	x: number;
	y: number;
	z: number;
	r: number;
	on: number;
	p?: Pose;
}

export interface Cue {
	/** Identifiant stable du tableau. */
	id: string;
	/** Tableau d'origine d'une variante, ou null. */
	de?: string | null;
	/** Brouillon : variante conservée mais jamais jouée. Une seule variante gardée par tableau. */
	br?: true;
	/** La mémoire (`scene`) du projet padloom2 que ce tableau gardé est. Jamais sur un brouillon. */
	scene_id?: number | null;
	/** Sans mémoire : la sienne a été supprimée dans padloom2 ; on n'en recrée pas d'office. */
	sm?: true;
	n: string;
	v: string;
	txt: string;
	fd: number;
	ev: number;
	lv: Record<string, number>;
	co: Record<string, string>;
	g: Record<string, { l: number[]; c?: string[] }>;
	pl: Record<string, Placement>;
}

export interface Project {
	v: 2;
	nom: string;
	/** La dernière salle posée (SIMU-07). */
	salle?: string;
	W: number;
	D: number;
	H: number;
	sol: Floor;
	fond: Back;
	haze: number;
	cam: Camera;
	fx: Fixture[];
	gu: Garland[];
	it: Item[];
	cues: Cue[];
}

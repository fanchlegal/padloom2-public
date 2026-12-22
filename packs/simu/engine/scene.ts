// Le plateau en maillages : sol, fond, pendrillons, cadre de scène, guirlandes, et les objets
// d'un tableau (personnages, décor, corps des projecteurs) prêts à dessiner.

import { BACK, FLOOR, POSE } from './catalog';
import type { Model } from './glb';
import { upload, type GpuMesh } from './gpu';
import { basis, lin, mad, mul, place, type Mat } from './math';
import { Mesh, chairMesh, fixtureMesh, personMesh, rhino, tableMesh } from './mesh';
import type { Cue, Garland, Item, Pose, Project, Vec3 } from './types';

/** Un objet à dessiner : maillage, matrice, quatre couleurs de matière, rugosité, sorte de surface. */
export interface Obj {
	m: GpuMesh;
	M: Mat;
	c: Vec3[];
	r: number;
	t: number;
}

const SK = lin('#d9a987'),
	HR = lin('#2b1d16');

const at = (g: Garland, t: number, o = 0): Vec3 => [
	g.x1 + (g.x2 - g.x1) * t,
	g.y1 + (g.y2 - g.y1) * t - 4 * g.fl * t * (1 - t) + o,
	g.z1 + (g.z2 - g.z1) * t
];
/** Position des ampoules : régulières le long du fil, qui pend selon sa flèche. */
export const bulbPos = (g: Garland): Vec3[] =>
	Array.from({ length: g.nb }, (_, i) => at(g, (i + 0.5) / g.nb, -0.085));

export class Scene {
	/** Maillages sur la carte, par nom : formes fixes, plateau (`sol`, `back`…), guirlandes (`w<id>`). */
	G: Record<string, GpuMesh> = {};
	/** Ce que le maillage d'un modèle importé (`m_<empreinte>`) ne dit pas. */
	private models: Record<string, Pick<Model, 'dim' | 'colors'>> = {};
	/** Tableau de sommets vide, pour les passes plein écran. */
	readonly empty: WebGLVertexArrayObject;

	constructor(private gl: WebGL2RenderingContext) {
		const G = this.G,
			up = (m: Mesh): GpuMesh => upload(gl, m);
		this.empty = gl.createVertexArray();
		G.bulb = up(new Mesh().sphere(0.042));
		G.lens = up(new Mesh().sphere(0.06, 8));
		G.table = up(tableMesh());
		G.chaise = up(chairMesh());
		G.cube = up(new Mesh().box(-0.5, 0, -0.5, 0.5, 1, 0.5));
		G.fix = up(fixtureMesh());
		for (const p in POSE) G['p_' + p] = up(personMesh(p as Pose));
		G.rhino = up(rhino());
	}

	/** Met un modèle importé sur la carte. ponytail: gardé jusqu'à la fermeture de la page, même
	 * si son dernier élément est supprimé (*Annuler* peut le rendre). */
	model(m: string, d: Model): void {
		this.G['m_' + m] = upload(this.gl, d);
		this.models[m] = { dim: d.dim, colors: d.colors };
	}

	/** Un modèle basculé de ses quarts de tour (z puis x) : cette rotation, et la hauteur qu'il
	 * prend alors debout. */
	private stand(i: Item): { R: Mat; h: number } {
		const turn = (n = 0) =>
				[
					[1, 0],
					[0, 1],
					[-1, 0],
					[0, -1]
				][n & 3],
			[a, b] = turn(i.rx),
			[c, s] = turn(i.rz),
			d = this.models[i.m!].dim;
		return {
			R: new Float32Array([c, a * s, b * s, 0, -s, a * c, b * c, 0, 0, -b, a, 0, 0, 0, 0, 1]),
			h: (Math.abs(a * s) * d[0] + Math.abs(a * c) * d[1] + Math.abs(b) * d[2]) * (i.s || 1)
		};
	}

	/** Hauteur, au-dessus de sa place, du point où l'on touche un élément en Vue 3D. */
	mid(i: Item): number {
		return i.t == 'perso' ? 0.9 : i.m && this.models[i.m] ? this.stand(i).h / 2 : 0.5;
	}

	/** Construit le plateau d'un projet (dimensions, fond) et ses guirlandes. */
	build(P: Project): void {
		const { W, D, H } = P,
			w = W / 2,
			G = this.G,
			up = (m: Mesh): GpuMesh => upload(this.gl, m);
		for (const k of Object.keys(G))
			if (['sol', 'back', 'leg', 'frame'].includes(k) || k.startsWith('w')) {
				G[k].free();
				delete G[k];
			}
		G.sol = up(new Mesh().box(-w - 2, -0.9, -D - 1.5, w + 2, 0, 0.35));
		const b = new Mesh();
		if (P.fond === 'velours') b.cloth(-w - 0.6, w + 0.6, 0, H + 2, -D, 0.05, 3);
		else b.q([-w - 0.6, 0, -D], [w + 0.6, 0, -D], [w + 0.6, H + 2, -D], [-w - 0.6, H + 2, -D]);
		G.back = up(b);
		const l = new Mesh(),
			n = Math.max(2, Math.round(D / 1.9));
		for (let i = 1; i <= n; i++) {
			const z = (-i * D) / (n + 0.55);
			l.cloth(-w - 2, -w + 0.55, 0, H + 2, z, 0.05, 3)
				.cloth(w - 0.55, w + 2, 0, H + 2, z, 0.05, 3)
				.cloth(-w - 1, w + 1, H + 0.1, H + 2, z, 0.05, 3);
		}
		G.leg = up(l);
		G.frame = up(
			new Mesh()
				.box(-w - 9, -0.9, 0.05, -w - 0.1, H + 4, 0.4)
				.box(w + 0.1, -0.9, 0.05, w + 9, H + 4, 0.4)
				.box(-w - 0.1, H, 0.05, w + 0.1, H + 4, 0.4)
				.box(-30, -1, 0.3, 30, -0.9, 30)
		);
		for (const g of P.gu) this.wire(g);
	}

	/** Reconstruit le fil et les douilles d'une guirlande (après un changement d'accroche). */
	wire(g: Garland): void {
		this.G['w' + g.id]?.free();
		const m = new Mesh(),
			R = 0.011,
			N = 40,
			sides: Vec3[][] = [
				[
					[0, R, 0],
					[0, 0, R]
				],
				[
					[0, -R, 0],
					[0, 0, -R]
				],
				[
					[0, 0, R],
					[0, -R, 0]
				],
				[
					[0, 0, -R],
					[0, R, 0]
				]
			];
		let a = at(g, 0);
		for (let i = 1; i <= N; i++) {
			const b = at(g, i / N);
			for (const [u, v] of sides) m.q(mad(a, u, 1), mad(a, v, 1), mad(b, v, 1), mad(b, u, 1));
			a = b;
		}
		for (const p of bulbPos(g))
			m.cyl(p[0], p[1] + 0.03, p[2], 0.017, p[1] + 0.09, [1, 0, 0, 0], 0.014, 8);
		this.G['w' + g.id] = upload(this.gl, m);
	}

	/** Les objets d'un tableau ; avec `fixt`, aussi les fils et les corps des projecteurs, qui
	 *  se voient mais ne portent pas d'ombre. */
	objs(P: Project, c: Cue, fixt: boolean): Obj[] {
		const G = this.G,
			o: Obj[] = [],
			k = (...a: (string | Vec3)[]): Vec3[] => a.map((x) => (Array.isArray(x) ? x : lin(x))),
			I = place(0, 0, 0, 0),
			[fc, fr] = FLOOR[P.sol];
		o.push(
			{ m: G.sol, M: I, c: k(fc), r: fr, t: P.sol == 'bois' ? 1 : 0 },
			{ m: G.back, M: I, c: k(BACK[P.fond]), r: 0.95, t: 2 },
			{ m: G.leg, M: I, c: k('#0f0f10'), r: 0.95, t: 2 },
			{ m: G.frame, M: I, c: k('#1d1918'), r: 0.9, t: 0 }
		);
		for (const i of P.it) {
			const p = c.pl[i.id];
			if (!p?.on) continue;
			if (i.t == 'modele') {
				const d = this.models[i.m!];
				if (!d) continue; // pas encore chargé
				const { R, h } = this.stand(i),
					[, b, ...rest] = d.colors;
				o.push({
					m: G['m_' + i.m],
					M: mul(place(p.x, p.y + h / 2, p.z, p.r, i.s || 1), R),
					c: k(i.c1, i.c2 ?? b ?? i.c1, ...rest),
					r: 0.65,
					t: 2 // éclairé des deux côtés : un drap ou une feuille n'a pas d'épaisseur
				});
				continue;
			}
			let M = place(p.x, p.y, p.z, p.r, i.s || 1);
			if (i.t == 'cube') {
				M = place(p.x, p.y, p.z, p.r);
				const d = [i.w || 1, i.h || 0.4, i.d || 1];
				for (let a = 0; a < 3; a++) for (let b = 0; b < 3; b++) M[a * 4 + b] *= d[a];
			}
			o.push(
				i.t == 'perso'
					? { m: G['p_' + (p.p || 'debout')], M, c: k(SK, i.c1, i.c2 ?? i.c1, HR), r: 0.7, t: 0 }
					: {
							m: G[i.t],
							M,
							c: i.t == 'rhino' ? k(i.c1, '#b8ab92') : k(i.c1, '#333333'),
							r: i.t == 'table' ? 0.35 : 0.65,
							t: 0
						}
			);
		}
		if (fixt) {
			for (const g of P.gu)
				if (G['w' + g.id]) o.push({ m: G['w' + g.id], M: I, c: k('#121212'), r: 0.6, t: 0 });
			for (const f of P.fx) {
				const e = [f.x, f.y, f.z],
					[x, y, z] = basis(e, [f.tx, f.ty, f.tz]);
				o.push({
					m: G.fix,
					M: new Float32Array([...x, 0, ...y, 0, ...z, 0, ...e, 1]),
					c: k('#151516'),
					r: 0.5,
					t: 0
				});
			}
		}
		return o;
	}
}

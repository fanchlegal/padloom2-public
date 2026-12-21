// Géométrie générée par le code : boîtes, cylindres, tissus, sphères, et les corps
// (personnages, rhinocéros) obtenus en fondant des primitives SDF par « surface nets ».

import { cl, crs, dot, nrm, sub } from './math';
import type { Pose, Vec3 } from './types';

/** Sommets (p), normales (n), poids des quatre couleurs de matière (w), indices (i). */
export class Mesh {
	p: number[] = [];
	n: number[] = [];
	w: number[] = [];
	i: number[] = [];
	v(p: Vec3, n: Vec3, w: number[] = [1, 0, 0, 0]): number {
		this.p.push(...p);
		this.n.push(...n);
		this.w.push(...w);
		return this.p.length / 3 - 1;
	}
	q(a: Vec3, b: Vec3, c: Vec3, d: Vec3, w?: number[]): this {
		const n = nrm(crs(sub(b, a), sub(d, a))),
			s = [a, b, c, d].map((p) => this.v(p, n, w));
		this.i.push(s[0], s[1], s[2], s[0], s[2], s[3]);
		return this;
	}
	box(x: number, y: number, z: number, X: number, Y: number, Z: number, w?: number[]): this {
		return this.q([x, y, Z], [X, y, Z], [X, Y, Z], [x, Y, Z], w)
			.q([X, y, z], [x, y, z], [x, Y, z], [X, Y, z], w)
			.q([x, Y, Z], [X, Y, Z], [X, Y, z], [x, Y, z], w)
			.q([x, y, z], [X, y, z], [X, y, Z], [x, y, Z], w)
			.q([X, y, Z], [X, y, z], [X, Y, z], [X, Y, Z], w)
			.q([x, y, z], [x, y, Z], [x, Y, Z], [x, Y, z], w);
	}
	cyl(x: number, y: number, z: number, r: number, Y: number, w?: number[], R = r, N = 24): this {
		for (let i = 0; i < N; i++) {
			const a = (i / N) * 6.2832,
				b = ((i + 1) / N) * 6.2832,
				f = (t: number, q: number, h: number): Vec3 => [
					x + Math.cos(t) * q,
					h,
					z + Math.sin(t) * q
				],
				na = [Math.cos(a), 0, Math.sin(a)],
				nb = [Math.cos(b), 0, Math.sin(b)];
			const s = [
				this.v(f(a, r, y), na, w),
				this.v(f(b, r, y), nb, w),
				this.v(f(b, R, Y), nb, w),
				this.v(f(a, R, Y), na, w)
			];
			this.i.push(s[0], s[2], s[1], s[0], s[3], s[2]);
			this.q([x, Y, z], f(b, R, Y), f(a, R, Y), [x, Y, z], w);
		}
		return this;
	}
	cloth(x: number, X: number, y: number, Y: number, z: number, amp: number, fr: number): this {
		const N = Math.max(2, Math.ceil((X - x) * fr * 5));
		let pv: number[] | undefined;
		for (let i = 0; i <= N; i++) {
			const u = x + ((X - x) * i) / N,
				k = fr * 6.283,
				d = amp * (Math.sin(u * k) + 0.4 * Math.sin(u * k * 2.3 + 1)),
				s = amp * k * (Math.cos(u * k) + 0.92 * Math.cos(u * k * 2.3 + 1)),
				n = nrm([-s, 0, 1]),
				a = this.v([u, y, z + d], n),
				b = this.v([u, Y, z + d], n);
			if (pv) this.i.push(pv[0], a, b, pv[0], b, pv[1]);
			pv = [a, b];
		}
		return this;
	}
	sphere(r: number, N = 12): this {
		for (let j = 0; j <= N; j++)
			for (let i = 0; i <= N * 2; i++) {
				const a = (j / N) * Math.PI,
					b = (i / N) * Math.PI,
					n = [Math.sin(a) * Math.cos(b), Math.cos(a), Math.sin(a) * Math.sin(b)];
				this.v(
					n.map((v) => v * r),
					n
				);
				if (j < N && i < N * 2) {
					const k = j * (N * 2 + 1) + i;
					this.i.push(k, k + 1, k + N * 2 + 2, k, k + N * 2 + 2, k + N * 2 + 1);
				}
			}
		return this;
	}
}

/** Une primitive SDF : sa distance signée et sa matière (0 peau, 1 haut, 2 bas, 3 cheveux). */
interface Prim {
	m: number;
	f: (x: number, y: number, z: number) => number;
}

const cap = (a: Vec3, b: Vec3, ra: number, rb: number, m: number): Prim => {
	const d = sub(b, a),
		l = dot(d, d) || 1e-9;
	return {
		m,
		f: (x, y, z) => {
			const px = x - a[0],
				py = y - a[1],
				pz = z - a[2],
				t = cl((px * d[0] + py * d[1] + pz * d[2]) / l);
			return Math.hypot(px - d[0] * t, py - d[1] * t, pz - d[2] * t) - ra - (rb - ra) * t;
		}
	};
};

const ell = (c: Vec3, r: Vec3, m: number): Prim => ({
	m,
	f: (x, y, z) => {
		const a = (x - c[0]) / r[0],
			b = (y - c[1]) / r[1],
			d = (z - c[2]) / r[2],
			k = Math.hypot(a, b, d),
			g = Math.hypot(a / r[0], b / r[1], d / r[2]) || 1e-6;
		return (k * (k - 1)) / g;
	}
});

/** Fond les primitives (union douce de rayon k) et en tire une surface, au pas h. */
export function nets(pr: Prim[], lo: Vec3, hi: Vec3, h: number, k = 0.035): Mesh {
	const N = lo.map((v, i) => Math.ceil((hi[i] - v) / h) + 1),
		[A, B, D] = N,
		F = new Float32Array(A * B * D),
		sd = (x: number, y: number, z: number): number => {
			let d = 9;
			for (const p of pr) {
				const e = p.f(x, y, z),
					q = Math.max(k - Math.abs(d - e), 0) / k;
				d = Math.min(d, e) - q * q * k * 0.25;
			}
			return d;
		};
	let o = 0;
	for (let z = 0; z < D; z++)
		for (let y = 0; y < B; y++)
			for (let x = 0; x < A; x++) F[o++] = sd(lo[0] + x * h, lo[1] + y * h, lo[2] + z * h);
	const M = new Mesh(),
		id = new Int32Array(F.length).fill(-1),
		I = (x: number, y: number, z: number): number => x + A * (y + B * z),
		E: [number, number][] = [];
	for (let i = 0; i < 8; i++) for (const b of [1, 2, 4]) if (!(i & b)) E.push([i, i | b]);
	for (let z = 0; z < D - 1; z++)
		for (let y = 0; y < B - 1; y++)
			for (let x = 0; x < A - 1; x++) {
				const g: number[] = [];
				let s = 0;
				for (let i = 0; i < 8; i++) {
					g[i] = F[I(x + (i & 1), y + ((i >> 1) & 1), z + (i >> 2))];
					if (g[i] < 0) s++;
				}
				if (!s || s === 8) continue;
				const c = [0, 0, 0];
				let n = 0;
				for (const [a, b] of E)
					if (g[a] < 0 !== g[b] < 0) {
						const t = g[a] / (g[a] - g[b]);
						for (let q = 0; q < 3; q++)
							c[q] += ((a >> q) & 1) + (((b >> q) & 1) - ((a >> q) & 1)) * t;
						n++;
					}
				const p = [x, y, z].map((v, q) => lo[q] + (v + c[q] / n) * h),
					e = 0.006,
					G = nrm(
						[0, 1, 2].map((q) => {
							const a = [...p],
								b = [...p];
							a[q] += e;
							b[q] -= e;
							return sd(a[0], a[1], a[2]) - sd(b[0], b[1], b[2]);
						})
					);
				let best = 9,
					m = 0;
				for (const r of pr) {
					const d = r.f(p[0], p[1], p[2]);
					if (d < best) {
						best = d;
						m = r.m;
					}
				}
				id[I(x, y, z)] = M.v(
					p,
					G,
					[0, 1, 2, 3].map((q) => +(q === m))
				);
			}
	for (let z = 1; z < D - 1; z++)
		for (let y = 1; y < B - 1; y++)
			for (let x = 1; x < A - 1; x++) {
				const a = F[I(x, y, z)] < 0,
					Q = (i: number, j: number, k: number, l: number): number => M.i.push(i, j, k, i, k, l);
				if (a !== F[I(x + 1, y, z)] < 0)
					Q(id[I(x, y, z)], id[I(x, y - 1, z)], id[I(x, y - 1, z - 1)], id[I(x, y, z - 1)]);
				if (a !== F[I(x, y + 1, z)] < 0)
					Q(id[I(x, y, z)], id[I(x - 1, y, z)], id[I(x - 1, y, z - 1)], id[I(x, y, z - 1)]);
				if (a !== F[I(x, y, z + 1)] < 0)
					Q(id[I(x, y, z)], id[I(x - 1, y, z)], id[I(x - 1, y - 1, z)], id[I(x, y - 1, z)]);
			}
	return M;
}

/** Les primitives d'un personnage dans une posture. */
export function body(p: Pose): Prim[] {
	const H = (x: number, y: number, z: number, t = 0): Prim[] => [
		ell([x, y, z], [0.078, 0.108, 0.095], 0),
		ell([x, y - 0.065, z + 0.025], [0.055, 0.055, 0.062], 0),
		cap([x, y + 0.015, z + 0.09], [x, y - 0.022, z + 0.108], 0.012, 0.018, 0),
		ell([x, y + 0.035, z - 0.022], [0.088, 0.098, 0.097], 3),
		cap([x, y - 0.07, z - 0.02], [x, y - 0.2, z - 0.035 + t], 0.05, 0.056, 0)
	];
	const leg = (a: Vec3, k: Vec3, f: Vec3): Prim[] => [
			cap(a, k, 0.088, 0.062, 2),
			cap(k, f, 0.06, 0.045, 2),
			cap(
				[f[0], f[1] - 0.03, f[2] - 0.03],
				[f[0] * 1.12, f[1] - 0.045, f[2] + 0.14],
				0.045,
				0.038,
				3
			)
		],
		arm = (a: Vec3, e: Vec3, h: Vec3): Prim[] => [
			cap(a, e, 0.056, 0.045, 1),
			cap(e, h, 0.044, 0.033, 1),
			ell(h, [0.036, 0.055, 0.036], 0)
		];
	const tr = [
		ell([0, 1.3, 0], [0.185, 0.2, 0.115], 1),
		ell([0, 1.1, 0], [0.15, 0.2, 0.1], 1),
		ell([0, 0.95, 0], [0.165, 0.13, 0.112], 2),
		cap([-0.16, 1.42, -0.01], [0.16, 1.42, -0.01], 0.06, 0.06, 1)
	];
	if (p === 'fete')
		return [
			...H(0, 1.65, 0.01),
			...tr,
			...leg([-0.09, 0.9, 0], [-0.13, 0.5, 0.05], [-0.16, 0.08, -0.02]),
			...leg([0.09, 0.9, 0], [0.14, 0.5, 0.04], [0.2, 0.08, 0.03]),
			...arm([-0.2, 1.42, 0], [-0.4, 1.62, 0.08], [-0.36, 1.9, 0.1]),
			...arm([0.2, 1.42, 0], [0.44, 1.5, 0.06], [0.56, 1.76, 0.12])
		];
	if (p === 'robe')
		return [
			...H(0, 1.6, 0.01),
			ell([0, 1.5, -0.07], [0.085, 0.15, 0.06], 3),
			ell([0, 1.27, 0], [0.155, 0.18, 0.105], 1),
			ell([0, 1.08, 0], [0.125, 0.17, 0.09], 1),
			cap([-0.14, 1.38, 0], [0.14, 1.38, 0], 0.05, 0.05, 1),
			{
				m: 2,
				f: (x, y, z) =>
					Math.max((Math.hypot(x, z) - 0.115 - (1.04 - y) * 0.36) * 0.92, y - 1.04, 0.44 - y)
			},
			cap([-0.08, 0.6, 0], [-0.09, 0.1, 0], 0.05, 0.04, 0),
			cap([0.08, 0.6, 0], [0.1, 0.1, 0.03], 0.05, 0.04, 0),
			cap([-0.09, 0.05, -0.02], [-0.1, 0.04, 0.12], 0.038, 0.032, 3),
			cap([0.1, 0.05, 0.01], [0.12, 0.04, 0.15], 0.038, 0.032, 3),
			...arm([-0.17, 1.37, 0], [-0.31, 1.12, 0.02], [-0.2, 0.97, 0.12]),
			...arm([0.17, 1.37, 0], [0.36, 1.18, 0.08], [0.46, 1.4, 0.18])
		];
	if (p === 'assis')
		return [
			...H(0, 1.2, 0.03),
			...tr.map((o): Prim => ({ m: o.m, f: (x, y, z) => o.f(x, y + 0.45, z) })),
			...leg([-0.09, 0.5, 0], [-0.12, 0.5, 0.42], [-0.13, 0.08, 0.42]),
			...leg([0.09, 0.5, 0], [0.13, 0.5, 0.42], [0.15, 0.08, 0.5]),
			...arm([-0.2, 0.96, 0], [-0.28, 0.72, 0.12], [-0.14, 0.62, 0.34]),
			...arm([0.2, 0.96, 0], [0.29, 0.72, 0.12], [0.14, 0.62, 0.36])
		];
	if (p === 'prostre')
		return [
			...H(0, 0.8, 0.3, -0.06),
			ell([0, 0.5, 0.06], [0.17, 0.24, 0.14], 1),
			ell([0, 0.28, -0.04], [0.18, 0.18, 0.16], 2),
			cap([-0.15, 0.62, 0.12], [0.15, 0.62, 0.12], 0.062, 0.062, 1),
			...leg([-0.09, 0.2, 0], [-0.12, 0.5, 0.34], [-0.12, 0.08, 0.4]),
			...leg([0.09, 0.2, 0], [0.12, 0.5, 0.34], [0.12, 0.08, 0.42]),
			...arm([-0.2, 0.62, 0.12], [-0.22, 0.42, 0.36], [0, 0.36, 0.52]),
			...arm([0.2, 0.62, 0.12], [0.22, 0.4, 0.36], [0.03, 0.32, 0.52])
		];
	return [
		...H(0, 1.65, 0.01),
		...tr,
		...leg([-0.09, 0.9, 0], [-0.11, 0.5, 0.02], [-0.12, 0.08, -0.02]),
		...leg([0.09, 0.9, 0], [0.12, 0.5, 0.03], [0.15, 0.08, 0.03]),
		...arm([-0.2, 1.42, 0], [-0.27, 1.15, -0.02], [-0.26, 0.9, 0.08]),
		...arm([0.2, 1.42, 0], [0.28, 1.15, -0.02], [0.27, 0.9, 0.08])
	];
}

export const personMesh = (p: Pose): Mesh =>
	nets(body(p), [-0.75, -0.02, -0.45], [0.8, 2.02, 0.72], 0.026);

export const rhino = (): Mesh =>
	nets(
		[
			ell([0, 1.05, -0.25], [0.3, 0.36, 0.4], 0),
			ell([0, 0.92, 0.15], [0.22, 0.25, 0.35], 0),
			ell([0, 0.8, 0.5], [0.18, 0.2, 0.27], 0),
			ell([0, 0.7, 0.63], [0.16, 0.12, 0.15], 0),
			cap([0, 0.95, 0.6], [0, 1.22, 0.72], 0.11, 0.07, 1),
			cap([0, 1.22, 0.72], [0, 1.58, 0.7], 0.07, 0.012, 1),
			cap([0, 1.1, 0.28], [0, 1.3, 0.33], 0.085, 0.05, 1),
			cap([0, 1.3, 0.33], [0, 1.43, 0.31], 0.05, 0.012, 1),
			cap([-0.18, 1.32, -0.28], [-0.27, 1.55, -0.3], 0.065, 0.04, 0),
			cap([0.18, 1.32, -0.28], [0.27, 1.55, -0.3], 0.065, 0.04, 0),
			ell([-0.2, 1.02, 0.18], [0.05, 0.05, 0.06], 0),
			ell([0.2, 1.02, 0.18], [0.05, 0.05, 0.06], 0),
			cap([0, 0.85, -0.35], [0, 0.3, -0.75], 0.36, 0.46, 0),
			cap([0, 0.3, -0.7], [0, 0.0, -0.75], 0.46, 0.45, 0)
		],
		[-0.6, -0.02, -1.3],
		[0.6, 1.66, 0.9],
		0.032,
		0.06
	);

/** Le corps d'un projecteur, la lentille vers +z. */
export function fixtureMesh(): Mesh {
	const f = new Mesh();
	for (let i = 0; i < 20; i++) {
		const a = (i / 20) * 6.283,
			b = ((i + 1) / 20) * 6.283,
			q = (t: number, z: number, r: number): Vec3 => [Math.cos(t) * r, Math.sin(t) * r, z];
		f.q(q(a, -0.06, 0.11), q(b, -0.06, 0.11), q(b, 0.28, 0.09), q(a, 0.28, 0.09)).q(
			[0, 0, 0.28],
			q(a, 0.28, 0.09),
			q(b, 0.28, 0.09),
			[0, 0, 0.28]
		);
	}
	f.box(-0.14, -0.02, 0.05, -0.12, 0.2, 0.09)
		.box(0.12, -0.02, 0.05, 0.14, 0.2, 0.09)
		.box(-0.14, 0.18, 0.05, 0.14, 0.2, 0.09);
	return f;
}

export function chairMesh(): Mesh {
	const c = new Mesh();
	for (const x of [-0.18, 0.18])
		for (const z of [-0.18, 0.18])
			c.box(x - 0.016, 0, z - 0.016, x + 0.016, z < 0 ? 0.88 : 0.45, z + 0.016);
	return c
		.box(-0.21, 0.44, -0.21, 0.21, 0.47, 0.21)
		.box(-0.2, 0.62, -0.195, 0.2, 0.68, -0.17)
		.box(-0.2, 0.8, -0.195, 0.2, 0.88, -0.17);
}

export const tableMesh = (): Mesh =>
	new Mesh()
		.cyl(0, 0.72, 0, 0.36, 0.75)
		.cyl(0, 0.03, 0, 0.025, 0.72, [0, 1, 0, 0])
		.cyl(0, 0, 0, 0.2, 0.03, [0, 1, 0, 0]);

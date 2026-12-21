// Vecteurs, matrices (colonnes, comme WebGL) et couleurs. Repris du prototype à l'identique :
// la moindre différence d'arrondi change l'image témoin.

import type { Vec3 } from './types';

export const cl = (v: number, a = 0, b = 1): number => Math.min(b, Math.max(a, v));
export const sub = (a: Vec3, b: Vec3): Vec3 => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
export const dot = (a: Vec3, b: Vec3): number => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
export const crs = (a: Vec3, b: Vec3): Vec3 => [
	a[1] * b[2] - a[2] * b[1],
	a[2] * b[0] - a[0] * b[2],
	a[0] * b[1] - a[1] * b[0]
];
export const len = (a: Vec3): number => Math.hypot(...a);
export const nrm = (a: Vec3): Vec3 => {
	const l = len(a) || 1;
	return a.map((v) => v / l);
};
export const mad = (a: Vec3, b: Vec3, s: number): Vec3 => [
	a[0] + b[0] * s,
	a[1] + b[1] * s,
	a[2] + b[2] * s
];

export type Mat = Float32Array;

export const mul = (a: ArrayLike<number>, b: ArrayLike<number>): Mat => {
	const o = new Float32Array(16);
	for (let c = 0; c < 4; c++)
		for (let r = 0; r < 4; r++)
			o[c * 4 + r] =
				a[r] * b[c * 4] +
				a[4 + r] * b[c * 4 + 1] +
				a[8 + r] * b[c * 4 + 2] +
				a[12 + r] * b[c * 4 + 3];
	return o;
};

export const persp = (f: number, as: number, n: number, r: number): Mat => {
	const t = 1 / Math.tan(f / 2);
	return new Float32Array([
		t / as,
		0,
		0,
		0,
		0,
		t,
		0,
		0,
		0,
		0,
		(r + n) / (n - r),
		-1,
		0,
		0,
		(2 * r * n) / (n - r),
		0
	]);
};

/** Repère orthonormé d'un œil `e` qui regarde `t` : [x, y, z], z pointant vers l'arrière. */
export const basis = (e: Vec3, t: Vec3): [Vec3, Vec3, Vec3] => {
	const z = nrm(sub(e, t)),
		x = nrm(crs(Math.abs(z[1]) > 0.995 ? [0, 0, -1] : [0, 1, 0], z));
	return [x, crs(z, x), z];
};

export const look = (e: Vec3, [x, y, z]: Vec3[]): Mat =>
	new Float32Array([
		x[0],
		y[0],
		z[0],
		0,
		x[1],
		y[1],
		z[1],
		0,
		x[2],
		y[2],
		z[2],
		0,
		-dot(x, e),
		-dot(y, e),
		-dot(z, e),
		1
	]);

export function inv(m: ArrayLike<number>): Mat {
	const a = Array.from(m),
		o = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
	for (let i = 0; i < 4; i++) {
		let p = i;
		for (let r = i; r < 4; r++) if (Math.abs(a[i * 4 + r]) > Math.abs(a[i * 4 + p])) p = r;
		for (let c = 0; c < 4; c++) {
			[a[c * 4 + i], a[c * 4 + p]] = [a[c * 4 + p], a[c * 4 + i]];
			[o[c * 4 + i], o[c * 4 + p]] = [o[c * 4 + p], o[c * 4 + i]];
		}
		const d = a[i * 4 + i];
		for (let c = 0; c < 4; c++) {
			a[c * 4 + i] /= d;
			o[c * 4 + i] /= d;
		}
		for (let r = 0; r < 4; r++)
			if (r !== i) {
				const f = a[i * 4 + r];
				for (let c = 0; c < 4; c++) {
					a[c * 4 + r] -= f * a[c * 4 + i];
					o[c * 4 + r] -= f * o[c * 4 + i];
				}
			}
	}
	return new Float32Array(o);
}

/** Matrice de pose : position, rotation autour de y (degrés), échelle uniforme. */
export const place = (x: number, y: number, z: number, r: number, s = 1): Mat => {
	const a = (r * Math.PI) / 180,
		c = Math.cos(a) * s,
		n = Math.sin(a) * s;
	return new Float32Array([c, 0, -n, 0, 0, s, 0, 0, n, 0, c, 0, x, y, z, 1]);
};

/** `#rrggbb` → RVB linéaire. */
export const lin = (h: string): Vec3 =>
	[1, 3, 5].map((i) => {
		const v = parseInt(h.slice(i, i + 2), 16) / 255;
		return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
	});

/** Suite de Halton : décalages des images successives qu'on moyenne. */
export const hal = (i: number, b: number): number => {
	let f = 1,
		r = 0;
	while (i > 0) {
		f /= b;
		r += f * (i % b);
		i = Math.floor(i / b);
	}
	return r;
};

/** Corps noir (linéaire), luminance normalisée. */
export const bb = (K: number): Vec3 => {
	const t = K / 100,
		s = [
			t <= 66 ? 255 : 329.7 * (t - 60) ** -0.1332,
			t <= 66 ? 99.47 * Math.log(t) - 161.12 : 288.1 * (t - 60) ** -0.0755,
			t >= 66 ? 255 : t <= 19 ? 0 : 138.5 * Math.log(t - 10) - 305.04
		].map((v) => (cl(v, 0, 255) / 255) ** 2.2),
		l = 0.2126 * s[0] + 0.7152 * s[1] + 0.0722 * s[2];
	return s.map((v) => v / l);
};

const WB = bb(3250);
/** Teinte d'une lampe halogène gradée à `l` (0..1) : elle rougit en baissant. */
export const tung = (l: number): Vec3 => bb(1750 + 1350 * Math.sqrt(l)).map((v, i) => v / WB[i]);

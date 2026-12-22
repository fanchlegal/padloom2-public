// Lecture d'un modèle 3D `.glb` (glTF 2.0 binaire), sans dépendance : la forme et les couleurs
// unies, rien d'autre. Un GLB est un en-tête, un bloc JSON (la description) et un bloc binaire
// (les sommets). Textures, transparence et animations sont ignorées : le moteur colore en uni,
// et un personnage animé est pris dans sa pose de départ.

import type { Vec3 } from './types';

/** Plafonds, mesurés sur la scène d'exemple (DEC-160). `MAX_BYTES` vaut aussi côté serveur
 * (`store.MODEL_MAX`). */
export const MAX_BYTES = 10 * 1024 * 1024;
export const MAX_TRIANGLES = 200_000;
/** La plus grande dimension d'un modèle dans le moteur, en mètres ; `Item.s` la multiplie. */
export const MODEL_SIZE = 1.7;
/** Les tailles crues sur parole, en mètres ; ce sont aussi les bornes du réglage. */
export const SIZE_MIN = 0.05;
export const SIZE_MAX = 20;
/** L'échelle (`Item.s`) qui rend à un modèle la taille de son fichier. `null` si elle est
 * invraisemblable : un fichier compté en centimètres malgré la règle glTF, le plus souvent. */
export const trueScale = (size: number): number | null =>
	size >= SIZE_MIN && size <= SIZE_MAX ? size / MODEL_SIZE : null;
/** Couleur d'une matière dont l'aspect vient d'une texture, qu'on ne lit pas. */
const NEUTRAL = '#8a8378';

/** Un modèle prêt pour la carte : centré sur l'origine, sa plus grande dimension à
 * `MODEL_SIZE`. Les poids `w` répartissent les quatre couleurs du moteur (`Mesh`). */
export interface Model {
	p: Float32Array;
	n: Float32Array;
	w: Float32Array;
	i: Uint32Array;
	/** Dimensions x, y, z, en mètres. */
	dim: Vec3;
	/** Sa plus grande dimension dans le fichier, en mètres (l'unité de glTF). */
	size: number;
	/** De une à quatre couleurs `#rrggbb`, de la plus étendue à la moins étendue. */
	colors: string[];
	/** Au moins une matière tient son aspect d'une texture, ignorée. */
	textured: boolean;
}

export class GlbError extends Error {}

/* eslint-disable-next-line @typescript-eslint/no-explicit-any */
type Json = any;
type M4 = ArrayLike<number>;

const UNIT = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
const mul = (a: M4, b: M4): number[] =>
	Array.from({ length: 16 }, (_, k) => {
		const c = k & 12,
			r = k & 3;
		return a[r] * b[c] + a[4 + r] * b[c + 1] + a[8 + r] * b[c + 2] + a[12 + r] * b[c + 3];
	});

/** Matrice d'un nœud : donnée telle quelle, ou translation, rotation (quaternion), échelle. */
function local(node: Json): number[] {
	if (node.matrix) return node.matrix;
	const [x, y, z, w] = node.rotation ?? [0, 0, 0, 1],
		[a, b, c] = node.scale ?? [1, 1, 1],
		t = node.translation ?? [0, 0, 0];
	return [
		...[1 - 2 * (y * y + z * z), 2 * (x * y + z * w), 2 * (x * z - y * w)].map((v) => v * a),
		0,
		...[2 * (x * y - z * w), 1 - 2 * (x * x + z * z), 2 * (y * z + x * w)].map((v) => v * b),
		0,
		...[2 * (x * z + y * w), 2 * (y * z - x * w), 1 - 2 * (x * x + y * y)].map((v) => v * c),
		0,
		...t,
		1
	];
}

/** La matrice retourne-t-elle la forme comme un miroir ? (déterminant négatif) */
const mirror = (m: M4): boolean =>
	m[0] * (m[5] * m[10] - m[6] * m[9]) +
		m[1] * (m[6] * m[8] - m[4] * m[10]) +
		m[2] * (m[4] * m[9] - m[5] * m[8]) <
	0;

/** Composante linéaire (0..1) → deux chiffres hexadécimaux sRGB. */
const hex = (v: number): string => {
	const c = Math.min(1, Math.max(0, v)),
		s = c <= 0.0031308 ? c * 12.92 : 1.055 * c ** (1 / 2.4) - 0.055;
	return Math.round(s * 255)
		.toString(16)
		.padStart(2, '0');
};

const SIZE: Record<string, number> = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 };
/** Types de nombre glTF : octets, lecture, et ce qui ramène un entier « normalisé » à 1. */
const COMP: Record<
	number,
	[number, 'Int8' | 'Uint8' | 'Int16' | 'Uint16' | 'Uint32' | 'Float32', number]
> = {
	5120: [1, 'Int8', 127],
	5121: [1, 'Uint8', 255],
	5122: [2, 'Int16', 32767],
	5123: [2, 'Uint16', 65535],
	5125: [4, 'Uint32', 1],
	5126: [4, 'Float32', 1]
};

/** Lit le fichier ; lève `GlbError` avec un message à montrer tel quel. */
export function parseGlb(file: ArrayBuffer): Model {
	if (file.byteLength > MAX_BYTES)
		throw new GlbError(
			`Fichier trop lourd : ${(file.byteLength / 1048576).toFixed(1)} Mo, ${MAX_BYTES / 1048576} Mo au plus.`
		);
	try {
		return read(file);
	} catch (e) {
		// Un index hors du fichier, un champ absent : le fichier ne tient pas debout.
		if (e instanceof GlbError) throw e;
		throw new GlbError('Ce fichier .glb est abîmé ou incomplet.');
	}
}

function read(file: ArrayBuffer): Model {
	const dv = new DataView(file);
	if (file.byteLength < 20 || dv.getUint32(0, true) !== 0x46546c67)
		throw new GlbError('Ce fichier n’est pas un modèle .glb.');
	if (dv.getUint32(4, true) !== 2)
		throw new GlbError('Ce fichier .glb est d’une version trop ancienne : il faut du glTF 2.0.');
	if (dv.getUint32(8, true) > file.byteLength)
		throw new GlbError('Ce fichier .glb est incomplet : sa fin manque.');
	const len = dv.getUint32(12, true),
		doc: Json = JSON.parse(new TextDecoder().decode(new Uint8Array(file, 20, len)));
	const bin = 20 + len + 8; // après l'en-tête du second bloc

	for (const e of (doc.extensionsRequired ?? []) as string[]) {
		if (/draco|meshopt/i.test(e))
			throw new GlbError(
				'Ce modèle est compressé (Draco ou Meshopt) : ré-exporte-le sans compression.'
			);
		if (!/^KHR_(mesh_quantization|materials_|texture_|lights_)|^EXT_texture_/.test(e))
			throw new GlbError(`Ce modèle demande une extension que le simulateur ne lit pas : ${e}.`);
	}

	/** Les nombres d'un accesseur, à plat. */
	function values(index: number): Float64Array {
		const a = doc.accessors[index],
			[bytes, kind, one] = COMP[a.componentType],
			size = SIZE[a.type],
			out = new Float64Array(a.count * size);
		if (a.sparse)
			throw new GlbError(
				'Ce modèle range ses sommets d’une façon non prise en charge (« sparse »).'
			);
		if (a.bufferView === undefined) return out;
		const v = doc.bufferViews[a.bufferView];
		if (v.buffer || doc.buffers[0].uri)
			throw new GlbError(
				'Ce modèle garde sa forme dans un autre fichier : exporte-le en un seul .glb.'
			);
		const start = bin + (v.byteOffset ?? 0) + (a.byteOffset ?? 0),
			stride = v.byteStride || bytes * size;
		for (let i = 0; i < a.count; i++)
			for (let k = 0; k < size; k++) {
				const x = dv[`get${kind}`](start + i * stride + k * bytes, true);
				out[i * size + k] = a.normalized ? Math.max(-1, x / one) : x;
			}
		return out;
	}

	// ---------- Les nœuds de la scène, avec leur matrice ----------

	const nodes: Json[] = doc.nodes ?? [],
		world: number[][] = [],
		visit = (i: number, m: number[]): void => {
			if (world[i]) throw new GlbError('Ce fichier .glb est abîmé ou incomplet.'); // une boucle
			world[i] = mul(m, local(nodes[i]));
			for (const c of nodes[i].children ?? []) visit(c, world[i]);
		};
	for (const r of doc.scenes?.[doc.scene ?? 0]?.nodes ?? []) visit(r, UNIT);

	// Compter avant de lire : un modèle énorme est refusé sans bloquer la page.
	const parts: { prim: Json; node: number }[] = [];
	let count = 0,
		verts = 0;
	world.forEach((_, node) => {
		for (const prim of doc.meshes?.[nodes[node].mesh]?.primitives ?? []) {
			const mode = prim.mode ?? 4;
			if (mode < 4 || prim.attributes.POSITION === undefined) continue; // points et lignes
			if (mode > 4)
				throw new GlbError(
					'Ce modèle est fait de bandes de triangles : ré-exporte-le en triangles.'
				);
			const n = doc.accessors[prim.attributes.POSITION].count;
			verts += n;
			count += (prim.indices === undefined ? n : doc.accessors[prim.indices].count) / 3;
			parts.push({ prim, node });
		}
	});
	if (!count) throw new GlbError('Ce fichier .glb ne contient aucune forme à afficher.');
	if (count > MAX_TRIANGLES || verts > 3 * MAX_TRIANGLES)
		throw new GlbError(
			`Modèle trop détaillé : ${Math.round(count).toLocaleString('fr-FR')} triangles, ${MAX_TRIANGLES.toLocaleString('fr-FR')} au plus. Prends une version allégée (« low poly »).`
		);

	// ---------- Sommets, normales, triangles ----------

	const p = new Float32Array(verts * 3),
		n = new Float32Array(verts * 3),
		idx: number[] = [],
		/** Couleur de chaque morceau, et ses sommets [de, à[. */
		spans: { color: string; from: number; to: number }[] = [],
		area = new Map<string, number>();
	let textured = false,
		base = 0;

	for (const { prim, node } of parts) {
		const at = prim.attributes,
			pos = values(at.POSITION),
			nor = at.NORMAL === undefined ? null : values(at.NORMAL),
			c = pos.length / 3,
			tri = prim.indices === undefined ? null : values(prim.indices),
			nt = tri ? tri.length : c,
			skin = doc.skins?.[nodes[node].skin];
		// Un personnage articulé : chaque sommet suit ses os, dans leur pose de départ ; la
		// matrice de son propre nœud ne compte pas (règle glTF).
		let bones: number[][] | null = null,
			J: Float64Array,
			W: Float64Array;
		if (skin && at.JOINTS_0 !== undefined && at.WEIGHTS_0 !== undefined) {
			const ib = skin.inverseBindMatrices === undefined ? null : values(skin.inverseBindMatrices);
			bones = (skin.joints as number[]).map((j, k) =>
				mul(world[j] ?? UNIT, ib ? ib.subarray(k * 16, k * 16 + 16) : UNIT)
			);
			J = values(at.JOINTS_0);
			W = values(at.WEIGHTS_0);
		}
		let m: number[] = world[node],
			flip = mirror(m);
		for (let i = 0; i < c; i++) {
			if (bones) {
				m = Array(16).fill(0);
				for (let k = 0; k < 4; k++) {
					const w = W![i * 4 + k];
					if (w) for (let q = 0; q < 16; q++) m[q] += w * bones[J![i * 4 + k]][q];
				}
				flip = mirror(m);
			}
			const o = (base + i) * 3,
				[x, y, z] = [pos[i * 3], pos[i * 3 + 1], pos[i * 3 + 2]];
			for (let r = 0; r < 3; r++) p[o + r] = m[r] * x + m[4 + r] * y + m[8 + r] * z + m[12 + r];
			if (nor) {
				// Les normales suivent la matrice des cofacteurs : juste aussi pour une échelle
				// inégale ; dans un miroir (`flip`), elle les retourne, on les remet.
				const [a, b, d] = [nor[i * 3], nor[i * 3 + 1], nor[i * 3 + 2]];
				for (let r = 0; r < 3; r++) {
					const s = (r + 1) % 3,
						t = (r + 2) % 3;
					n[o + r] =
						(m[4 + s] * m[8 + t] - m[4 + t] * m[8 + s]) * a +
						(m[8 + s] * m[t] - m[8 + t] * m[s]) * b +
						(m[s] * m[4 + t] - m[t] * m[4 + s]) * d;
					if (flip) n[o + r] *= -1;
				}
			}
		}

		const mat = doc.materials?.[prim.material],
			pbr = mat?.pbrMetallicRoughness,
			f = pbr?.baseColorFactor,
			tex = !!(pbr?.baseColorTexture ?? mat?.extensions?.KHR_materials_pbrSpecularGlossiness),
			color = f && !tex ? '#' + [f[0], f[1], f[2]].map(hex).join('') : NEUTRAL;
		textured ||= tex;
		let sum = 0;
		for (let i = 0; i + 2 < nt; i += 3) {
			// Un miroir retourne aussi le sens des triangles.
			const [a, b, d] = (flip ? [0, 2, 1] : [0, 1, 2]).map(
				(k) => base + (tri ? tri[i + k] : i + k)
			);
			if (Math.max(a, b, d) >= base + c) throw new RangeError();
			idx.push(a, b, d);
			const [ax, ay, az] = [p[a * 3], p[a * 3 + 1], p[a * 3 + 2]],
				[ux, uy, uz] = [p[b * 3] - ax, p[b * 3 + 1] - ay, p[b * 3 + 2] - az],
				[vx, vy, vz] = [p[d * 3] - ax, p[d * 3 + 1] - ay, p[d * 3 + 2] - az],
				N = [uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx];
			sum += Math.hypot(N[0], N[1], N[2]);
			// Sans normales dans le fichier : la moyenne des faces voisines, par leur surface.
			if (!nor) for (const k of [a, b, d]) for (let r = 0; r < 3; r++) n[k * 3 + r] += N[r];
		}
		area.set(color, (area.get(color) ?? 0) + sum);
		spans.push({ color, from: base, to: base + c });
		base += c;
	}

	// ---------- Mise à l'échelle, couleurs ----------

	const lo = [Infinity, Infinity, Infinity],
		hi = [-Infinity, -Infinity, -Infinity];
	for (const k of idx)
		for (let r = 0; r < 3; r++) {
			lo[r] = Math.min(lo[r], p[k * 3 + r]);
			hi[r] = Math.max(hi[r], p[k * 3 + r]);
		}
	const big = Math.max(...hi.map((v, r) => v - lo[r]));
	if (!(big > 0 && big < Infinity))
		throw new GlbError('Ce fichier .glb ne contient aucune forme à afficher.');
	const k = MODEL_SIZE / big;
	for (let i = 0; i < verts; i++) {
		const l = Math.hypot(n[i * 3], n[i * 3 + 1], n[i * 3 + 2]) || 1;
		for (let r = 0; r < 3; r++) {
			p[i * 3 + r] = (p[i * 3 + r] - (lo[r] + hi[r]) / 2) * k;
			n[i * 3 + r] /= l;
		}
	}

	// Le moteur a quatre couleurs par objet : les quatre plus étendues, les autres prennent la
	// plus proche.
	const colors = [...area].sort((a, b) => b[1] - a[1]).map(([c]) => c),
		kept = colors.slice(0, 4),
		rgb = (c: string) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16)),
		far = (a: string, b: string) => Math.hypot(...rgb(a).map((v, i) => v - rgb(b)[i])),
		slot = (c: string) =>
			kept.reduce((best, x, i) => (far(c, x) < far(c, kept[best]) ? i : best), 0),
		w = new Float32Array(verts * 4);
	for (const s of spans) {
		const q = slot(s.color);
		for (let i = s.from; i < s.to; i++) w[i * 4 + q] = 1;
	}
	return {
		p,
		n,
		w,
		i: new Uint32Array(idx),
		dim: hi.map((v, r) => (v - lo[r]) * k),
		size: big,
		colors: kept,
		textured
	};
}

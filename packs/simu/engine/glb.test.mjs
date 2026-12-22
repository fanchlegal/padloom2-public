// node --test packs/simu/engine/glb.test.mjs  (lancé aussi par backend/tests/test_simu_models.py)

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { MAX_BYTES, MAX_TRIANGLES, MODEL_SIZE, parseGlb, trueScale } from './glb.ts';

/** Fabrique un GLB : `doc` sans tampons, `arrays` : un accesseur par tableau typé. */
function glb(doc, arrays) {
	const accessors = [],
		bufferViews = [],
		parts = [];
	let at = 0;
	for (const [type, data, more] of arrays) {
		const size = { SCALAR: 1, VEC3: 3, VEC4: 4, MAT4: 16 }[type];
		const componentType = { Uint8Array: 5121, Uint16Array: 5123, Float32Array: 5126 }[
			data.constructor.name
		];
		bufferViews.push({ buffer: 0, byteOffset: at, byteLength: data.byteLength });
		accessors.push({
			bufferView: accessors.length,
			componentType,
			type,
			count: data.length / size,
			...more
		});
		parts.push([at, new Uint8Array(data.buffer)]);
		at += Math.ceil(data.byteLength / 4) * 4;
	}
	let json = JSON.stringify({
		asset: { version: '2.0' },
		buffers: [{ byteLength: at }],
		bufferViews,
		accessors,
		...doc
	});
	json = new TextEncoder().encode(
		json + ' '.repeat((4 - (new TextEncoder().encode(json).length % 4)) % 4)
	);
	const out = new Uint8Array(20 + json.length + 8 + at),
		dv = new DataView(out.buffer);
	[0x46546c67, 2, out.length, json.length, 0x4e4f534a].forEach((v, i) =>
		dv.setUint32(i * 4, v, true)
	);
	out.set(json, 20);
	dv.setUint32(20 + json.length, at, true);
	dv.setUint32(24 + json.length, 0x004e4942, true);
	for (const [o, b] of parts) out.set(b, 28 + json.length + o);
	return out.buffer;
}

// Un tétraèdre : 1 en largeur, 2 en hauteur, 1 en profondeur ; faces tournées vers l'extérieur.
const POS = new Float32Array([0, 0, 0, 1, 0, 0, 0, 2, 0, 0, 0, 1]);
const IDX = new Uint16Array([0, 2, 1, 0, 1, 3, 0, 3, 2, 1, 2, 3]);
const one = (more = {}) => ({
	scene: 0,
	scenes: [{ nodes: [0] }],
	nodes: [{ mesh: 0 }],
	meshes: [{ primitives: [{ attributes: { POSITION: 0 }, indices: 1 }] }],
	...more
});
const TETRA = [
	['VEC3', POS],
	['SCALAR', IDX]
];
const near = (a, b, m) =>
	[...a].forEach((v, i) => assert.ok(Math.abs(v - b[i]) < 1e-5, `${m ?? ''} ${[...a]} ≠ ${b}`));
/** Chaque face regarde du même côté que ses normales : la lumière tombe du bon côté. */
const outward = (m) => {
	const P = (k) => m.p.subarray(k * 3, k * 3 + 3);
	for (let t = 0; t < m.i.length; t += 3) {
		const [a, b, c] = [P(m.i[t]), P(m.i[t + 1]), P(m.i[t + 2])],
			u = b.map((v, i) => v - a[i]),
			v = c.map((x, i) => x - a[i]),
			N = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]];
		// Le tétraèdre centré contient à peu près l'origine : dehors = dans le sens du sommet.
		const g = [0, 1, 2].map((i) => (a[i] + b[i] + c[i]) / 3 - m.center[i]);
		assert.ok(N[0] * g[0] + N[1] * g[1] + N[2] * g[2] > 0, 'face retournée');
	}
};
const withCenter = (m) => ({
	...m,
	center: [0, 1, 2].map((r) => (m.p[r] + m.p[3 + r] + m.p[6 + r] + m.p[9 + r]) / 4)
});

test('forme centrée, à la taille voulue, normales calculées', () => {
	const m = parseGlb(glb(one(), TETRA));
	assert.deepEqual([m.p.length, m.i.length], [12, 12]);
	near(m.dim, [MODEL_SIZE / 2, MODEL_SIZE, MODEL_SIZE / 2]);
	near(m.p.subarray(0, 3), [-MODEL_SIZE / 4, -MODEL_SIZE / 2, -MODEL_SIZE / 4]);
	for (let i = 0; i < 4; i++) near([Math.hypot(...m.n.subarray(i * 3, i * 3 + 3))], [1]);
	assert.ok(m.n[0] < 0 && m.n[1] < 0 && m.n[2] < 0); // le coin regarde vers le dehors
	outward(withCenter(m));
	assert.equal(m.textured, false);
	assert.equal(m.colors.length, 1);
});

test('la taille du fichier est rendue, sauf invraisemblable', () => {
	const at = (k) => parseGlb(glb(one({ nodes: [{ mesh: 0, scale: [k, k, k] }] }), TETRA));
	const low = at(0.2); // haut de 0,4 m
	near([low.size, low.dim[1] * trueScale(low.size)], [0.4, 0.4]);
	assert.equal(trueScale(at(100).size), null); // 200 m : des centimètres
	assert.equal(trueScale(at(0.001).size), null);
	near([trueScale(0.05), trueScale(20)], [0.05 / MODEL_SIZE, 20 / MODEL_SIZE]);
});

test('les nœuds placent leurs morceaux : parent, rotation, échelle, miroir', () => {
	const r = Math.SQRT1_2;
	const m = parseGlb(
		glb(
			one({
				nodes: [
					{ children: [1], scale: [3, 3, 3], translation: [50, 0, 0] },
					{ mesh: 0, rotation: [r, 0, 0, r] } // un quart de tour : la hauteur part vers z
				]
			}),
			TETRA
		)
	);
	near(m.dim, [MODEL_SIZE / 2, MODEL_SIZE / 2, MODEL_SIZE]);
	const mir = parseGlb(glb(one({ nodes: [{ mesh: 0, scale: [-1, 1, 1] }] }), TETRA));
	outward(withCenter(mir));
	assert.ok(mir.n[0] > 0 && mir.n[1] < 0);
	// Avec des normales dans le fichier : même résultat.
	const given = parseGlb(
		glb(
			one({
				nodes: [{ mesh: 0, scale: [-1, 1, 1] }],
				meshes: [{ primitives: [{ attributes: { POSITION: 0, NORMAL: 2 }, indices: 1 }] }]
			}),
			[...TETRA, ['VEC3', new Float32Array([-1, 0, 0, -1, 0, 0, -1, 0, 0, -1, 0, 0])]]
		)
	);
	near(given.n.subarray(0, 3), [1, 0, 0]);
});

test('couleurs : la plus étendue d’abord, quatre au plus, texture → gris et signalée', () => {
	const mat = (...c) => ({ pbrMetallicRoughness: { baseColorFactor: [...c, 1] } });
	const prim = (material) => ({ attributes: { POSITION: 0 }, indices: 1, material });
	const m = parseGlb(
		glb(
			one({
				materials: [mat(0, 0, 1), mat(1, 0, 0)],
				meshes: [{ primitives: [prim(0), prim(1), prim(1)] }]
			}),
			TETRA
		)
	);
	assert.deepEqual(m.colors, ['#ff0000', '#0000ff']);
	assert.deepEqual([...m.w.subarray(0, 4)], [0, 1, 0, 0]);
	const many = parseGlb(
		glb(
			one({
				materials: [0, 0.2, 0.4, 0.6, 0.8, 1].map((v) => mat(v, v, v)),
				meshes: [{ primitives: [0, 1, 2, 3, 4, 5].map(prim) }]
			}),
			TETRA
		)
	);
	assert.equal(many.colors.length, 4);
	const tex = parseGlb(
		glb(
			one({
				materials: [{ pbrMetallicRoughness: { baseColorTexture: { index: 0 } } }],
				meshes: [{ primitives: [prim(0)] }]
			}),
			TETRA
		)
	);
	assert.deepEqual([tex.textured, tex.colors], [true, ['#8a8378']]);
});

test('un personnage articulé prend la pose de ses os, pas la matrice de son nœud', () => {
	const id = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
	const m = parseGlb(
		glb(
			one({
				scenes: [{ nodes: [0, 1] }],
				nodes: [{ mesh: 0, skin: 0, scale: [1, 100, 1] }, { scale: [4, 1, 1] }],
				skins: [{ joints: [1], inverseBindMatrices: 4 }],
				meshes: [
					{
						primitives: [{ attributes: { POSITION: 0, JOINTS_0: 2, WEIGHTS_0: 3 }, indices: 1 }]
					}
				]
			}),
			[
				...TETRA,
				['VEC4', new Uint8Array(16)],
				[
					'VEC4',
					new Uint8Array([255, 0, 0, 0, 255, 0, 0, 0, 255, 0, 0, 0, 255, 0, 0, 0]),
					{ normalized: true }
				],
				['MAT4', new Float32Array(id)]
			]
		)
	);
	near(m.dim, [MODEL_SIZE, MODEL_SIZE / 2, MODEL_SIZE / 4]);
});

test('refus expliqués', () => {
	const ok = glb(one(), TETRA);
	const no = (buf, re) => assert.throws(() => parseGlb(buf), re);
	no(new TextEncoder().encode('ceci n’est pas un modèle 3D').buffer, /pas un modèle/);
	no(new ArrayBuffer(3), /pas un modèle/);
	no(ok.slice(0, ok.byteLength - 10), /incomplet/); // tronqué
	const cut = ok.slice(0, ok.byteLength - 10); // tronqué, en-tête menteur
	new DataView(cut).setUint32(8, cut.byteLength, true);
	no(cut, /abîmé/);
	no(new ArrayBuffer(MAX_BYTES + 1), /trop lourd/);
	no(glb({ images: [{}], textures: [{}] }, TETRA), /aucune forme/);
	no(glb(one({ extensionsRequired: ['KHR_draco_mesh_compression'] }), TETRA), /compressé/);
	no(glb(one({ extensionsRequired: ['EXT_mesh_gpu_instancing'] }), TETRA), /EXT_mesh_gpu/);
	no(glb(one(), [TETRA[0], ['SCALAR', IDX, { count: (MAX_TRIANGLES + 1) * 3 }]]), /trop détaillé/);
	no(glb(one(), [TETRA[0], ['SCALAR', new Uint16Array([0, 1, 9])]]), /abîmé/); // sommet absent
	no(glb(one({ nodes: [{ mesh: 0, children: [0] }] }), TETRA), /abîmé/); // une boucle
});

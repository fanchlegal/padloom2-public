// node --test packs/simu/ui/rooms.test.mjs  (lancé aussi par backend/tests/test_simu_rooms.py)

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { pose, rewrite, roomOf, usedKeys } from './rooms.ts';

const F = (id, n, t, ad, fixture_id) => ({ id, n, t, ad, fixture_id, x: 0, y: 4, z: 0 });
// Le spectacle, joué dans la salle A : une face (PC), un contre (PAR LED 3 canaux), un latéral.
const show = () => ({
	nom: 'Rhinocéros',
	W: 8,
	D: 6,
	H: 4,
	sol: 'bois',
	fond: 'velours',
	cam: { az: 0, el: 1, d: 11, ty: 2 },
	gu: [],
	it: [],
	fx: [F(1, 'Face', 'pc', 1, 10), F(2, 'Contre', 'led', 2, 20), F(3, 'Latéral', 'pc', 5, 30)],
	cues: [
		{
			id: 't1',
			n: 'Nuit',
			txt: 'La ville dort',
			scene_id: 7,
			lv: { 1: 40, 2: 100, 3: 60 },
			co: { 2: '#0040ff' }
		},
		{ id: 't2', n: 'Jour', txt: 'Plein soleil', scene_id: 8, lv: { 1: 90, 2: 0, 3: 80 }, co: {} }
	]
});
const patchA = [
	{ id: 10, name: 'Face', device_id: 1, base_channel: 1, roles: { dimmer: 0 }, category: 'PC' },
	{
		id: 20,
		name: 'Contre',
		device_id: 1,
		base_channel: 2,
		roles: { red: 0, green: 1, blue: 2 },
		category: 'PAR LED'
	},
	{ id: 30, name: 'Latéral', device_id: 1, base_channel: 5, roles: { dimmer: 0 }, category: 'PC' }
];
// La salle B : la face est là (autre adresse), le contre est une découpe, pas de latéral, un douche en plus.
const roomB = {
	nom: 'Salle B',
	W: 10,
	D: 8,
	H: 6,
	sol: 'noir',
	fond: 'cyclo',
	fx: [F(1, 'Face', 'pc', 21), F(2, 'Contre', 'dec', 22), F(3, 'Douche', 'pc', 23)],
	roles: {}
};

test('la fiche d’une salle : plateau, accroche, adresses du patch, rôles ; aucun lien au projet', () => {
	const P = show();
	P.fx[0].ad = 99; // reflet périmé : l'adresse du patch fait foi
	const r = roomOf(P, 'Salle A', patchA);
	assert.equal(r.nom, 'Salle A');
	assert.deepEqual([r.W, r.D, r.H, r.sol, r.fond], [8, 6, 4, 'bois', 'velours']);
	assert.ok(r.fx.every((f) => !('fixture_id' in f)));
	assert.equal(r.fx[0].ad, 1);
	assert.deepEqual(r.roles[2], { red: 0, green: 1, blue: 2 });
	assert.equal(P.fx[0].fixture_id, 10, 'le spectacle n’est pas touché');
});

test('poser une salle copie la fiche et garde les intentions', () => {
	const P = show();
	const { doc, reuse, drop } = pose(P, roomB);
	assert.deepEqual([doc.W, doc.sol, doc.fond, doc.salle], [10, 'noir', 'cyclo', 'Salle B']);
	assert.deepEqual(
		doc.fx.map((f) => f.n),
		['Face', 'Contre', 'Douche']
	);
	assert.ok(
		doc.fx.every((f) => f.fixture_id == null),
		'les fixtures se posent après'
	);
	assert.deepEqual(
		doc.cues.map((c) => [c.n, c.txt, c.scene_id]),
		[
			['Nuit', 'La ville dort', 7],
			['Jour', 'Plein soleil', 8]
		]
	);
	// Niveaux repris par nom ; le neuf part éteint ; le latéral disparu n'a plus de niveau.
	assert.deepEqual(doc.cues[0].lv, { 1: 40, 2: 100, 3: 0 });
	assert.deepEqual(doc.cues[1].lv, { 1: 90, 2: 0, 3: 0 });
	assert.deepEqual(doc.cues[0].co, {}, 'une découpe n’a pas de couleur LED');
	assert.deepEqual(
		[...reuse],
		[
			[1, 10],
			[2, 20]
		]
	);
	assert.deepEqual(drop, [30]);
	// Sans lien vivant : modifier le spectacle ne touche pas la fiche.
	doc.fx[0].x = 5;
	assert.equal(roomB.fx[0].x, 0);
	assert.equal(P.W, 8, 'le spectacle d’origine n’est pas touché');
});

test('le même spectacle posé dans deux salles l’une après l’autre garde ses intentions', () => {
	const roomA = roomOf(show(), 'Salle A', patchA);
	const inB = pose(show(), roomB).doc;
	const back = pose(inB, roomA).doc;
	assert.deepEqual(
		back.cues.map((c) => c.txt),
		['La ville dort', 'Plein soleil']
	);
	assert.equal(back.cues[0].lv[1], 40, 'la face, toujours là, garde son niveau');
	assert.equal(back.cues[0].lv[3], 0, 'le latéral revient éteint : la salle B ne l’avait pas');
});

test('un PAR LED toujours là garde sa couleur', () => {
	const roomC = { ...roomB, fx: [F(4, 'Contre', 'led', 40)] };
	const { doc } = pose(show(), roomC);
	assert.deepEqual(doc.cues[0].co, { 4: '#0040ff' });
	assert.deepEqual(doc.cues[0].lv, { 4: 100 });
});

test('la mémoire est réécrite sur la nouvelle accroche', () => {
	const P = show();
	const oldKeys = usedKeys(P.fx, new Map(patchA.map((p) => [p.id, p])));
	const { doc, reuse } = pose(P, roomB);
	// Nouveau patch : la face reprise (fixture 10) à l'adresse 21, contre (20) en découpe à 22,
	// la douche neuve (40) à 23.
	const patchB = new Map(
		[
			{ id: 10, name: 'Face', device_id: 1, base_channel: 21, roles: { dimmer: 0 } },
			{ id: 20, name: 'Contre', device_id: 1, base_channel: 22, roles: { dimmer: 0 } },
			{ id: 40, name: 'Douche', device_id: 1, base_channel: 23, roles: { dimmer: 0 } }
		].map((p) => [p.id, p])
	);
	doc.fx.forEach((f) => (f.fixture_id = reuse.get(f.id) ?? 40));
	const before = [
		{ device_id: 1, channel: 1, value: 102 },
		{ device_id: 1, channel: 2, value: 0 },
		{ device_id: 1, channel: 3, value: 64 },
		{ device_id: 1, channel: 4, value: 255 },
		{ device_id: 1, channel: 5, value: 153 },
		{ device_id: 1, channel: 200, value: 77 } // une machine à fumée, réglée à la console
	];
	const after = rewrite(before, oldKeys, doc.cues[0], doc.fx, patchB);
	const v = Object.fromEntries(after.map((e) => [e.channel, e.value]));
	assert.deepEqual(v, { 200: 77, 21: 102, 22: 255, 23: 0 });
});

// node --test packs/simu/ui/garland.test.mjs  (lancé aussi par backend/tests/test_simu_garland.py)
// SIMU-05b : une guirlande est une fixture du projet, R, V, B par ampoule.

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { liveCue } from './live.ts';
import { bulbsOf, freeAddress, garlandRoles, placeAt, reconcile } from './patch.ts';
import { pose, roomOf, usedKeys } from './rooms.ts';
import { channels, reconcileScenes } from './scenes.ts';

const G = (over = {}) => ({
	id: 'A',
	n: 'Guirlande avant',
	nb: 16,
	ad: 17,
	c: Array(16).fill('#ffc47a'),
	fixture_id: 40,
	...over
});
const PF = (over = {}) => ({
	id: 40,
	name: 'Guirlande avant',
	device_id: 1,
	base_channel: 17,
	roles: garlandRoles(16),
	category: 'Guirlande',
	...over
});
const cue = (g = {}) => ({ id: 't1', n: 'Nuit', lv: {}, co: {}, g, scene_id: 7 });
const scene = (entries, name = 'Nuit') => ({ id: 7, name, entries });

test('rôles : 3 par ampoule, red_1 green_1 blue_1… à la suite', () => {
	const r = garlandRoles(16);
	assert.equal(Object.keys(r).length, 48);
	assert.deepEqual([r.red_1, r.green_1, r.blue_1, r.red_2, r.blue_16], [0, 1, 2, 3, 47]);
	assert.equal(bulbsOf(r), 16);
	assert.equal(bulbsOf({ dimmer: 0 }), 0);
	assert.equal(bulbsOf(garlandRoles(5)), 5);
});

test('canaux : couleur de l’ampoule × son niveau, à partir de l’adresse', () => {
	const g = G();
	const c = cue({ A: { l: [100, 50], c: ['#ff8000', '#0040ff'] } });
	const ch = channels(c, [g], new Map([[40, PF()]]));
	assert.equal(ch.size, 48);
	assert.deepEqual(
		[17, 18, 19, 20, 21, 22, 23].map((a) => ch.get(`1:${a}`)),
		[255, 128, 0, 0, 32, 128, 0]
	);
	// Sans couleur dans le tableau : celle de la guirlande.
	const d = channels(cue({ A: { l: [0, 0, 100] } }), [g], new Map([[40, PF()]]));
	assert.deepEqual(
		[23, 24, 25].map((a) => d.get(`1:${a}`)),
		[255, 196, 122]
	);
});

test('hors patch : aucun canal', () => {
	const ch = channels(cue({ A: { l: [100] } }), [G({ fixture_id: null })], new Map([[40, PF()]]));
	assert.equal(ch.size, 0);
});

test('une mémoire changée change les ampoules ; une ampoule réglée change la mémoire', () => {
	const g = G(),
		fixtures = [PF()],
		seen = new Map();
	const c = cue({ A: { l: Array(16).fill(0) } });
	reconcileScenes([c], [g], fixtures, [scene([])], seen);
	// À la console : l'ampoule 2 en vert à moitié.
	const { push } = reconcileScenes(
		[c],
		[g],
		fixtures,
		[scene([{ device_id: 1, channel: 21, value: 128 }])],
		seen
	);
	assert.deepEqual(push, []);
	assert.equal(Math.round(c.g.A.l[1]), 50);
	assert.equal(c.g.A.c[1], '#00ff00');
	assert.equal(c.g.A.c[0], '#ffc47a'); // les autres gardent leur couleur
	// Dans le simulateur : l'ampoule 3 à fond, en blanc.
	c.g.A.l[2] = 100;
	c.g.A.c[2] = '#ffffff';
	const r = reconcileScenes(
		[c],
		[g],
		fixtures,
		[scene([{ device_id: 1, channel: 21, value: 128 }])],
		seen
	);
	const got = new Map(r.push[0].entries.map((e) => [e.channel, e.value]));
	assert.deepEqual(
		[23, 24, 25].map((a) => got.get(a)),
		[255, 255, 255]
	);
	assert.equal(got.get(21), 128);
});

test('aller-retour : une mémoire relue ne bouge pas d’un octet', () => {
	const g = G({ nb: 1, c: ['#ffffff'] }),
		fixtures = [PF({ roles: garlandRoles(1) })];
	for (let r = 0; r < 256; r += 5)
		for (let v = 0; v < 256; v += 15)
			for (const b of [0, 7, 128, 255]) {
				const entries = [
					{ device_id: 1, channel: 17, value: r },
					{ device_id: 1, channel: 18, value: v },
					{ device_id: 1, channel: 19, value: b }
				];
				const c = cue({ A: { l: [0] } }),
					seen = new Map();
				reconcileScenes([c], [g], fixtures, [scene(entries)], seen);
				const ch = channels(c, [g], new Map([[40, fixtures[0]]]));
				assert.deepEqual(
					[17, 18, 19].map((a) => ch.get(`1:${a}`)),
					[r, v, b],
					`${r}/${v}/${b}`
				);
				assert.deepEqual(reconcileScenes([c], [g], fixtures, [scene(entries)], seen).push, []);
			}
});

test('le direct allume les ampoules sans toucher au tableau', () => {
	const g = G(),
		c = cue({ A: { l: Array(16).fill(30) } }),
		frame = Array(512).fill(0);
	frame[16] = 255; // canal 17 : rouge de l'ampoule 1
	const n = liveCue(c, [g], new Map([[40, PF()]]), new Map([[1, 0]]), { 0: frame });
	assert.equal(n.g.A.l[0], 100);
	assert.equal(n.g.A.c[0], '#ff0000');
	assert.equal(n.g.A.l[1], 0);
	assert.equal(c.g.A.l[0], 30);
	assert.equal(c.g.A.c, undefined);
});

test('premier canal libre et liaison : la guirlande compte comme un projecteur', () => {
	assert.equal(freeAddress([PF()], 1, [], [G()]), 65);
	assert.equal(freeAddress([PF()], 2, [], [G()]), 1);
	assert.equal(freeAddress([], 1, [], [G({ fixture_id: null, ad: 100, nb: 4 })]), 112);
	const g = G({ ad: 1 });
	reconcile([g], [PF({ base_channel: 30, name: 'Arbre' })], new Map());
	assert.deepEqual([g.n, g.ad], ['Arbre', 30]);
	assert.deepEqual([...usedKeys([g], new Map([[40, PF()]]))].length, 48);
});

test('poser une salle : la guirlande suit son nom, comme un projecteur', () => {
	const P = {
		nom: 'Rhinocéros',
		W: 8,
		D: 6,
		H: 4,
		sol: 'bois',
		fond: 'velours',
		fx: [],
		it: [],
		gu: [G(), G({ id: 'B', n: 'Fond', fixture_id: 41 })],
		cues: [cue({ A: { l: [80] }, B: { l: [60] } })]
	};
	const room = roomOf(P, 'Salle B', [PF()]);
	assert.equal(room.gu[0].fixture_id, undefined);
	room.gu = [
		{ ...room.gu[0], id: 'X', ad: 200 },
		{ ...room.gu[1], id: 'Y', n: 'Neuve' }
	];
	const { doc, reuse, drop } = pose(P, room);
	assert.equal(reuse.get('g:X'), 40);
	assert.equal(reuse.has('g:Y'), false);
	assert.deepEqual(drop, [41]);
	assert.deepEqual(doc.cues[0].g.X.l, [80]);
	assert.deepEqual(doc.cues[0].g.Y.l, Array(16).fill(0));
	// Une fiche d'avant (sans `gu`) : les guirlandes du spectacle restent.
	delete room.gu;
	const old = pose(P, room);
	assert.deepEqual(
		old.doc.gu.map((g) => g.fixture_id),
		[40, 41]
	);
	assert.deepEqual(old.drop, []);
});

test('mettre au patch : à son adresse si elle est libre, sinon au premier canal libre', () => {
	const face = { ...PF({ id: 1, base_channel: 1, roles: { dimmer: 0 } }) };
	assert.equal(placeAt([face], 1, 17, 48), 17);
	// Ancien fichier : la seconde guirlande à 33, dans la plage de la première (17-64).
	assert.equal(placeAt([face, PF()], 1, 33, 48), 65);
	assert.equal(placeAt([face, PF()], 2, 33, 48), 33);
});

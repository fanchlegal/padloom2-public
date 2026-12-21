// node --test packs/simu/ui/pick.test.mjs  (lancé aussi par backend/tests/test_simu_pick.py)

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { choose, inFront, movable, order, segDist } from './pick.ts';

// Bérenger sous la douche : la douche (projecteur 7) un peu plus près du pointeur.
const under = (tab) => [
	{ k: 'f7', o: 'f7', d: 0.5, front: inFront(tab, 'f7') },
	{ k: 'i1', o: 'i1', d: 0.6, front: inFront(tab, 'i1') },
	{ k: 'i4', o: 'i4', d: 1.2, front: inFront(tab, 'i4') } // hors de sa zone
];

test('le plus proche gagne, hors zone ne compte pas', () => {
	const cs = under('env').map((c) => ({ ...c, front: false }));
	assert.deepEqual(
		order(cs).map((c) => c.o),
		['f7', 'i1']
	);
});

test('à égalité, le temps décide : Tableaux → personnage, ailleurs → projecteur', () => {
	assert.equal(choose(under('tab'), null).grab.o, 'i1');
	assert.equal(choose(under('mon'), null).grab.o, 'f7');
	assert.equal(inFront('mon', 't7'), true); // la visée compte comme le projecteur
});

test('premier clic : Bérenger ; re-clic au même endroit : la douche, puis Bérenger', () => {
	const cs = under('tab');
	const a = choose(cs, null);
	assert.deepEqual([a.grab.o, a.fresh], ['i1', true]);
	const b = choose(cs, 'i1');
	assert.deepEqual([b.grab.o, b.fresh, b.next.o], ['i1', false, 'f7']);
	assert.equal(choose(cs, 'f7').next.o, 'i1');
});

test('l’objet choisi s’attrape par une de ses prises, le suivant est un autre objet', () => {
	const cs = [
		{ k: 't7', o: 'f7', d: 0, front: true },
		{ k: 'i1', o: 'i1', d: 0 }
	];
	const r = choose(cs, 'f7');
	assert.deepEqual([r.grab.k, r.next.o], ['t7', 'i1']);
	assert.equal(choose([{ k: 'i1', o: 'i1', d: 0 }], 'i1').next, null);
	assert.equal(choose([], null), null);
});

test('sur la guirlande choisie, un bout passe devant la guirlande entière', () => {
	const cs = [
		{ k: 'g0', o: 'g0', d: 0, front: inFront('mon', 'g0') },
		{ k: 'e0:2', o: 'g0', d: 0.2, front: inFront('mon', 'e0:2') }
	];
	assert.equal(choose(cs, 'g0').grab.k, 'e0:2');
});

test('distance au segment d’une guirlande', () => {
	assert.equal(segDist(0, 5, -10, 0, 10, 0), 5);
	assert.equal(segDist(13, 4, -10, 0, 10, 0), 5);
});

test('tout se déplace sur le plan ; en Vue 3D, seulement la visée ; rien en Envoi', () => {
	assert.deepEqual(
		['f7', 't7', 'g0', 'e0:1', 'i1', 'b0:3'].map((k) => movable('mon', k)),
		[true, true, true, true, true, false]
	);
	assert.deepEqual(
		['f7', 't7', 'g0', 'i1'].map((k) => movable('tab', k)),
		[true, true, false, false]
	);
	assert.deepEqual(
		['f7', 't7', 'g0', 'i1'].map((k) => movable('env', k)),
		[false, false, false, false]
	);
});

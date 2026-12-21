// node --test packs/simu/ui/cues.test.mjs  (lancé aussi par backend/tests/test_simu_cues.py)

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { blankCue, copyCue, dark } from './cues.ts';

const cue = () => ({
	id: 't1',
	de: null,
	scene_id: 4,
	n: 'Fête',
	v: 'A',
	txt: 'la place',
	fd: 3,
	ev: 0,
	lv: { 1: 80, 2: 50 },
	co: { 2: '#ff0000' },
	g: { A: { l: [70, 40], c: ['#ff0000', '#00ff00'] } },
	pl: {
		1: { x: 2, y: 0, z: -3, r: 90, on: 1, p: 'fete' },
		2: { x: 1, y: 0, z: -1, r: 0, on: 1 },
		3: { x: -2, y: 0, z: -2, r: 0, on: 0, p: 'assis' }
	}
});
const P = (c) => ({
	fx: [{ id: 1 }, { id: 2 }, { id: 9 }],
	gu: [{ id: 'A', nb: 2 }],
	it: [
		{ id: 1, t: 'perso' },
		{ id: 2, t: 'table' },
		{ id: 3, t: 'perso' }
	],
	cues: [c]
});

test('+ Nouvelle : tout à 0, rien de posé, places gardées', () => {
	const c = cue(),
		n = blankCue(P(c), c, 't9', 'Mémoire 2');
	assert.deepEqual(n.lv, { 1: 0, 2: 0, 9: 0 });
	assert.deepEqual(n.g.A, { l: [0, 0], c: ['#ff0000', '#00ff00'] });
	for (const k of ['1', '2', '3']) assert.deepEqual(n.pl[k], { ...c.pl[k], on: 0 });
	assert.equal(n.id, 't9');
	assert.equal(n.n, 'Mémoire 2');
	assert.equal(n.txt, '');
	assert.equal(n.scene_id, undefined); // sa mémoire padloom2 sera créée
	assert.deepEqual(c, cue()); // la mémoire de départ n'a pas bougé
});

test('Dupliquer : copie complète (places et présences), mémoire neuve gardée', () => {
	const c = { ...cue(), br: true, sm: true },
		n = copyCue(c, 't5', 'Fête (copie)');
	assert.deepEqual(n.lv, c.lv);
	assert.deepEqual(n.co, c.co);
	assert.deepEqual(n.g, c.g);
	assert.deepEqual(n.pl, c.pl);
	assert.notEqual(n.pl, c.pl);
	for (const k of ['br', 'sm', 'scene_id']) assert.equal(n[k], undefined);
	assert.equal(n.de, null);
	assert.equal(n.v, 'A');
});

test('Éteindre pour regarder : une copie, la mémoire intacte', () => {
	const c = cue(),
		d = dark(c, ['f1', 'gA', 'gZ']);
	assert.equal(d.lv[1], 0);
	assert.equal(d.lv[2], 50);
	assert.deepEqual(d.g.A.l, [0, 0]);
	assert.deepEqual(c, cue());
});

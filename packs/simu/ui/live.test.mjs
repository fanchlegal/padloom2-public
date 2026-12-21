// node --test packs/simu/ui/live.test.mjs  (lancé aussi par backend/tests/test_simu_live.py)

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { liveCue } from './live.ts';

const fx = [
	{ id: 1, t: 'pc', fixture_id: 10 },
	{ id: 2, t: 'led', fixture_id: 20 },
	{ id: 3, t: 'pc', fixture_id: null },
	{ id: 4, t: 'pc', fixture_id: 40 }
];
const fixtures = [
	{ id: 10, device_id: 1, base_channel: 5, roles: { dimmer: 0 } },
	{ id: 20, device_id: 1, base_channel: 10, roles: { red: 0, green: 1, blue: 2 } },
	{ id: 40, device_id: 2, base_channel: 1, roles: { dimmer: 0 } } // univers jamais reçu
];
const patch = new Map(fixtures.map((p) => [p.id, p]));
const universe = new Map([
	[1, 3],
	[2, 4]
]);
const cue = { id: 't1', lv: { 1: 10, 2: 10, 3: 80, 4: 30 }, co: { 2: '#ffffff' }, pl: { 1: 'x' } };
const frame = (set) => {
	const u = new Array(512).fill(0);
	for (const [ch, v] of Object.entries(set)) u[ch - 1] = v;
	return { 3: u };
};

test('les trames donnent niveaux et couleurs, le reste vient du tableau', () => {
	const n = liveCue(cue, fx, patch, universe, frame({ 5: 255, 10: 128, 11: 0, 12: 64 }));
	assert.equal(n.lv[1], 100);
	// PAR LED sans dimmer : niveau = la plus forte couleur, couleur ramenée à pleine
	assert.equal(Math.round(n.lv[2]), 50);
	assert.equal(n.co[2], '#ff0080');
	assert.equal(n.lv[3], 80); // hors patch
	assert.equal(n.lv[4], 30); // univers jamais reçu
	assert.equal(n.pl, cue.pl); // placements du tableau actif
	assert.equal(cue.lv[1], 10); // le tableau lui-même n'est pas touché
});

test('noir : niveaux à 0, couleur LED gardée', () => {
	const n = liveCue(cue, fx, patch, universe, frame({}));
	assert.deepEqual([n.lv[1], n.lv[2], n.co[2]], [0, 0, '#ffffff']);
});


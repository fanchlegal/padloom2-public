// node --test packs/base/widgets/pad_hold/hold.test.mjs

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { advance, begin, durationOf, FROZEN_MS, inside } from './hold.ts';

test('la durée : jamais nulle, quoi que contienne le champ', () => {
	assert.equal(durationOf(1.5), 1500);
	for (const bad of [undefined, null, '', 'abc', NaN, 0]) assert.equal(durationOf(bad), 2000);
	assert.equal(durationOf(0.01), 500);
	assert.equal(durationOf(-3), 500);
	assert.equal(durationOf(2000), 10_000);
});

test('le temps tenu est la somme des images', () => {
	let hold = begin('pointer', 1000);
	for (let t = 1016; t <= 1160; t += 16) hold = advance(hold, t);
	assert.equal(hold.heldMs, 160);
});

test('page figée : ce temps-là ne compte pas, même s’il aurait suffi', () => {
	let hold = advance(begin('Space', 0), 16);
	hold = advance(hold, 16 + 5000);
	assert.equal(hold.heldMs, 16);
	hold = advance(hold, 16 + 5000 + FROZEN_MS);
	assert.equal(hold.heldMs, 16 + FROZEN_MS);
	assert.equal(advance(hold, 0).heldMs, hold.heldMs); // horloge qui recule
});

test('dedans, dehors, sur le bord', () => {
	const box = { left: 10, right: 20, top: 10, bottom: 20 };
	assert.ok(inside(box, { x: 10, y: 20 }));
	assert.ok(!inside(box, { x: 21, y: 15 }));
	assert.ok(!inside(box, { x: 15, y: 9 }));
});

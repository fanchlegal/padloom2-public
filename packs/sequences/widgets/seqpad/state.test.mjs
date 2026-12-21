// node --test packs/sequences/widgets/seqpad/state.test.mjs

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { padState } from './state.ts';

const run = (position, total, paused = false) => ({ position, total, paused, fired: null });

test('séquence absente des lectures (finie, arrêtée, jamais lancée) : repos', () => {
	assert.deepEqual(padState({}, 3), { state: 'idle', progress: 0 });
	assert.deepEqual(padState({ 4: run(1, 10) }, 3), { state: 'idle', progress: 0 });
	assert.deepEqual(padState({ 3: run(1, 10) }, undefined), { state: 'idle', progress: 0 });
});

test('sa séquence joue : allumé, avec la progression', () => {
	assert.deepEqual(padState({ 3: run(5, 10) }, 3), { state: 'playing', progress: 0.5 });
});

test('en pause, durée nulle, position au-delà de la fin', () => {
	assert.equal(padState({ 3: run(5, 10, true) }, 3).state, 'paused');
	assert.equal(padState({ 3: run(5, 0) }, 3).progress, 0);
	assert.equal(padState({ 3: run(12, 10) }, 3).progress, 1);
});

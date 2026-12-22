// node --test packs/base/widgets/conduite_go/go.test.mjs

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { press, START, toggle } from '../conduite/state.ts';
import { advance, nextOf } from './go.ts';

const line = (id, pad) => ({ id, pad, text: '', note: '' });
const show = [line('a', 1), line('b', 2), line('entracte', null), line('c', 3)];
const pads = new Set([1, 2, 3]);
const go = (list, s, known = pads) => advance(list, s, nextOf(list, s, known));

test('GO déroule la liste, enjambe et coche une ligne sans pad, puis s’arrête', () => {
	let s = go(show, START);
	assert.deepEqual(s, { current: 'a', done: [] });
	s = go(show, s);
	s = go(show, s);
	assert.deepEqual(s, { current: 'c', done: ['a', 'b', 'entracte'] });
	assert.equal(nextOf(show, s, pads), null);
});

test('un pad touché recale GO, en avant comme en arrière', () => {
	let s = press(show, START, 2);
	assert.equal(nextOf(show, s, pads).id, 'c');
	s = press(show, s, 1);
	assert.equal(nextOf(show, s, pads).id, 'b');
});

test('le même pad deux fois de suite, ou en reprise : GO avance quand même', () => {
	const twice = [line('a', 1), line('a2', 1), line('b', 2), line('a3', 1)];
	let s = go(twice, START);
	s = go(twice, s);
	assert.equal(s.current, 'a2');
	// L'écho du pad lancé par GO, renvoyé par le serveur, ne déplace rien.
	assert.equal(press(twice, s, 1), s);
	s = go(twice, go(twice, s));
	assert.equal(s.current, 'a3');
	assert.equal(press(twice, s, 1), s);
});

test('un passage terminé à la main : GO ne repart pas du début', () => {
	const s = toggle(go(show, go(show, START)), 'b');
	assert.equal(s.current, null);
	assert.equal(nextOf(show, s, pads).id, 'c');
});

test('un pad supprimé est sauté et reste décoché ; liste vide : rien à lancer', () => {
	const s = go(show, go(show, START), new Set([1, 3]));
	const after = go(show, go(show, START, new Set([1, 3])), new Set([1, 3]));
	assert.equal(s.current, 'c');
	assert.deepEqual(after, { current: 'c', done: ['a', 'entracte'] });
	assert.equal(nextOf([], START, pads), null);
});

// node --test packs/base/widgets/conduite/state.test.mjs

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { press, START, titleOf, toggle } from './state.ts';

const line = (id, pad) => ({ id, pad, text: '', note: '' });
const show = [line('a', 1), line('b', 2), line('entracte', null), line('c', 3)];

test('chaque pad touché devient le passage en cours et coche le précédent', () => {
	let s = press(show, START, 1);
	assert.deepEqual(s, { current: 'a', done: [] });
	s = press(show, s, 2);
	assert.deepEqual(s, { current: 'b', done: ['a'] });
});

test('sauter un passage le laisse décoché', () => {
	const s = press(show, press(show, START, 1), 3);
	assert.deepEqual(s, { current: 'c', done: ['a'] });
});

test('revenir en arrière garde ce qui est joué, sans doublon', () => {
	let s = press(show, press(show, press(show, START, 1), 2), 1);
	assert.deepEqual(s, { current: 'a', done: ['a', 'b'] });
	s = press(show, s, 3);
	assert.deepEqual(s, { current: 'c', done: ['a', 'b'] });
});

test('retoucher le pad en cours, ou un pad hors de la liste, ne change rien', () => {
	const s = press(show, START, 2);
	assert.equal(press(show, s, 2), s);
	assert.equal(press(show, s, 99), s);
});

test('un pad présent deux fois : la prochaine occurrence', () => {
	const twice = [line('a', 1), line('b', 2), line('reprise', 1)];
	let s = press(twice, START, 1);
	assert.equal(s.current, 'a');
	s = press(twice, press(twice, s, 2), 1);
	assert.equal(s.current, 'reprise');
});

test('à la main : décocher, cocher, terminer le passage en cours', () => {
	const s = press(show, press(show, START, 1), 2);
	assert.deepEqual(toggle(s, 'a'), { current: 'b', done: [] });
	assert.deepEqual(toggle(s, 'entracte'), { current: 'b', done: ['a', 'entracte'] });
	assert.deepEqual(toggle(s, 'b'), { current: null, done: ['a', 'b'] });
});

test('le titre : le texte, sinon le pad, et toujours quelque chose à lire', () => {
	const pads = [
		{ local_no: 1, style: { label: 'Ouverture' } },
		{ local_no: 2, style: {} }
	];
	assert.equal(titleOf({ ...line('a', 1), text: 'Entrée' }, pads), 'Entrée');
	assert.equal(titleOf(line('a', 1), pads), 'Ouverture');
	assert.equal(titleOf(line('b', 2), pads), 'Pad 2');
	assert.equal(titleOf(line('supprimé', 9), pads), 'Pad 9');
	assert.equal(titleOf(line('entracte', null), pads), 'Sans titre');
});

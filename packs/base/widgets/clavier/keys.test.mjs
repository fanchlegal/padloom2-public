// node --test packs/base/widgets/clavier/keys.test.mjs

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { isTyping, learn, lineFor } from './keys.ts';

const press = (key, code, more = {}) => ({
	key,
	code,
	repeat: false,
	ctrlKey: false,
	metaKey: false,
	altKey: false,
	isComposing: false,
	...more
});
const lines = [
	{ id: 'a', code: 'KeyA', name: 'A', pad: 1 },
	{ id: 'b', code: 'PageDown', name: 'Page suivante', pad: 2 }
];

test('une touche associée désigne sa ligne, les autres restent au navigateur', () => {
	assert.equal(lineFor(lines, press('a', 'KeyA'), false)?.pad, 1);
	assert.equal(lineFor(lines, press('PageDown', 'PageDown'), false)?.pad, 2);
	assert.equal(lineFor(lines, press('z', 'KeyZ'), false), undefined);
});

test('Maj et Verr. Maj ne changent pas la touche', () => {
	assert.equal(lineFor(lines, press('A', 'KeyA'), false)?.pad, 1);
});

test('rien avec Ctrl, Cmd ou Alt, ni pendant qu’on écrit', () => {
	for (const mod of ['ctrlKey', 'metaKey', 'altKey', 'isComposing'])
		assert.equal(lineFor(lines, press('a', 'KeyA', { [mod]: true }), false), undefined);
	assert.equal(lineFor(lines, press('a', 'KeyA'), true), undefined);
});

test('une touche tenue garde sa ligne : le widget doit encore bloquer le défilement', () => {
	assert.equal(lineFor(lines, press('PageDown', 'PageDown', { repeat: true }), false)?.pad, 2);
});

test('une télécommande sans `code` se reconnaît à `key`', () => {
	const learned = learn(press('PageDown', ''));
	assert.deepEqual(learned, { code: 'PageDown', name: 'Page suivante' });
	assert.equal(lineFor(lines, press('PageDown', ''), false)?.pad, 2);
});

test('apprendre : un nom lisible', () => {
	assert.deepEqual(learn(press('a', 'KeyQ')), { code: 'KeyQ', name: 'A' });
	assert.equal(learn(press(' ', 'Space')).name, 'Espace');
	assert.equal(learn(press('1', 'Numpad1')).name, '1 (pavé num.)');
	assert.equal(learn(press('Dead', 'BracketLeft')).name, 'BracketLeft');
});

test('apprendre : ni touche seule sans effet, ni raccourci, ni touche encore tenue', () => {
	for (const key of ['Escape', 'Tab', 'Shift', 'Control', 'Alt', 'Meta', 'CapsLock'])
		assert.equal(learn(press(key, key)), null);
	assert.equal(learn(press('a', 'KeyA', { metaKey: true })), null);
	assert.equal(learn(press('Enter', 'Enter', { repeat: true })), null);
});

test('on écrit dans un champ de texte, pas dans une case ni un curseur', () => {
	assert.equal(isTyping({ tagName: 'INPUT', type: 'text' }), true);
	assert.equal(isTyping({ tagName: 'INPUT', type: 'number' }), true);
	assert.equal(isTyping({ tagName: 'TEXTAREA' }), true);
	assert.equal(isTyping({ tagName: 'SELECT' }), true);
	assert.equal(isTyping({ tagName: 'DIV', isContentEditable: true }), true);
	assert.equal(isTyping({ tagName: 'INPUT', type: 'checkbox' }), false);
	assert.equal(isTyping({ tagName: 'INPUT', type: 'range' }), false);
	assert.equal(isTyping({ tagName: 'BUTTON' }), false);
	assert.equal(isTyping(null), false);
});

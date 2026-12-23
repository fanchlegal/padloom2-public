// node --test frontend/tests/block-history.test.mjs

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { commit, goTo, redo, start, undo } from '../src/routes/widgets/[id]/blocks/history.ts';

const labels = (steps) => steps.map((s) => s.label);

test('chaque geste s’annule et se rétablit, dans l’ordre, avec son nom', () => {
	let h = commit(commit(start('0'), '1', 'Ajout'), '2', 'Liaison');
	h = undo(h);
	assert.equal(h.present, '1');
	assert.deepEqual([labels(h.past), labels(h.future)], [['Ajout'], ['Liaison']]);
	h = undo(h);
	assert.equal(h.present, '0');
	assert.equal(undo(h), h);
	h = redo(redo(h));
	assert.equal(h.present, '2');
	assert.deepEqual(labels(h.past), ['Ajout', 'Liaison']);
	assert.equal(redo(h), h);
});

test('rien d’enregistré n’a changé : pas d’étape, et « Rétablir » reste possible', () => {
	const h = undo(commit(start('0'), '1', 'Ajout'));
	assert.equal(commit(h, '0', 'Déplacement'), h);
});

test('un geste après une annulation efface ce qui restait à rétablir', () => {
	const h = commit(undo(commit(start('0'), '1', 'Ajout')), '2', 'Ajout');
	assert.deepEqual([h.past.length, h.future.length], [1, 0]);
	assert.equal(undo(h).present, '0');
});

test('une frappe continue fait une étape ; une pause, un autre champ ou une annulation la coupe', () => {
	let h = commit(start('0'), 'a', 'Réglage', 'n1:nom', 1000);
	h = commit(h, 'ab', 'Réglage', 'n1:nom', 1900);
	h = commit(h, 'abc', 'Réglage', 'n1:nom', 2800);
	assert.equal(h.past.length, 1);
	assert.equal(undo(h).present, '0');
	assert.equal(commit(h, 'abcd', 'Réglage', 'n1:nom', 3800).past.length, 2);
	assert.equal(commit(h, 'x', 'Réglage', 'n1:url', 2900).past.length, 2);
	h = commit(undo(h), 'z', 'Réglage', 'n1:nom', 2900);
	assert.equal(h.past.length, 1);
	assert.equal(undo(h).present, '0');
});

test('des gestes sans clé ne se fondent jamais', () => {
	const h = commit(commit(start('0'), '1', 'Ajout', '', 10), '2', 'Ajout', '', 11);
	assert.equal(h.past.length, 2);
});

test('tapé puis effacé : l’étape disparaît, la frappe suivante en ouvre une neuve', () => {
	let h = commit(start('0'), '1', 'Ajout', '', 0);
	h = commit(h, '1a', 'Réglage', 'k', 10);
	h = commit(h, '1', 'Réglage', 'k', 20);
	assert.deepEqual(labels(h.past), ['Ajout']);
	h = commit(h, '1b', 'Réglage', 'k', 30);
	assert.equal(undo(h).present, '1');
});

test('cent étapes gardées', () => {
	let h = start('0');
	for (let i = 1; i <= 130; i++) h = commit(h, String(i), 'Ajout');
	assert.equal(h.past.length, 100);
	while (undo(h) !== h) h = undo(h);
	assert.equal(h.present, '30');
});

test('revenir à ce que le serveur a, des deux côtés, sans rien perdre', () => {
	const h = commit(commit(start('0'), '1', 'Ajout'), '2', 'Ajout');
	const back = goTo(h, '0');
	assert.deepEqual([back.present, back.future.length], ['0', 2]);
	assert.deepEqual([goTo(back, '2').present, goTo(back, '2').past.length], ['2', 2]);
	assert.equal(goTo(h, 'inconnu'), h);
	assert.equal(goTo(h, '2'), h);
});

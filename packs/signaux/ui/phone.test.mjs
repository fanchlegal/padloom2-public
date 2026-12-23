// node --test packs/signaux/ui/phone.test.mjs

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { Finger, front, problemFate, settled, vanished } from './phone.ts';

const from = (over) => ({
	de: 'Régie',
	message: 'attends',
	geste: 'm1',
	depuis: 1,
	vu: false,
	...over
});
const phone = (over) => ({
	t: 0,
	signal: 'repos',
	geste: '',
	depuis: 0,
	pret: false,
	existe: true,
	ecrans: true,
	presents: ['Régie'],
	moi: null,
	autres: [],
	...over
});
const problem = (over, presents = ['Régie']) =>
	phone({
		presents,
		moi: { message: 'probleme', geste: 'p1', depuis: 5, affiche: [], vus: [], ...over }
	});

test('un signal passe devant un message, et le message non vu revient', () => {
	const autres = [from()];
	const prepare = front(phone({ signal: 'prepare', geste: 's1', autres }), false);
	assert.deepEqual(prepare, {
		phase: 'prepare',
		message: null,
		waiting: 1,
		target: 'signal s1'
	});
	const top = front(phone({ signal: 'top', geste: 's2', depuis: 3, autres }), false);
	assert.deepEqual([top.message, top.target], [null, '']);
	assert.equal(front(phone({ signal: 'top', depuis: 10, autres }), false).target, 'message m1');
	assert.equal(front(phone({ autres }), false).message.geste, 'm1');
	assert.equal(front(phone({ autres: [from({ vu: true })] }), false).message, null);
});

test('deux messages : l’un après l’autre ; liaison perdue ou poste effacé : aucun', () => {
	const autres = [from({ vu: true }), from({ geste: 'm2' }), from({ geste: 'm3' })];
	const shown = front(phone({ autres }), false);
	assert.deepEqual([shown.message.geste, shown.waiting], ['m2', 1]);
	assert.equal(front(phone({ autres }), true).target, '');
	assert.equal(front(phone({ autres, existe: false }), false).target, '');
	assert.equal(front(null, false).target, '');
});

test('un doigt répond dès qu’il se pose, et une seule fois', () => {
	const finger = new Finger();
	finger.show('signal s1', 1000);
	assert.equal(finger.down(1300), 'signal s1');
	assert.equal(finger.click(2200), ''); // levé tard : le clic qui suit ne compte pas
});

test('un doigt posé avant un signal n’y répond pas, même levé bien après', () => {
	const finger = new Finger();
	assert.equal(finger.down(1000), '');
	finger.show('signal s1', 1100);
	assert.equal(finger.click(3000), '');
	assert.equal(finger.down(3100), 'signal s1');
});

test('un doigt déjà en route, ou qui insiste, ne répond pas à ce qui vient d’arriver', () => {
	const finger = new Finger();
	finger.show('message m1', 1000);
	assert.equal(finger.down(1150), '');
	assert.equal(finger.click(1200), '');
	assert.equal(finger.down(1400), 'message m1');
	finger.click(1450);
	finger.show('message m2', 1460);
	assert.equal(finger.down(1800), ''); // lisible, mais c'est le même doigt qui insiste
	finger.click(1850);
	assert.equal(finger.down(2000), 'message m2');
});

test('au clavier, sans doigt posé, le clic répond', () => {
	const finger = new Finger();
	finger.show('signal s1', 1000);
	assert.equal(finger.click(1300), 'signal s1');
});

test('« Problème » : le téléphone dit qui l’a vu, jamais « vu » tout court', () => {
	assert.equal(problemFate(phone()).text, '');
	assert.equal(problemFate(problem({}, [])).tone, 'alerte');
	assert.equal(problemFate(problem({ depuis: 0.2 })).text, 'Envoi…');
	assert.equal(problemFate(problem({})).text, 'Pas encore affiché');
	assert.equal(problemFate(problem({ affiche: ['Régie'] })).text, 'Pas encore vu. Affiché : Régie');
	assert.deepEqual(problemFate(problem({ vus: ['Régie'] })), { text: 'Vu : Régie', tone: 'bien' });
	assert.equal(problemFate(problem({ vus: ['Plateau'] }, ['Plateau', 'Régie'])).tone, 'calme');
});

test('un envoi est confirmé par le serveur, un retrait aussi si un autre l’a devancé', () => {
	const send = { geste: 'p1', vise: '', failed: false };
	assert.ok(!settled(send, null));
	assert.ok(settled(send, { geste: 'p1' }));
	const withdraw = { geste: 'r1', vise: 'p1', failed: false };
	assert.ok(!settled(withdraw, { geste: 'p1' }));
	assert.ok(settled(withdraw, { geste: 'r1' }));
	assert.ok(settled(withdraw, { geste: 'r9' }));
});

test('un « Problème » disparu sans ce téléphone se dit', () => {
	const gone = (moi) => vanished(problem({}), phone({ moi }), 'r1');
	assert.equal(gone(null), 'efface');
	assert.equal(gone({ message: '', geste: 'r1' }), '');
	assert.equal(gone({ message: '', geste: 'r2' }), 'retire');
	assert.equal(gone({ message: 'probleme', geste: 'p2' }), '');
	assert.equal(vanished(null, phone(), ''), '');
});

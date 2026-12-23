// node --test packs/signaux/ui/messages.test.mjs

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { Arrivals, fate, forgotten } from './messages.ts';

const from = (over) => ({
	de: 'Régie',
	message: 'attends',
	geste: 'g1',
	depuis: 0.1,
	vu: false,
	...over
});
const thread = (moi, presents = ['Régie']) => ({
	t: 0,
	presents,
	moi: moi && { message: 'pret', geste: 'g', depuis: 5, affiche: [], vus: [], ...moi },
	autres: []
});

test('un message reçu à temps reste neuf tant que personne ne l’a touché', () => {
	const arrivals = new Arrivals();
	arrivals.note([from()], 1000);
	arrivals.note([from({ depuis: 60 })], 61_000);
	assert.equal(arrivals.look(from({ depuis: 60 })), 'neuf');
	assert.equal(arrivals.shownFor(from(), 1300), 300);
	assert.equal(arrivals.look(from({ vu: true })), 'vu');
});

test('un message découvert après une coupure ou un rechargement n’est pas neuf', () => {
	const arrivals = new Arrivals();
	arrivals.note([from({ depuis: 120 })], 1000);
	assert.equal(arrivals.look(from({ depuis: 120 })), 'ancien');
	// Le suivant, lui, arrive à l'heure ; et le premier, remplacé, est oublié.
	arrivals.note([from({ geste: 'g2' })], 2000);
	assert.equal(arrivals.look(from({ geste: 'g2' })), 'neuf');
});

test('« Vu » n’est dit que si quelqu’un l’a touché', () => {
	assert.equal(fate(thread(null)).text, '');
	assert.equal(fate(thread({ message: '' })).text, '');
	assert.deepEqual(fate(thread({}, [])), { text: 'Pas reçu', tone: 'alerte' });
	assert.equal(fate(thread({ depuis: 0.3 })).text, 'Envoi…');
	assert.equal(fate(thread({})).text, 'Pas encore affiché');
	assert.equal(fate(thread({ affiche: ['Régie'] })).text, 'Pas encore vu');
	assert.deepEqual(fate(thread({ vus: ['Régie'] })), { text: 'Vu', tone: 'bien' });
	// Vu, puis l'écran d'en face s'éteint : c'est toujours vrai.
	assert.equal(fate(thread({ vus: ['Régie'] }, [])).text, 'Vu');
});

test('trois postes : on lit qui l’a vu, et ce n’est vert que si tous l’ont vu', () => {
	const two = ['Cour', 'Régie'];
	assert.deepEqual(fate(thread({ affiche: two, vus: ['Cour'] }, two)), {
		text: 'Vu : Cour',
		tone: 'calme'
	});
	assert.equal(fate(thread({ vus: two }, two)).tone, 'bien');
	assert.deepEqual(fate(thread({ affiche: ['Cour'] }, two)), {
		text: 'Affiché : Cour',
		tone: 'alerte'
	});
	assert.equal(fate(thread({}, two)).text, 'Pas encore affiché');
});

test('une tablette et un téléphone au même poste : « Vu » tout court seulement si les deux l’ont vu', () => {
	const half = ['Plateau (1 sur 2)'];
	assert.deepEqual(fate(thread({ vus: half }, ['Plateau'])), {
		text: 'Vu : Plateau (1 sur 2)',
		tone: 'calme'
	});
	assert.equal(fate(thread({ affiche: half }, ['Plateau'])).text, 'Affiché : Plateau (1 sur 2)');
	assert.equal(fate(thread({ vus: ['Plateau'] }, ['Plateau'])).text, 'Vu');
});

test('un redémarrage du serveur efface un message ; le retirer, non', () => {
	assert.ok(forgotten(thread({}), thread(null)));
	assert.ok(!forgotten(thread({}), thread({ message: '', geste: 'g2' })));
	assert.ok(!forgotten(thread({ message: '' }), thread(null)));
	assert.ok(!forgotten(null, thread(null)));
});

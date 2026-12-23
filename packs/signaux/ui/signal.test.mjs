// node --test packs/signaux/ui/signal.test.mjs

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { ServerClock } from './clock.ts';
import { ago, phase, summary } from './signal.ts';

const phone = (over) => ({
	t: 0,
	signal: 'repos',
	geste: 'g',
	depuis: 0,
	pret: false,
	existe: true,
	...over
});
const booth = (over) => ({
	t: 0,
	signal: 'repos',
	geste: 'g',
	depuis: 5,
	telephones: 1,
	recus: 1,
	prets: 0,
	...over
});
const said = (over) => summary(booth(over), false);

test('liaison perdue : aucune couleur, quel que soit le dernier signal', () => {
	assert.equal(phase(phone({ signal: 'top' }), true), 'perdu');
	assert.equal(phase(null, false), 'perdu');
	assert.equal(summary(booth({ signal: 'prepare', prets: 1 }), true).tone, 'alerte');
});

test('un « Top » ancien n’est plus un « Top », un « Prépare-toi » attend', () => {
	assert.equal(phase(phone({ signal: 'top', depuis: 9.9 }), false), 'top');
	assert.equal(phase(phone({ signal: 'top', depuis: 10 }), false), 'passe');
	assert.equal(phase(phone({ signal: 'prepare', depuis: 900 }), false), 'prepare');
});

test('un poste effacé se dit, même avec un signal en cours', () => {
	assert.equal(phase(phone({ signal: 'top', existe: false }), false), 'absent');
});

test('la régie sait si le signal est affiché, et qui a répondu', () => {
	assert.deepEqual(said({ telephones: 0, recus: 0 }), { text: 'Aucun téléphone', tone: 'alerte' });
	assert.equal(said({}).text, 'Au repos');
	assert.equal(said({ signal: 'top', recus: 0, depuis: 0.2 }).text, 'Envoi…');
	assert.deepEqual(said({ signal: 'top', recus: 0 }), {
		text: 'Pas encore affiché',
		tone: 'alerte'
	});
	assert.equal(said({ signal: 'top' }).text, 'Affiché');
	assert.equal(said({ signal: 'prepare' }).text, 'Affiché, sans réponse');
	assert.deepEqual(said({ signal: 'prepare', prets: 1 }), { text: 'Prêt', tone: 'bien' });
});

test('deux téléphones : « Prêt » n’est vert que si les deux ont répondu', () => {
	const two = { signal: 'prepare', telephones: 2, recus: 2 };
	assert.deepEqual(said({ ...two, prets: 1 }), { text: 'Prêt : 1 sur 2', tone: 'calme' });
	assert.deepEqual(said({ ...two, prets: 2 }), { text: 'Prêt : 2 sur 2', tone: 'bien' });
	assert.equal(said({ ...two, recus: 1 }).text, 'Pas encore affiché : 1 sur 2');
});

test('l’heure du serveur : un message en retard se reconnaît, une horloge fausse ne gêne pas', () => {
	const clock = new ServerClock();
	assert.ok(clock.fresh(100, 5_000_000));
	assert.ok(clock.fresh(101, 5_001_200)); // 200 ms de trajet en plus
	assert.ok(!clock.fresh(102, 5_009_000)); // 7 s de retard
	assert.ok(clock.fresh(109, 5_009_050));
	assert.equal(clock.at(5_010_000), 110);
});

test('l’âge se lit d’un coup', () => {
	assert.equal(ago(12.7), '12 s');
	assert.equal(ago(125), '2 min');
	assert.equal(ago(9000), 'plus d’une heure');
});

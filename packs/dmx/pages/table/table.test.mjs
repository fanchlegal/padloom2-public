// node --test packs/dmx/pages/table/table.test.mjs

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { channelNames, Moves, search } from './table.ts';

test('un fader glissé : une seule valeur par canal, la dernière', () => {
	const moves = new Moves();
	for (let v = 0; v <= 200; v++) moves.move(5, v);
	moves.move(6, 10);
	assert.deepEqual(moves.take(), { n: 1, canaux: { 5: 200, 6: 10 }, rendre: false });
	assert.equal(moves.take(), null);
});

test('un canal suit le serveur seulement une fois sa dernière valeur confirmée', () => {
	const moves = new Moves();
	moves.move(5, 100);
	assert.ok(moves.pending(5));
	moves.take();
	moves.move(5, 120); // le doigt continue pendant que le premier ordre voyage
	moves.confirm(1);
	assert.ok(moves.pending(5));
	assert.equal(moves.take().n, 2);
	moves.confirm(2);
	assert.ok(!moves.pending(5));
});

test('rendre part même sans fader en attente, et emporte celui qui attend', () => {
	const moves = new Moves();
	assert.deepEqual(moves.take({ rendre: true }), { n: 1, canaux: {}, rendre: true });
	moves.move(1, 9);
	assert.deepEqual(moves.take({ rendre: true }), { n: 2, canaux: { 1: 9 }, rendre: true });
});

test('liaison perdue : rien ne part au retour', () => {
	const moves = new Moves();
	moves.move(1, 255);
	moves.forget();
	assert.equal(moves.take(), null);
	assert.ok(!moves.pending(1));
});

const fx = (name, device_id, base_channel, roles) => ({ name, device_id, base_channel, roles });
const fixtures = [
	fx('PAR Cour', 1, 10, { red: 0, green: 1 }),
	fx('PC Face', 1, 11, { dimmer: 0 }),
	fx('Autre univers', 2, 1, { dimmer: 0 }),
	fx('Trop loin', 1, 512, { red: 0, green: 1 })
];

test('les noms : le bon périphérique, une adresse partagée, rien au-delà de 512', () => {
	const names = channelNames(fixtures, 1);
	assert.equal(names.length, 512);
	assert.equal(names[0], '');
	assert.equal(names[9], 'PAR Cour red');
	assert.equal(names[10], 'PAR Cour green / PC Face dimmer');
	assert.equal(names[511], 'Trop loin red');
});

test('chercher par numéro, par nom et rôle, ou tout', () => {
	const names = channelNames(fixtures, 1);
	assert.equal(search('', names).length, 512);
	assert.deepEqual(search(' 11 ', names), [11]);
	assert.deepEqual(search('513', names), []);
	assert.deepEqual(search('par RED', names), [10]);
	assert.deepEqual(search('pc', names), [11]);
});

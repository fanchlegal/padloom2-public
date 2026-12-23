// node --test packs/base/widgets/chronometre/time.test.mjs

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { clock, elapsedAt, sync } from './time.ts';

const on = (secondes) => ({ en_marche: true, secondes });
const off = (secondes) => ({ en_marche: false, secondes });

test('le temps court entre deux réponses, sans compter de tics, et s’arrête', () => {
	const a = sync(null, on(100), 5000, 5000);
	assert.equal(elapsedAt(a, 5000), 100);
	assert.equal(elapsedAt(a, 5000 + 3_600_000), 3700); // une heure en arrière-plan
	assert.equal(elapsedAt(sync(a, off(130), 9000, 9000), 99_000), 130);
});

test('une réponse lente compte son trajet', () => {
	assert.equal(elapsedAt(sync(null, on(10), 1000, 1400), 1400), 10.2);
});

test('un petit écart ne recale pas : l’affichage ne recule jamais', () => {
	const a = sync(null, on(10), 0, 0);
	assert.equal(sync(a, on(11.8), 2000, 2000), a);
	assert.equal(sync(a, on(12.2), 2000, 2000), a);
});

test('un vrai écart recale : ordinateur mis en veille, remise à zéro puis redémarrage ailleurs', () => {
	const a = sync(null, on(10), 0, 0);
	assert.equal(elapsedAt(sync(a, on(600), 2000, 2000), 2000), 600);
	assert.equal(elapsedAt(sync(a, on(1), 2000, 2000), 2000), 1);
});

test('repartir de l’arrêt prend toujours l’état du serveur', () => {
	const a = sync(null, off(10), 0, 0);
	assert.equal(elapsedAt(sync(a, on(10), 5000, 5000), 6000), 11);
});

test('l’affichage porte toujours les heures', () => {
	assert.equal(clock(0), '0:00:00');
	assert.equal(clock(62.9), '0:01:02');
	assert.equal(clock(3599.99), '0:59:59');
	assert.equal(clock(3600), '1:00:00');
	assert.equal(clock(90_061), '25:01:01');
});

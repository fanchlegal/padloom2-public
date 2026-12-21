// node --test packs/simu/ui/patch.test.mjs  (lancé aussi par backend/tests/test_simu_patch.py)

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { freeAddress, kindOf, oldLeds, reconcile, retypeRoles, rolesFor } from './patch.ts';

const fx = (id, ad, fixture_id = null, t = 'pc') => ({ id, t, n: `P${id}`, ad, fixture_id });
const pf = (id, base_channel, name = `P${id}`, roles = { dimmer: 0 }) => ({
	id,
	name,
	device_id: 1,
	base_channel,
	roles,
	category: null
});

test('rôles selon le type', () => {
	assert.deepEqual(rolesFor('pc'), { dimmer: 0 });
	assert.deepEqual(rolesFor('dec'), { dimmer: 0 });
	assert.deepEqual(rolesFor('led'), { red: 0, green: 1, blue: 2 });
	assert.equal(kindOf(rolesFor('led')), 'led');
	assert.equal(kindOf({ dimmer: 0, pan: 1 }), 'pc');
});

test('changer de type réécrit les rôles par défaut, pas ceux d’un autre mode DMX', () => {
	assert.deepEqual(retypeRoles('pc', 'led', { dimmer: 0 }), rolesFor('led'));
	assert.equal(retypeRoles('pc', 'dec', { dimmer: 0 }), null);
	assert.deepEqual(retypeRoles('led', 'pc', { red: 0, green: 1, blue: 2 }), { dimmer: 0 });
	// l'ancien défaut à 4 canaux reste un défaut, ramené à 3
	assert.deepEqual(retypeRoles('led', 'pc', { dimmer: 0, red: 1, green: 2, blue: 3 }), {
		dimmer: 0
	});
	assert.equal(retypeRoles('led', 'pc', { red: 0, green: 1, blue: 2, white: 3 }), null);
});

test('première lecture : padloom2 fait foi', () => {
	const f = [fx(1, 10, 7)];
	const push = reconcile(f, [pf(7, 30, 'Face')], new Map());
	assert.deepEqual(push, []);
	assert.equal(f[0].ad, 30);
	assert.equal(f[0].n, 'Face');
});

test('une adresse changée d’un côté se retrouve de l’autre', () => {
	const seen = new Map(),
		f = [fx(1, 10, 7)];
	reconcile(f, [pf(7, 10)], seen);
	// changée dans padloom2
	assert.deepEqual(reconcile(f, [pf(7, 25)], seen), []);
	assert.equal(f[0].ad, 25);
	// changée dans le simulateur
	f[0].ad = 40;
	const push = reconcile(f, [pf(7, 25)], seen);
	assert.equal(push.length, 1);
	assert.equal(push[0].base_channel, 40);
	assert.deepEqual(push[0].roles, { dimmer: 0 });
	// l'écriture a pris : plus rien à envoyer
	assert.deepEqual(reconcile(f, [pf(7, 40)], seen), []);
});

test('une écriture refusée par padloom2 revient à sa valeur', () => {
	const seen = new Map(),
		f = [fx(1, 10, 7)];
	reconcile(f, [pf(7, 10)], seen);
	f[0].ad = 40;
	reconcile(f, [pf(7, 10)], seen); // envoi refusé : padloom2 reste à 10
	assert.deepEqual(reconcile(f, [pf(7, 10)], seen), []);
	assert.equal(f[0].ad, 10, 'pas de nouvel essai en boucle');
});

test('fixture supprimée dans padloom2 : le projecteur reste, hors patch', () => {
	const seen = new Map(),
		f = [fx(1, 10, 7)];
	reconcile(f, [pf(7, 12)], seen);
	assert.deepEqual(reconcile(f, [], seen), []);
	assert.equal(f[0].fixture_id, null);
	assert.equal(f[0].ad, 12, 'il garde sa dernière adresse');
	assert.equal(seen.size, 0);
});

test('deux projecteurs sur la même fixture : le second est délié', () => {
	const f = [fx(1, 10, 7), fx(2, 10, 7)];
	reconcile(f, [pf(7, 10)], new Map());
	assert.equal(f[0].fixture_id, 7);
	assert.equal(f[1].fixture_id, null);
});

test('premier canal libre d’un univers', () => {
	const patch = [pf(1, 1, 'a', rolesFor('led')), { ...pf(2, 100), device_id: 2 }];
	assert.equal(freeAddress(patch, 1, [], []), 4);
	assert.equal(freeAddress(patch, 2, [], []), 101);
	assert.equal(freeAddress(patch, 1, [fx(9, 20)], []), 21);
});

test('PAR LED créés par le simulateur avec l’ancien défaut : à ramener à 3 canaux', () => {
	const old = { dimmer: 0, red: 1, green: 2, blue: 3 };
	const patch = [
		{ ...pf(1, 1, 'a', old), category: 'PAR LED' }, // créé par le simulateur
		{ ...pf(2, 5, 'b', old), category: 'Wash' }, // déclaré dans padloom2
		{ ...pf(3, 9, 'c', rolesFor('led')), category: 'PAR LED' }, // déjà à 3
		{ ...pf(4, 12, 'd', old), category: 'PAR LED' } // pas accroché en PAR LED
	];
	const f = [fx(1, 1, 1, 'led'), fx(2, 5, 2, 'led'), fx(3, 9, 3, 'led'), fx(4, 12, 4, 'pc')];
	assert.deepEqual(
		oldLeds(f, patch).map((p) => p.id),
		[1]
	);
});

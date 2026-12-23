// node --test packs/dmx/pages/fixtures/patch-sheet.test.mjs

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { patchRows, roleList, span } from './patch-sheet.ts';

const RGB = { red: 0, green: 1, blue: 2 };
const fx = (name, device_id, base_channel, roles = RGB) => ({
	name,
	device_id,
	base_channel,
	roles
});
const rows = (...list) => patchRows(list, [], (id) => ({ 1: 'Univers 10', 2: 'Univers 2' })[id]);

test('trié par périphérique puis par adresse, les nombres comme des nombres', () => {
	const names = rows(fx('d', 1, 1), fx('c', 2, 100), fx('b', 2, 20), fx('a', 2, 4)).map(
		(r) => r.fixture.name
	);
	assert.deepEqual(names, ['a', 'b', 'c', 'd']);
});

test('canaux occupés et rôles : le canal réel, dans l’ordre', () => {
	const [r] = rows(fx('a', 1, 10, { dimmer: 6, red: 0 }));
	assert.deepEqual([r.first, r.last], [10, 16]);
	assert.deepEqual(r.roles, [
		{ role: 'red', channel: 10 },
		{ role: 'dimmer', channel: 16 }
	]);
	const [none] = rows(fx('sans rôle', 1, 7, {}));
	assert.deepEqual([none.first, none.last], [7, 7]);
	assert.equal(span(7, 7), '7');
	assert.equal(span(7, 9), '7 à 9');
});

test('chaque projecteur porte les phrases qui le concernent', () => {
	const alerts = [
		{ projecteurs: [1, 2], texte: 'a et b', a_corriger: true },
		{ projecteurs: [2, 3], texte: 'b et c', a_corriger: false }
	];
	const list = [1, 2, 3].map((id) => ({ ...fx(`p${id}`, 1, id), id }));
	assert.deepEqual(
		patchRows(list, alerts, () => '').map((r) => r.alerts.map((a) => a.texte)),
		[['a et b'], ['a et b', 'b et c'], ['b et c']]
	);
});

test('la liste des rôles : entière, ou le début et la fin d’une guirlande', () => {
	const roles = (n) => Array.from({ length: n }, (_, i) => ({ role: `r${i + 1}`, channel: i + 1 }));
	assert.equal(roleList([]), 'aucun rôle');
	assert.equal(roleList(roles(2)), '1\u00a0r1 · 2\u00a0r2');
	assert.equal(roleList(roles(32)).split(' · ').length, 32);
	const long = roleList(roles(150)).split(' · ');
	assert.deepEqual(long.slice(5), [
		'6\u00a0r6',
		'…',
		'148\u00a0r148',
		'149\u00a0r149',
		'150\u00a0r150'
	]);
});
